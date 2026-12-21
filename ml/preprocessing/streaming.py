"""Full-data, disk-backed preparation with explicit ambiguous-vector quarantine.

Raw CSVs remain untouched. SQLite bounds duplicate-index memory. No majority-label
selection is permitted. UNSW train/test roles are never exchanged.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

from ml.preprocessing.common import (DATASETS, clean_features, feature_names, labelled,
                                     normalize_frame)


def digest_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical_features(frame, names, categorical):
    """Stable full-precision numeric representation independent of CSV chunk dtypes."""
    cleaned = clean_features(frame, names, categorical)
    for name in names:
        if name not in categorical:
            cleaned[name] = cleaned[name].astype("float64")
            cleaned.loc[cleaned[name] == 0, name] = 0.0  # Canonicalize signed zero.
    return cleaned.astype(object).where(pd.notna(cleaned), None)


def canonical_rows(frame, names, categorical):
    for row in canonical_features(frame, names, categorical).itertuples(index=False, name=None):
        payload = json.dumps(row, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        yield hashlib.sha256(payload.encode("utf-8")).digest(), payload


def prepare_streaming(dataset, inputs, output, test_input=None, classification="multiclass",
                      conflict_policy="error", seed=42, chunksize=25000, resume_index=False):
    if dataset not in {"cicids2017", "unsw_nb15", "synthetic_demo"}:
        raise ValueError("Unsupported dataset")
    if conflict_policy not in {"error", "quarantine"}:
        raise ValueError("Unsupported conflict policy")
    if dataset == "unsw_nb15" and not test_input:
        raise ValueError("UNSW-NB15 requires its official separate testing CSV")
    if not inputs:
        raise ValueError("No dataset paths supplied")
    if chunksize < 1:
        raise ValueError("chunksize must be positive")
    sources = [("train", Path(path)) for path in sorted(map(str, inputs))]
    if test_input:
        sources.append(("test", Path(test_input)))
    signatures = {str(path.resolve()): digest_file(path) for _, path in sources}
    target = Path(output)
    target.mkdir(parents=True, exist_ok=True)
    manifest_path = target / "manifest.json"
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (previous.get("source_checksums") == signatures and previous.get("seed") == seed
                and previous.get("conflict_policy") == conflict_policy
                and previous.get("classification_type") == classification
                and previous.get("dataset") == dataset
                and all(digest_file(target / f"{part}.csv") == checksum
                        for part, checksum in previous.get("prepared_checksums", {}).items())
                and len(previous.get("prepared_checksums", {})) == 3):
            print(f"Reusing verified prepared splits: {target}", flush=True)
            return previous
        raise ValueError("Prepared output exists with different inputs/settings; choose a new output directory")
    index_path = target / "preparation_index.sqlite3"
    if index_path.exists() and not resume_index:
        raise ValueError("Incomplete preparation index exists; inspect it and choose a new output directory")
    if resume_index and not index_path.exists():
        raise ValueError("No completed local ingestion index to resume")
    db = sqlite3.connect(index_path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.execute("PRAGMA cache_size=-16384")
    db.execute("PRAGMA temp_store=FILE")
    db.create_function("label_union", 2, lambda a, b: json.dumps(sorted(set(json.loads(a)) | set(json.loads(b)))))
    db.execute("""CREATE TABLE IF NOT EXISTS records (
        role TEXT, hash BLOB, label TEXT, payload TEXT, occurrences INTEGER DEFAULT 1,
        conflict INTEGER DEFAULT 0, labels TEXT, split_key BLOB, source TEXT, source_row INTEGER,
        excluded_reason TEXT, PRIMARY KEY(role, hash))""")
    insert = """INSERT INTO records(role,hash,label,payload,labels,split_key,source,source_row)
        VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(role,hash) DO UPDATE SET
        occurrences=records.occurrences+1,
        conflict=MAX(records.conflict,records.label != excluded.label),
        labels=label_union(records.labels,excluded.labels)"""
    names = categorical = headers = None
    raw_counts, raw_classes, cleaned_missing = Counter(), Counter(), Counter()
    try:
        for role, path in sources:
            offset = 2
            for chunk in pd.read_csv(path, chunksize=chunksize, encoding="utf-8-sig", low_memory=False,
                                     float_precision="round_trip"):
                frame, labels = labelled(normalize_frame(chunk), dataset, classification)
                if len(frame) != len(chunk):
                    raise ValueError("Missing targets require explicit investigation")
                if headers is None:
                    headers = list(frame.columns)
                    names = feature_names(frame)
                    categorical = [name for name in DATASETS[dataset]["categorical"] if name in names]
                if list(frame.columns) != headers:
                    raise ValueError("Input schemas/order differ")
                if "flow_id" in frame or "timestamp" in frame:
                    raise ValueError("Use the existing group/temporal adapter for exports with flow/time metadata")
                clean = canonical_features(frame, names, categorical)
                cleaned_missing.update({name: int(count) for name, count in clean.isna().sum().items()})
                raw_counts[role] += len(frame)
                raw_classes.update(labels.value_counts().to_dict())
                if resume_index:
                    offset += len(chunk)
                    continue
                batch = []
                for position, (row, label) in enumerate(zip(clean.itertuples(index=False, name=None), labels)):
                    payload = json.dumps(row, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
                    key = hashlib.sha256(payload.encode("utf-8")).digest()
                    split_key = hashlib.sha256(str(seed).encode() + key).digest()
                    batch.append((role, key, label, payload, json.dumps([label]), split_key, str(path), offset + position))
                with db:
                    db.executemany(insert, batch)
                offset += len(chunk)
            print(f"Indexed {path.name}; cumulative rows {sum(raw_counts.values()):,}", flush=True)
        print("Building compact audit index (feature payloads remain on disk)", flush=True)
        with db:
            db.execute("CREATE INDEX IF NOT EXISTS audit_metadata ON records(role,conflict,excluded_reason,label,occurrences)")
        if resume_index:
            indexed_counts = dict(db.execute("SELECT role,SUM(occurrences) FROM records INDEXED BY audit_metadata GROUP BY role"))
            if indexed_counts != dict(raw_counts):
                raise ValueError("Index ingestion is incomplete: source-role row counts do not reconcile")
            existing_labels = {row[0] for row in db.execute("SELECT DISTINCT label FROM records INDEXED BY audit_metadata")}
            if not existing_labels <= set(raw_classes):
                raise ValueError("Index targets do not match the requested classification")
            print("Resumed completed local index after full raw re-scan/count/schema checks", flush=True)
        print("Auditing ambiguous vectors and exclusions", flush=True)
        conflict_groups, conflict_rows = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(occurrences),0) FROM records INDEXED BY audit_metadata WHERE conflict=1").fetchone()
        conflict_by_role = {role: {"vectors": groups, "raw_rows": rows} for role, groups, rows in db.execute(
            "SELECT role,COUNT(*),SUM(occurrences) FROM records INDEXED BY audit_metadata WHERE conflict=1 GROUP BY role")}
        with (target / "ambiguous_vectors.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["source_role", "feature_sha256", "raw_occurrences", "conflicting_labels", "first_source", "first_csv_row"])
            for role, key, n, labels, source, row in db.execute(
                    "SELECT role,hash,occurrences,labels,source,source_row FROM records INDEXED BY audit_metadata WHERE conflict=1 ORDER BY role,hash"):
                writer.writerow([role, key.hex(), n, labels, source, row])
        investigation = {"conflicting_vectors": conflict_groups, "conflicting_raw_rows": conflict_rows,
                         "by_source_role": conflict_by_role, "policy": conflict_policy,
                         "decision": "Quarantine every occurrence; never choose or manufacture a target label.",
                         "index": str(index_path), "raw_rows": dict(raw_counts)}
        (target / "data_quality_report.json").write_text(json.dumps(investigation, indent=2), encoding="utf-8")
        if conflict_groups and conflict_policy == "error":
            raise ValueError(f"Identical features have conflicting labels: {conflict_groups} vectors, {conflict_rows} rows; see investigation report")
        with db:
            db.execute("UPDATE records INDEXED BY audit_metadata SET excluded_reason='ambiguous_target' WHERE conflict=1")
            if dataset == "unsw_nb15":
                db.execute("""UPDATE records AS t SET excluded_reason='training_feature_overlap'
                    WHERE t.role='test' AND t.excluded_reason IS NULL
                    AND EXISTS(SELECT 1 FROM records AS r WHERE r.role='train' AND r.hash=t.hash)""")
        overlap_groups, overlap_rows = db.execute("""SELECT COUNT(*),COALESCE(SUM(occurrences),0)
            FROM records INDEXED BY audit_metadata WHERE excluded_reason='training_feature_overlap'""").fetchone()
        class_sizes = {(role, label): count for role, label, count in db.execute(
            "SELECT role,label,COUNT(*) FROM records INDEXED BY audit_metadata WHERE excluded_reason IS NULL GROUP BY role,label")}
        training_labels = {label for role, label in class_sizes if role == "train"}
        if len(training_labels) < 2:
            raise ValueError("At least two training classes are required")
        if any(label not in training_labels for role, label in class_sizes if role == "test"):
            raise ValueError("Official holdout contains a class absent from retained training data")
        handles = {part: (target / f"{part}.csv").open("w", newline="", encoding="utf-8")
                   for part in ("train", "validation", "test")}
        writers = {part: csv.writer(handle) for part, handle in handles.items()}
        for writer in writers.values():
            writer.writerow(names + ["target_label"])
        counts = Counter()
        distributions = {part: Counter() for part in handles}
        positions = Counter()
        print("Exporting disjoint stratified CSV splits", flush=True)
        try:
            for role, label, payload in db.execute("""SELECT role,label,payload FROM records NOT INDEXED
                    WHERE excluded_reason IS NULL ORDER BY role,label,split_key"""):
                if role == "test":
                    part = "test"
                else:
                    size = class_sizes[(role, label)]
                    if size < (2 if dataset == "unsw_nb15" else 3):
                        raise ValueError(f"Too few distinct retained records to stratify {label}: {size}")
                    position = positions[(role, label)]
                    positions[(role, label)] += 1
                    if dataset == "unsw_nb15":
                        train_end = min(size - 1, max(1, int(size * .8)))
                        part = "train" if position < train_end else "validation"
                    else:
                        train_end = min(size - 2, max(1, int(size * .64)))
                        validation_end = min(size - 1, train_end + max(1, int(size * .16)))
                        part = "train" if position < train_end else "validation" if position < validation_end else "test"
                writers[part].writerow(json.loads(payload) + [label])
                counts[part] += 1
                distributions[part][label] += 1
        finally:
            for handle in handles.values():
                handle.close()
        if any(counts[part] == 0 for part in handles):
            raise ValueError("An evaluation split is empty")
        retained_vectors, retained_raw = db.execute("SELECT COUNT(*),SUM(occurrences) FROM records INDEXED BY audit_metadata WHERE excluded_reason IS NULL").fetchone()
        investigation.update(test_overlap_vectors=overlap_groups, test_overlap_raw_rows=overlap_rows,
                             unambiguous_duplicate_rows_removed=retained_raw - retained_vectors,
                             retained_unique_vectors=retained_vectors)
        assert sum(raw_counts.values()) == conflict_rows + overlap_rows + retained_raw
        checksums = {part: digest_file(target / f"{part}.csv") for part in handles}
        strategy = ("Official UNSW training/test roles; 80/20 stratified train/validation; ambiguous vectors quarantined; test features present in ANY original training row excluded"
                    if dataset == "unsw_nb15" else
                    "Seeded SHA256 order within class; 64/16/20 stratified holdout after complete deduplication and ambiguous-vector quarantine; no host/day independence established")
        manifest = {"dataset": dataset, "classification_type": classification, "features": names,
                    "categorical": categorical, "duration_unit": DATASETS[dataset]["duration_unit"],
                    "seed": seed, "split_strategy": strategy, "sample_rows_per_file": None,
                    "development_sample": False, "is_simulated": dataset == "synthetic_demo",
                    "streaming_preparation": True, "conflict_policy": conflict_policy,
                    "test_overlap_removed": overlap_rows, "counts": dict(counts),
                    "class_distributions": {part: dict(dist) for part, dist in distributions.items()},
                    "fingerprints": checksums, "prepared_checksums": checksums, "source_checksums": signatures,
                    "feature_hash_definition": "SHA256 of ordered cleaned float64/string/null JSON; signed zero normalized; no targets/identifiers",
                    "summary": {"raw_rows": dict(raw_counts), "raw_class_distribution": dict(raw_classes),
                                "cleaned_missing_values": dict(cleaned_missing), "data_quality": investigation},
                    "evaluation_caveat": "Metrics describe the retained deduplicated unambiguous subset, not the unmodified official benchmark or operational traffic."}
        manifest_path.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
        (target / "data_quality_report.json").write_text(json.dumps(investigation, indent=2), encoding="utf-8")
        results = Path("results/metrics")
        results.mkdir(parents=True, exist_ok=True)
        (results / f"{dataset}_{classification}_dataset_summary.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Prepared {dataset}: {dict(counts)}; quarantined {conflict_rows:,} ambiguous raw rows", flush=True)
        return manifest
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, choices=["cicids2017", "unsw_nb15", "synthetic_demo"])
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--test-input")
    parser.add_argument("--output", required=True)
    parser.add_argument("--classification", choices=["binary", "multiclass"], default="multiclass")
    parser.add_argument("--conflict-policy", choices=["error", "quarantine"], default="error")
    parser.add_argument("--chunksize", type=int, default=25000)
    parser.add_argument("--resume-index", action="store_true", help="Recover only a completed trusted local ingestion index; rescan raw inputs and reconcile source-role counts first")
    args = parser.parse_args()
    prepare_streaming(args.dataset, args.input, args.output, args.test_input, args.classification,
                      args.conflict_policy, chunksize=args.chunksize, resume_index=args.resume_index)


if __name__ == "__main__":
    main()

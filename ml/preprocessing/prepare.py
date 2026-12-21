"""Prepare reusable, raw-feature splits. Fitted transforms are created during training only."""
import argparse
import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from ml.preprocessing.common import (DATASETS, describe, feature_names, fingerprint, labelled,
                                     read_csvs, row_hashes)


def stratified_split(frame, labels, fraction, seed):
    try:
        return train_test_split(frame, labels, test_size=fraction, stratify=labels, random_state=seed)
    except ValueError as exc:
        raise ValueError("Each class needs enough distinct records for train/validation/test splits. "
                         "Use more data or binary classification.") from exc


def prepare(dataset, inputs, output, test_input=None, classification="multiclass", sample=None, seed=42):
    frame, labels = labelled(read_csvs(inputs, sample), dataset, classification)
    names = feature_names(frame)
    summary = describe(frame, labels)
    hashes = row_hashes(frame, names)
    # Conflicting labels on identical feature vectors are ambiguous and must be investigated.
    conflicts = pd.DataFrame({"hash": hashes, "label": labels}).groupby("hash")["label"].nunique()
    if (conflicts > 1).any():
        raise ValueError("Identical features have conflicting labels; resolve ambiguous records before training")
    keep = ~hashes.duplicated()
    frame, labels = frame.loc[keep].reset_index(drop=True), labels.loc[keep].reset_index(drop=True)
    overlap_removed = 0
    if dataset == "unsw_nb15":
        if not test_input:
            raise ValueError("UNSW-NB15 requires its official separate testing CSV via --test-input")
        test, test_labels = labelled(read_csvs([test_input], sample), dataset, classification)
        if set(feature_names(test)) != set(names):
            raise ValueError("Training/testing feature schemas differ")
        test_hash = row_hashes(test, names)
        keep = ~test_hash.isin(set(row_hashes(frame, names))) & ~test_hash.duplicated()
        overlap_removed = int((~keep).sum())
        test, test_labels = test.loc[keep], test_labels.loc[keep]
        strategy = "official UNSW training/testing files; overlapping test features removed"
        train, valid, y_train, y_valid = stratified_split(frame, labels, .2, seed)
    elif "flow_id" in frame:
        groups = frame["flow_id"].fillna("missing").astype(str)
        split = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=seed)
        train_idx, test_idx = next(split.split(frame, labels, groups))
        remainder, test = frame.iloc[train_idx], frame.iloc[test_idx]
        y_rem, test_labels = labels.iloc[train_idx], labels.iloc[test_idx]
        a, b = next(GroupShuffleSplit(n_splits=1, test_size=.2, random_state=seed).split(
            remainder, y_rem, groups.iloc[train_idx]))
        train, valid, y_train, y_valid = remainder.iloc[a], remainder.iloc[b], y_rem.iloc[a], y_rem.iloc[b]
        strategy = "flow_id group holdout for train/validation/test"
    elif "timestamp" in frame:
        times = pd.to_datetime(frame["timestamp"], errors="coerce", dayfirst=True)
        if times.isna().any():
            raise ValueError("Ambiguous timestamps: normalize them before temporal splitting")
        ordered = times.sort_values().index
        a, b = int(len(ordered) * .64), int(len(ordered) * .8)
        train, valid, test = (frame.loc[ordered[:a]], frame.loc[ordered[a:b]], frame.loc[ordered[b:]])
        y_train, y_valid, test_labels = (labels.loc[part.index] for part in (train, valid, test))
        strategy = "temporal 64/16/20 holdout; no flow grouping available"
    else:
        remainder, test, y_rem, test_labels = stratified_split(frame, labels, .2, seed)
        train, valid, y_train, y_valid = stratified_split(remainder, y_rem, .2, seed)
        strategy = "stratified 64/16/20 holdout after feature deduplication; no temporal/group metadata; distribution independence is not established"
    if any(len(part) == 0 for part in (train, valid, test)):
        raise ValueError("An evaluation split is empty")
    if not set(test_labels) <= set(y_train) or not set(y_valid) <= set(y_train):
        raise ValueError("Holdout contains unseen classes; adjust group/time split or collect more training data")
    target = Path(output)
    target.mkdir(parents=True, exist_ok=True)
    for name, part, y in [("train", train, y_train), ("validation", valid, y_valid), ("test", test, test_labels)]:
        result = part[names].copy()
        result["target_label"] = y
        result.to_csv(target / f"{name}.csv", index=False)
    manifest = {"dataset": dataset, "classification_type": classification, "features": names,
                "categorical": [c for c in DATASETS[dataset]["categorical"] if c in names],
                "duration_unit": DATASETS[dataset]["duration_unit"], "seed": seed, "split_strategy": strategy,
                "sample_rows_per_file": sample, "development_sample": sample is not None,
                "is_simulated": dataset == "synthetic_demo", "test_overlap_removed": overlap_removed,
                "counts": {"train": len(train), "validation": len(valid), "test": len(test)},
                "fingerprints": {"train": fingerprint(train[names]), "validation": fingerprint(valid[names]), "test": fingerprint(test[names])},
                "summary": summary}
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    results = Path("results/metrics")
    results.mkdir(parents=True, exist_ok=True)
    (results / f"{dataset}_{classification}_dataset_summary.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels.value_counts().plot.bar(color="#159dc1", title=f"{dataset}: actual prepared class distribution")
    plt.tight_layout()
    visuals = Path("results/visualizations")
    visuals.mkdir(parents=True, exist_ok=True)
    plt.savefig(visuals / f"{dataset}_{classification}_classes.png")
    plt.close()
    return manifest


def main(default_dataset=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASETS, default=default_dataset, required=not default_dataset)
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--test-input")
    parser.add_argument("--output", required=True)
    parser.add_argument("--classification", choices=["binary", "multiclass"], default="multiclass")
    parser.add_argument("--sample", type=int, help="First N rows per file: development only, may omit classes")
    args = parser.parse_args()
    print(json.dumps(prepare(args.dataset, args.input, args.output, args.test_input, args.classification, args.sample), indent=2))


if __name__ == "__main__":
    main()

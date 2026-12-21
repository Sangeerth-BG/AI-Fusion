import argparse
import gc
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight
from ml.evaluation.metrics import evaluate
from ml.preprocessing.common import clean_features, fingerprint, make_pipeline, row_hashes


def train(prepared, algorithm="random_forest", trees=150, max_depth=12, seed=42, output_root="trained_models", jobs=2):
    source = Path(prepared)
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("prepared_checksums"):
        for part, expected in manifest["prepared_checksums"].items():
            with (source / f"{part}.csv").open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Prepared CSV checksum mismatch")
    print(f"Loading {manifest['dataset']} {algorithm} prepared splits", flush=True)
    frames = {part: pd.read_csv(source / f"{part}.csv", float_precision="round_trip") for part in ("train", "validation", "test")}
    names, categorical = manifest["features"], manifest["categorical"]
    train_frame, valid_frame, test_frame = (frames[p] for p in ("train", "validation", "test"))
    hashes = {p: set(row_hashes(f, names)) for p, f in frames.items()}
    if hashes["train"] & hashes["test"] or hashes["train"] & hashes["validation"] or hashes["test"] & hashes["validation"]:
        raise ValueError("Feature overlap across prepared splits; refusing leaked evaluation")
    del hashes
    encoder = LabelEncoder().fit(train_frame["target_label"])
    if len(encoder.classes_) < 2:
        raise ValueError("At least two training classes are required")
    y = {p: encoder.transform(f["target_label"]) for p, f in frames.items()}
    transform = make_pipeline(names, categorical)
    training_categories = {name: sorted(train_frame[name].dropna().astype(str).unique().tolist())
                           for name in categorical}
    start = time.perf_counter()
    print("Fitting preprocessing on training rows only", flush=True)
    x_train = np.asarray(transform.fit_transform(clean_features(train_frame, names, categorical)), dtype=np.float32)
    x_valid = np.asarray(transform.transform(clean_features(valid_frame, names, categorical)), dtype=np.float32)
    x_test = np.asarray(transform.transform(clean_features(test_frame, names, categorical)), dtype=np.float32)
    del frames, train_frame, valid_frame, test_frame
    gc.collect()
    if algorithm == "random_forest":
        model = RandomForestClassifier(n_estimators=trees, max_depth=max_depth, random_state=seed,
                                       n_jobs=jobs, class_weight="balanced_subsample", verbose=1)
        print(f"Fitting Random Forest ({trees} trees, depth {max_depth}, jobs {jobs})", flush=True)
        model.fit(x_train, y["train"])
        model.verbose = 0
    elif algorithm == "xgboost":
        from xgboost import XGBClassifier
        model = XGBClassifier(n_estimators=trees, max_depth=max_depth, random_state=seed,
                              tree_method="hist", device="cpu", n_jobs=jobs, learning_rate=.08,
                              eval_metric="mlogloss" if len(encoder.classes_) > 2 else "logloss")
        print(f"Fitting XGBoost ({trees} rounds, depth {max_depth}, jobs {jobs})", flush=True)
        model.fit(x_train, y["train"], sample_weight=compute_sample_weight("balanced", y["train"]),
                  eval_set=[(x_valid, y["validation"])], verbose=10)
    else:
        raise ValueError("Unsupported algorithm")
    duration = time.perf_counter() - start
    print(f"Training completed in {duration:.1f}s; evaluating held-out splits", flush=True)
    inference_start = time.perf_counter()
    probabilities = model.predict_proba(x_test)
    latency = (time.perf_counter() - inference_start) * 1000 / len(x_test)
    labels = [str(label) for label in encoder.classes_]
    metrics = evaluate(y["test"], probabilities.argmax(axis=1), probabilities, labels)
    metrics["inference_latency_ms"] = latency
    metrics["validation"] = evaluate(y["validation"], model.predict(x_valid), model.predict_proba(x_valid), labels)
    transformed_names = list(transform.get_feature_names_out())
    metrics["feature_importance"] = sorted(
        [{"feature": str(n), "importance": float(v)} for n, v in zip(transformed_names, model.feature_importances_)],
        key=lambda v: v["importance"], reverse=True)
    schema = []
    for name in names:
        field = {"name": name, "type": "categorical" if name in categorical else "number", "required": True}
        if name in categorical:
            field["categories"] = training_categories[name]
        if name in {"dur", "flow_duration", "total_fwd_packets", "total_backward_packets", "total_bwd_packets", "spkts", "dpkts", "syn_flag_count", "ack_flag_count", "destination_port", "source_port"}:
            field["minimum"] = 0
        if name in {"destination_port", "source_port"}:
            field["maximum"] = 65535
        schema.append(field)
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    directory = Path(output_root) / manifest["dataset"] / f"{algorithm}_{manifest['classification_type']}_{version}"
    directory.mkdir(parents=True, exist_ok=False)
    bundle = {"model": model, "preprocessor": transform, "label_encoder": encoder,
              "feature_schema": schema, "manifest": manifest}
    artifact = directory / "model.joblib"
    joblib.dump(bundle, artifact)
    checksum = hashlib.sha256(artifact.read_bytes()).hexdigest()
    metadata = {"model_name": f"{manifest['dataset']} {algorithm} ({manifest['classification_type']})",
                "algorithm": algorithm, "dataset_name": manifest["dataset"], "model_version": version,
                "classification_type": manifest["classification_type"], "artifact_path": str(artifact.resolve()),
                "artifact_checksum": checksum, "feature_schema": schema, "class_labels": labels,
                "training_parameters": {"trees": trees, "max_depth": max_depth, "seed": seed, "jobs": jobs,
                    "dataset_fingerprint": manifest["fingerprints"], "split_strategy": manifest["split_strategy"],
                    "development_sample": manifest["development_sample"], "is_simulated": manifest["is_simulated"],
                    "data_quality": manifest.get("summary", {}).get("data_quality"),
                    "evaluation_caveat": manifest.get("evaluation_caveat"),
                    "python_version": platform.python_version(), "sklearn_version": sklearn.__version__},
                "evaluation_metrics": metrics, "training_records": len(x_train), "testing_records": len(x_test),
                "training_duration": duration, "trained_at": datetime.now(timezone.utc).isoformat(),
                "is_active": True, "model_status": "demonstration_only" if manifest["is_simulated"] else "ready"}
    for name, payload in [("metadata", metadata), ("feature_schema", schema), ("metrics", metrics), ("class_labels", labels)]:
        (directory / f"{name}.json").write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    results = Path("results/metrics")
    results.mkdir(parents=True, exist_ok=True)
    (results / f"{directory.name}_{manifest['dataset']}.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    from ml.evaluation.plots import save_confusion_matrix
    save_confusion_matrix(metrics, metadata["model_name"] + (" — SYNTHETIC DEMO" if manifest["is_simulated"] else ""),
                          Path("results/confusion_matrices") / f"{directory.name}.png")
    return metadata


def main(default_algorithm=None):
    parser = argparse.ArgumentParser(description="CPU model training on saved, identical held-out splits")
    parser.add_argument("--prepared", required=True)
    parser.add_argument("--algorithm", choices=["random_forest", "xgboost"], default=default_algorithm, required=not default_algorithm)
    parser.add_argument("--trees", type=int, default=150)
    parser.add_argument("--max-depth", type=int, default=12)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if not 1 <= args.trees <= 5000 or not 1 <= args.max_depth <= 64:
        parser.error("trees must be 1..5000 and max-depth 1..64")
    if args.jobs < 1:
        parser.error("jobs must be positive")
    metadata = train(args.prepared, args.algorithm, args.trees, args.max_depth, jobs=args.jobs)
    print(json.dumps({"artifact_path": metadata["artifact_path"], "accuracy": metadata["evaluation_metrics"]["accuracy"],
                      "macro_f1": metadata["evaluation_metrics"]["macro_f1"]}, indent=2))


if __name__ == "__main__":
    main()

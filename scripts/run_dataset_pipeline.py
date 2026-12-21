"""Repeat the Semester III CSV -> clean splits -> RF/XGBoost -> evaluation -> SHAP workflow.

Existing releases, prepared splits and matching verified model artifacts are reused.
Use --register to add successful local models to the existing PostgreSQL registry.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from ml.preprocessing.streaming import prepare_streaming
from ml.training.train import train
from scripts.verify_dataset_models import verify


def register(metadata_path):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.database.connection import get_engine
    from app.models import ModelRegistry
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    with Session(get_engine()) as db:
        existing = db.scalar(select(ModelRegistry).where(ModelRegistry.artifact_checksum == metadata["artifact_checksum"]))
        if existing:
            return str(existing.model_id)
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT), str(ROOT / "backend")])
    subprocess.run([sys.executable, "-m", "app.cli", "register-model", "--metadata", str(metadata_path)],
                   cwd=ROOT, env=env, check=True)
    with Session(get_engine()) as db:
        return str(db.scalar(select(ModelRegistry).where(
            ModelRegistry.artifact_checksum == metadata["artifact_checksum"])).model_id)


def matching_model(dataset, classification, algorithm, manifest, trees, depth, jobs):
    for path in reversed(sorted((ROOT / "trained_models" / dataset).glob(f"{algorithm}_{classification}_*/metadata.json"))):
        metadata = json.loads(path.read_text(encoding="utf-8"))
        params = metadata["training_parameters"]
        if (params.get("dataset_fingerprint") == manifest["fingerprints"]
                and params.get("trees") == trees and params.get("max_depth") == depth
                and params.get("jobs") == jobs):
            with Path(metadata["artifact_path"]).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != metadata["artifact_checksum"]:
                    raise ValueError(f"Saved artifact checksum failed: {path}")
            print(f"Reusing verified model {path.parent.name}", flush=True)
            return path
    return None


def plot_prepared(manifest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    distribution = pd.DataFrame(manifest["class_distributions"]).fillna(0).astype(int)
    figure, axis = plt.subplots(figsize=(12, 6))
    distribution.plot.bar(stacked=True, ax=axis, color=["#159dc1", "#a78bfa", "#5286ff"])
    axis.set_title(f"{manifest['dataset']} {manifest['classification_type']}: retained actual class counts")
    axis.set_ylabel("Distinct retained feature vectors")
    figure.tight_layout()
    output = ROOT / "results/visualizations"
    output.mkdir(parents=True, exist_ok=True)
    figure.savefig(output / f"{manifest['dataset']}_{manifest['classification_type']}_classes.png")
    plt.close(figure)


def write_results(records):
    payload = {"updated_at_utc": datetime.now(timezone.utc).isoformat(), "scope": "Semester III only",
               "models": records, "caveat": "Full raw files were processed without sampling; metrics cover only retained deduplicated, unambiguous, nonoverlapping holdouts. No operational or independent host/day validation is claimed."}
    (ROOT / "datasets/PIPELINE_RESULTS.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    lines = ["# Dataset pipeline results", "", f"Updated {payload['updated_at_utc']}.", "",
             payload["caveat"], "", "CICIDS2017 came from the documented pinned public mirror; UNSW came from its publisher-linked public folder. Raw files were preserved. See [sources/checksums](DATASET_DOWNLOADS.md), [raw summary](../datasets/DATASET_SUMMARY.json) and [machine-readable results](../datasets/PIPELINE_RESULTS.json).", "",
             "## Actual held-out results", "", "RF uses balanced bootstrap class weights; XGBoost uses balanced training sample weights. All runs use CPU, seed 42, 150 trees/rounds, RF depth 12 and XGBoost depth 6. CIC multiclass uses four workers; other runs use two. Each algorithm pair uses exactly the same saved splits. No hyperparameters were selected using test results.", "",
             "| Dataset | Task | Algorithm | Train / validation / test | Accuracy | Balanced accuracy | Macro F1 | ROC-AUC | Average precision | SHAP residual |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for item in records:
        m, counts = item["metrics"], item["counts"]
        lines.append(f"| {item['dataset']} | {item['classification_type']} | {item['algorithm']} | {counts['train']:,} / {counts['validation']:,} / {counts['test']:,} | {m['accuracy']:.6f} | {m['balanced_accuracy']:.6f} | {m['macro_f1']:.6f} | {m['roc_auc']:.6f} | {m['pr_auc']:.6f} | {item['shap_additivity_max_absolute_residual']:.2e} |")
    lines += ["", "## Cleaning and split audit", "", "Every occurrence of a feature vector with conflicting targets is quarantined; no majority-label assignment occurs. Duplicate unambiguous vectors are kept once. UNSW test features present in any original training row are removed from the test cohort, without moving test rows into training. Binary and multiclass tasks can retain different cohorts because ambiguity is evaluated against the selected target definition.", "",
              "| Dataset/task | Raw rows | Ambiguous vectors / rows | Test-overlap vectors / rows | Other duplicate rows removed | Retained rows |",
              "| --- | --- | --- | --- | --- | --- |"]
    seen = set()
    for item in records:
        key = (item["dataset"], item["classification_type"])
        if key in seen:
            continue
        seen.add(key)
        q = item["data_quality"]
        lines.append(f"| {' / '.join(key)} | {sum(q['raw_rows'].values()):,} | {q['conflicting_vectors']:,} / {q['conflicting_raw_rows']:,} | {q['test_overlap_vectors']:,} / {q['test_overlap_raw_rows']:,} | {q['unambiguous_duplicate_rows_removed']:,} | {q['retained_unique_vectors']:,} |")
    lines += ["", "CIC uses a seeded stratified 64/16/20 holdout after complete deduplication, because the ML CSV release has no flow IDs, hosts or timestamps. This does not establish independence across hosts or capture days. UNSW keeps its original train/test source roles and derives 20% validation only from retained training vectors. Fitted imputers and categorical encoders use training rows only. Scores remain uncalibrated.", "",
              "## Per-class test results", "", "Read minority-class recall and support alongside aggregate accuracy. CIC's original web-attack label replacement characters are retained. Very small classes have wide uncertainty; these results are not an operational certification.", "",
              "| Dataset/task/algorithm | Class | Test support | Precision | Recall | F1 |", "| --- | --- | --- | --- | --- | --- |"]
    for item in records:
        for label in item["class_labels"]:
            row = item["metrics"]["classification_report"][label]
            lines.append(f"| {item['dataset']} / {item['classification_type']} / {item['algorithm']} | {label} | {int(row['support']):,} | {row['precision']:.4f} | {row['recall']:.4f} | {row['f1-score']:.4f} |")
    lines += ["", "## Saved evidence", "", "Each artifact directory contains the trusted model, fitted pipeline, label encoder, feature schema, metadata, complete validation/test metrics and SHAP verification examples. The metrics include weighted precision/recall/F1, confusion matrices and per-class false-positive/false-negative rates. Confusion-matrix figures are saved under the ignored results directory. SHAP is checked on a real held-out row per actual class, with finite nonzero contributions and additivity within 0.001 of RF probabilities or XGBoost raw margins.", ""]
    for item in records:
        relative = Path(item["metadata_path"]).relative_to(ROOT).as_posix()
        shap_path = str(Path(relative).with_name("shap_verification.json")).replace("\\", "/")
        matrix_path = f"../results/confusion_matrices/{Path(relative).parent.name}.png"
        lines.append(f"- {item['dataset']} / {item['classification_type']} / {item['algorithm']}: [metadata](../{relative}), [SHAP evidence](../{shap_path}), [confusion matrix]({matrix_path}); registry ID: {item.get('registry_id') or 'not registered'}.")
    lines += ["", "Small CSV upload examples copy actual normalized held-out measurements and targets, one schema-valid row per class. Their companion provenance files identify the prepared source checksum and exact source row numbers. These are functional examples, not representative evaluation samples:", ""]
    for dataset, classification in sorted(seen):
        name = f"{dataset}_{classification}_heldout_examples"
        lines.append(f"- {dataset} / {classification}: [CSV](../datasets/samples/{name}.csv), [provenance](../datasets/samples/{name}.provenance.json).")
    lines += ["", "## Reproduce", "", "From the repository root:", "", "```powershell", ".\\.venv\\Scripts\\python.exe scripts/download_datasets.py", ".\\.venv\\Scripts\\python.exe scripts/run_dataset_pipeline.py --skip-download --register", "```", "", "Matching verified downloads, prepared splits and models are reused. Unexpected raw checksums are preserved and rejected. An incomplete preparation directory is kept for investigation; use a new output directory for a clean retry. No PCAPs or Semester IV modules are downloaded or implemented.", ""]
    (ROOT / "docs/DATASET_PIPELINE_RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--dataset", choices=["all", "cicids2017", "unsw_nb15"], default="all")
    parser.add_argument("--classification", choices=["both", "binary", "multiclass"], default="both")
    parser.add_argument("--register", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    if not args.skip_download:
        subprocess.run([sys.executable, str(ROOT / "scripts/download_datasets.py")], check=True)
    datasets = ["cicids2017", "unsw_nb15"] if args.dataset == "all" else [args.dataset]
    classifications = ["multiclass", "binary"] if args.classification == "both" else [args.classification]
    records = []
    for dataset in datasets:
        for classification in classifications:
            folder = "cicids" if dataset == "cicids2017" else "unsw"
            output = ROOT / f"datasets/processed/{folder}_full_{classification}"
            if dataset == "cicids2017":
                inputs = sorted((ROOT / "datasets/raw/CICIDS2017").rglob("*.csv"))
                test_input = None
            else:
                inputs = [ROOT / "datasets/raw/UNSW-NB15/UNSW_NB15_training-set.csv"]
                test_input = ROOT / "datasets/raw/UNSW-NB15/UNSW_NB15_testing-set.csv"
            manifest = prepare_streaming(dataset, inputs, output, test_input, classification, "quarantine")
            plot_prepared(manifest)
            for algorithm, depth in [("random_forest", 12), ("xgboost", 6)]:
                jobs = 4 if dataset == "cicids2017" and classification == "multiclass" else 2
                metadata_path = matching_model(dataset, classification, algorithm, manifest, 150, depth, jobs)
                if metadata_path is None:
                    metadata = train(output, algorithm, trees=150, max_depth=depth, jobs=jobs)
                    metadata_path = Path(metadata["artifact_path"]).with_name("metadata.json")
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                evidence = verify(metadata_path)
                metrics = {key: metadata["evaluation_metrics"][key] for key in ["accuracy", "balanced_accuracy", "precision", "recall", "f1", "macro_f1", "weighted_f1", "roc_auc", "pr_auc", "inference_latency_ms", "classification_report", "per_class_error_rates", "confusion_matrix"]}
                record = {"dataset": dataset, "classification_type": classification, "algorithm": algorithm,
                          "metadata_path": str(metadata_path), "counts": manifest["counts"],
                          "metrics": metrics, "class_labels": metadata["class_labels"],
                          "training_duration": metadata["training_duration"],
                          "data_quality": manifest["summary"]["data_quality"],
                          "shap_additivity_max_absolute_residual": evidence["shap_additivity_max_absolute_residual"],
                          "registry_id": register(metadata_path) if args.register else None}
                records.append(record)
                write_results(records)
    print(f"Completed {len(records)} verified model runs. See docs/DATASET_PIPELINE_RESULTS.md", flush=True)


if __name__ == "__main__":
    main()

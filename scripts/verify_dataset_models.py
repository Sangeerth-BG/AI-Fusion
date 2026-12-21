"""Verify real held-out predictions, SHAP values and SHAP additivity for saved models."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import shap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.inference.engine import load_bundle, predict, validate_features
from ml.preprocessing.common import clean_features


def verify(metadata_path):
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    bundle = load_bundle(metadata["artifact_path"], metadata["artifact_checksum"])
    dataset = metadata["dataset_name"]
    classification = metadata["classification_type"]
    folder = "cicids" if dataset == "cicids2017" else "unsw"
    prepared = ROOT / f"datasets/processed/{folder}_full_{classification}"
    names = [field["name"] for field in metadata["feature_schema"]]
    needed = set(metadata["class_labels"])
    samples, selected, skipped, offset = [], {}, 0, 2
    for chunk in pd.read_csv(prepared / "test.csv", chunksize=2048, float_precision="round_trip"):
        for position, (_, row) in enumerate(chunk.iterrows()):
            label = str(row["target_label"])
            if label not in needed:
                continue
            features = {name: None if pd.isna(row[name]) else row[name] for name in names}
            try:
                features = validate_features(features, metadata["feature_schema"], allow_missing=True)
            except ValueError:
                skipped += 1
                continue
            result = predict(bundle, features)
            if result["explanation"]["status"] != "available":
                raise ValueError(f"SHAP unavailable: {metadata['model_name']}: {result['explanation']}")
            contributions = [item["contribution"] for item in result["explanation"]["features"]]
            if not np.isfinite(contributions).all() or not any(abs(value) > 0 for value in contributions):
                raise ValueError("Expected actual finite nonzero SHAP contributions")
            if abs(sum(result["class_probabilities"].values()) - 1) > 1e-5:
                raise ValueError("Class scores do not sum to one")
            samples.append({"heldout_csv_row": offset + position, "actual_label": label, **result})
            selected[label] = features
            needed.remove(label)
            print(f"Verified {dataset} {classification} {metadata['algorithm']}: actual class {ascii(label)}", flush=True)
            if not needed:
                break
        offset += len(chunk)
        if not needed:
            break
    if needed:
        raise ValueError(f"No schema-valid held-out example for classes: {needed}")
    # Small, explicitly derived real holdout examples fit the UI's batch limits.
    # They are evidence copies, never replacements for untouched raw releases.
    example_path = ROOT / f"datasets/samples/{dataset}_{classification}_heldout_examples.csv"
    example_path.parent.mkdir(parents=True, exist_ok=True)
    target_name = "label" if dataset == "cicids2017" else "attack_cat"
    with example_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(names + [target_name])
        for label, features in selected.items():
            writer.writerow([features[name] for name in names] + [label])
    provenance = {"dataset": dataset, "classification_type": classification,
                  "is_simulated": False, "derivation": "Normalized measurement values and target copied from actual prepared held-out rows; no data generated.",
                  "prepared_source": str(prepared / "test.csv"),
                  "prepared_source_sha256": bundle["manifest"]["prepared_checksums"]["test"],
                  "source_csv_rows": [sample["heldout_csv_row"] for sample in samples],
                  "purpose": "Small functional upload examples; not a representative performance sample."}
    example_path.with_suffix(".provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    frame = pd.DataFrame(list(selected.values()))
    transformed = bundle["preprocessor"].transform(clean_features(frame, names, bundle["manifest"]["categorical"]))
    explanation = shap.TreeExplainer(bundle["model"])(transformed, check_additivity=False)
    reconstructed = np.asarray(explanation.base_values) + np.asarray(explanation.values).sum(axis=1)
    expected = (bundle["model"].predict_proba(transformed) if metadata["algorithm"] == "random_forest"
                else bundle["model"].predict(transformed, output_margin=True))
    residual = float(np.max(np.abs(reconstructed - expected)))
    if not np.isfinite(residual) or residual > 1e-3:
        raise ValueError(f"SHAP additivity verification failed: max residual {residual}")
    result = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "metadata_path": str(metadata_path.resolve()),
              "dataset": dataset, "classification_type": classification, "algorithm": metadata["algorithm"],
              "status": "passed", "samples": samples, "sample_selection":
              "First schema-valid held-out row per actual class; no rows generated or edited.",
              "schema_invalid_candidates_skipped": skipped, "shap_additivity_max_absolute_residual": residual,
              "shap_additivity_tolerance": 1e-3,
              "output_space": "RF class probability" if metadata["algorithm"] == "random_forest" else "XGBoost raw margin",
              "accuracy": metadata["evaluation_metrics"]["accuracy"], "macro_f1": metadata["evaluation_metrics"]["macro_f1"]}
    output = metadata_path.parent / "shap_verification.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["cicids2017", "unsw_nb15", "all"], default="all")
    parser.add_argument("--classification", choices=["binary", "multiclass", "both"], default="both")
    args = parser.parse_args()
    datasets = ["cicids2017", "unsw_nb15"] if args.dataset == "all" else [args.dataset]
    classifications = ["binary", "multiclass"] if args.classification == "both" else [args.classification]
    reports = []
    for dataset in datasets:
        for classification in classifications:
            for algorithm in ("random_forest", "xgboost"):
                paths = sorted((ROOT / "trained_models" / dataset).glob(f"{algorithm}_{classification}_*/metadata.json"))
                if not paths:
                    raise ValueError(f"No saved {dataset} {classification} {algorithm} model")
                reports.append(verify(paths[-1]))
    output = ROOT / "results/metrics" / f"shap_verification_{args.dataset}_{args.classification}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(reports, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Saved {len(reports)} model verification reports to {output}", flush=True)


if __name__ == "__main__":
    main()

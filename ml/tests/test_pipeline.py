from pathlib import Path
import json
import numpy as np
import pandas as pd
import pytest
from ml.preprocessing.common import clean_features, feature_names, make_pipeline, normalize_frame, validate_dataset
from ml.preprocessing.prepare import prepare
from ml.training.train import train
from ml.inference.engine import load_bundle, predict, validate_features
from scripts.generate_sample_data import generate


def test_schema_and_normalization():
    frame = normalize_frame(pd.DataFrame({" Flow Duration ": [1], "Total Fwd Packets": [5], "Destination Port": [443], " Label": [" BENIGN "]}))
    validate_dataset(frame, "cicids2017")
    assert frame.label[0] == "BENIGN"
    assert "label" not in feature_names(frame)
    with pytest.raises(ValueError):
        validate_dataset(frame, "unsw_nb15")


def test_train_only_imputation_categorical_encoding():
    names, categorical = ["dur", "proto"], ["proto"]
    train_frame = pd.DataFrame({"dur": [1, 3, None, np.inf], "proto": ["tcp", "udp", None, "tcp"]})
    pipeline = make_pipeline(names, categorical)
    transformed = pipeline.fit_transform(clean_features(train_frame, names, categorical))
    assert np.isfinite(transformed).all()
    before = pipeline.named_transformers_["numeric"].statistics_.copy()
    unseen = pipeline.transform(clean_features(pd.DataFrame({"dur": [1000000], "proto": ["unknown"]}), names, categorical))
    assert np.isfinite(unseen).all()
    assert np.array_equal(before, pipeline.named_transformers_["numeric"].statistics_)


@pytest.mark.parametrize("algorithm", ["random_forest", "xgboost"])
@pytest.mark.parametrize("classification", ["binary", "multiclass"])
def test_training_artifact_prediction_shap(tmp_path, monkeypatch, algorithm, classification):
    # Root is patched to a temporary trusted artifact directory only for isolated ML tests.
    monkeypatch.chdir(tmp_path)
    import ml.inference.engine as inference
    monkeypatch.setattr(inference, "ROOT", tmp_path)
    sample = tmp_path / "sample.csv"
    generate(str(sample), 180)
    manifest = prepare("synthetic_demo", [sample], tmp_path / "prepared", classification=classification)
    assert sum(manifest["counts"].values()) == 180
    assert not any("label" in f for f in manifest["features"])
    metadata = train(tmp_path / "prepared", algorithm, trees=12, max_depth=4)
    metrics = metadata["evaluation_metrics"]
    assert 0 <= metrics["accuracy"] <= 1
    assert len(metrics["confusion_matrix"]) == (2 if classification == "binary" else 3)
    assert metrics["roc_auc"] is not None and metrics["pr_auc"] is not None
    bundle = load_bundle(metadata["artifact_path"], metadata["artifact_checksum"])
    row = pd.read_csv(sample).iloc[0].drop("label").to_dict()
    features = validate_features(row, metadata["feature_schema"])
    result = predict(bundle, features)
    assert result["predicted_label"] in metadata["class_labels"]
    assert abs(sum(result["class_probabilities"].values()) - 1) < 1e-5
    assert result["explanation"]["status"] == "available", result["explanation"]
    assert any(abs(f["contribution"]) > 0 for f in result["explanation"]["features"])
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(metadata["artifact_path"], "wrong-checksum")


def test_unsw_requires_official_test_split(tmp_path):
    frame = pd.DataFrame({"dur": [1], "proto": ["tcp"], "service": ["http"], "state": ["FIN"], "spkts": [2], "dpkts": [3], "attack_cat": ["Normal"], "label": [0]})
    path = tmp_path / "unsw.csv"; frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="official separate"):
        prepare("unsw_nb15", [path], tmp_path / "prepared")


def test_untrusted_artifact_rejected(tmp_path):
    with pytest.raises(ValueError, match="trusted local"):
        load_bundle(tmp_path / "arbitrary.joblib", "checksum")

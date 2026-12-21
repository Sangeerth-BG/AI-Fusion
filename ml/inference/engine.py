import hashlib
import math
from pathlib import Path
import time

import joblib
import pandas as pd
from ml.explainability.shap_explainer import explain
from ml.preprocessing.common import clean_features

ROOT = Path(__file__).resolve().parents[2]


def trusted_path(path):
    path = Path(path).resolve()
    trusted_root = (ROOT / "trained_models").resolve()
    if not path.is_relative_to(trusted_root):
        raise ValueError("Artifact must be a trusted local file under trained_models")
    return path


def load_bundle(path, checksum):
    path = trusted_path(path)
    # Read once to avoid a checksum/deserialization file replacement race.
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("Artifact checksum does not match the registry")
    import io
    return joblib.load(io.BytesIO(data))


def validate_features(features, schema, allow_missing=False):
    allowed = {field["name"]: field for field in schema}
    extra = set(features) - set(allowed)
    missing = set(allowed) - set(features)
    if extra or missing:
        raise ValueError(f"Feature schema mismatch. Missing: {sorted(missing)}; unexpected: {sorted(extra)}")
    result = {}
    for name, field in allowed.items():
        value = features[name]
        if value is None or value == "":
            if not allow_missing:
                raise ValueError(f"{name} requires a value")
            result[name] = None
        elif field["type"] == "number":
            if isinstance(value, bool):
                raise ValueError(f"{name} must be numeric")
            try:
                number = float(value)
            except (ValueError, TypeError):
                raise ValueError(f"{name} must be numeric") from None
            if not math.isfinite(number):
                raise ValueError(f"{name} must be finite")
            if "minimum" in field and number < field["minimum"]:
                raise ValueError(f"{name} must be at least {field['minimum']}")
            if "maximum" in field and number > field["maximum"]:
                raise ValueError(f"{name} must be at most {field['maximum']}")
            result[name] = number
        else:
            if not isinstance(value, str) or len(value) > 100:
                raise ValueError(f"{name} must be a string of at most 100 characters")
            if not value.strip():
                raise ValueError(f"{name} must not be blank")
            result[name] = value.strip()
    return result


def predict(bundle, features, with_explanation=True):
    start = time.perf_counter()
    schema = bundle["feature_schema"]
    frame = clean_features(pd.DataFrame([features]), [f["name"] for f in schema], bundle["manifest"]["categorical"])
    transformed = bundle["preprocessor"].transform(frame)
    scores = bundle["model"].predict_proba(transformed)[0]
    index = int(scores.argmax())
    labels = [str(label) for label in bundle["label_encoder"].classes_]
    elapsed = (time.perf_counter() - start) * 1000
    explanation = explain(bundle, transformed, index) if with_explanation else None
    return {"predicted_label": labels[index], "confidence_score": float(scores[index]),
            "class_probabilities": {label: float(score) for label, score in zip(labels, scores)},
            "score_type": "uncalibrated_model_score", "inference_time_ms": elapsed, "explanation": explanation}

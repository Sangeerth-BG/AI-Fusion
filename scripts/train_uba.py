"""Run from project root with PYTHONPATH set to project root and backend."""
import csv
import hashlib
import json
import time
from collections import defaultdict, deque
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from scripts.generate_uba import DATA, ROOT, generate
from ml.uba.detection import DEFAULTS, FEATURES, observation, features, assess

OUT = ROOT / "trained_models/user_behaviour/v1"


def train():
    if not DATA.exists():
        generate()
    with DATA.open(encoding="utf8") as stream:
        rows = sorted(csv.DictReader(stream), key=lambda r: r["login_timestamp"])
    policy = DEFAULTS | json.loads((ROOT / "backend/uba_policy.json").read_text())
    histories = defaultdict(lambda: deque(maxlen=64))
    vectors, counts = [], []
    for row in rows:
        current = observation(row)
        history = histories[row["user_id"]]
        vector, count = features(current, history, int(row["failed_attempts"]), policy)
        vectors.append(vector)
        counts.append(count)
        history.append(current)
    matrix = np.asarray(vectors)
    a, b = int(len(rows)*.7), int(len(rows)*.85)
    assert rows[a-1]["login_timestamp"] < rows[a]["login_timestamp"] and rows[b-1]["login_timestamp"] < rows[b]["login_timestamp"]
    start = time.monotonic()
    model = IsolationForest(n_estimators=100, random_state=42).fit(matrix[:a])
    threshold = float(np.quantile(-model.score_samples(matrix[a:b]), .95))
    predicted = [assess(v, n, score, threshold, policy)["classification"] == "suspicious"
                 for v,n,score in zip(vectors[b:], counts[b:], -model.score_samples(matrix[b:]))]
    actual = [r["label"] == "suspicious" for r in rows[b:]]
    cm = confusion_matrix(actual, predicted, labels=[False, True])
    metrics = dict(accuracy=accuracy_score(actual,predicted), precision=precision_score(actual,predicted),
                   recall=recall_score(actual,predicted), f1=f1_score(actual,predicted),
                   false_positive_rate=cm[0,1]/cm[0].sum(), confusion_matrix=cm.tolist())
    OUT.mkdir(parents=True, exist_ok=True)
    file = OUT / "forest.joblib"
    joblib.dump(model, file)
    meta = dict(model_name="Authentication Isolation Forest", algorithm="isolation_forest", dataset_name="user_behaviour",
                model_version="synthetic-v1", classification_type="anomaly", artifact_path=str(file),
                artifact_checksum=hashlib.sha256(file.read_bytes()).hexdigest(), feature_schema=[{"name": f,"type":"number"} for f in FEATURES],
                class_labels=["normal","suspicious"], training_parameters={"threshold":threshold,"policy":policy,"validation_rows":b-a,"synthetic":True},
                evaluation_metrics=metrics, training_records=a, testing_records=len(rows)-b,training_duration=time.monotonic()-start)
    (OUT/"metadata.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(metrics))


if __name__ == "__main__":
    train()


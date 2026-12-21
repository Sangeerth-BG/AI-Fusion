"""Dataset adapters retain original duration units and never invent missing metadata."""
from pathlib import Path
import hashlib
import json
import re

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

DATASETS = {
    "cicids2017": {"label": "label", "duration_unit": "microseconds", "categorical": [],
                   "required": ["flow_duration", "total_fwd_packets", "destination_port"]},
    "unsw_nb15": {"label": "attack_cat", "duration_unit": "seconds", "categorical": ["proto", "service", "state"],
                  "required": ["dur", "proto", "service", "state", "spkts", "dpkts"]},
    "synthetic_demo": {"label": "label", "duration_unit": "seconds", "categorical": ["protocol"],
                       "required": ["flow_duration", "total_fwd_packets", "total_bwd_packets", "flow_packets_per_second", "protocol"]},
}
METADATA = {"id", "flow_id", "source_ip", "destination_ip", "srcip", "dstip", "src_ip", "dst_ip",
            "timestamp", "event_timestamp", "stime", "ltime"}
TARGETS = {"label", "attack_cat", "attack_category", "target", "class", "is_attack", "binary_label"}


def normalize_column(name):
    value = str(name).strip().lower().replace("\ufeff", "").replace("/", "_per_")
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_")


def normalize_frame(frame):
    frame = frame.copy()
    frame.columns = [normalize_column(c) for c in frame.columns]
    if frame.columns.duplicated().any():
        raise ValueError("Column normalization produced duplicate headers")
    for column in frame.select_dtypes(include=["object", "string"]):
        frame[column] = frame[column].map(lambda v: v.strip() if isinstance(v, str) else v)
    return frame.replace([np.inf, -np.inf, "Infinity", "-Infinity", "inf", "-inf", ""], np.nan)


def blocked_feature(name):
    return name in TARGETS | METADATA or any(term in name for term in ("label", "attack_cat", "target"))


def validate_dataset(frame, dataset):
    if dataset not in DATASETS:
        raise ValueError("Unknown dataset")
    spec = DATASETS[dataset]
    missing = set(spec["required"] + [spec["label"]]) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing dataset columns: {', '.join(sorted(missing))}")


def normalize_label(value):
    text = str(value).strip()
    if text.lower() in {"benign", "normal", "0"}:
        return "Normal"
    if text.lower() in {"backdoors", "backdoor"}:
        return "Backdoor"
    return text


def labelled(frame, dataset, classification):
    validate_dataset(frame, dataset)
    target = DATASETS[dataset]["label"]
    frame = frame.dropna(subset=[target]).copy()
    labels = frame[target].map(normalize_label)
    if dataset == "unsw_nb15" and "label" in frame:
        binary = pd.to_numeric(frame["label"], errors="raise")
        if not binary.isin([0, 1]).all() or ((labels == "Normal") != (binary == 0)).any():
            raise ValueError("UNSW attack_cat and binary label disagree")
    if classification == "binary":
        labels = labels.map(lambda label: "Normal" if label == "Normal" else "Malicious")
    return frame.reset_index(drop=True), labels.reset_index(drop=True)


def feature_names(frame):
    return [c for c in frame.columns if not blocked_feature(c) and not re.search(r"_\d+$", c)]


def clean_features(frame, names, categorical):
    result = frame[names].copy()
    for column in names:
        if column in categorical:
            result[column] = result[column].map(lambda v: str(v) if pd.notna(v) else np.nan)
        else:
            result[column] = pd.to_numeric(result[column], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return result


def make_pipeline(names, categorical):
    numeric = [c for c in names if c not in categorical]
    transformers = []
    if numeric:
        transformers.append(("numeric", SimpleImputer(strategy="median", keep_empty_features=True), numeric))
    if categorical:
        transformers.append(("categorical", Pipeline([
            ("missing", SimpleImputer(strategy="constant", fill_value="missing")),
            ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical))
    return ColumnTransformer(transformers, verbose_feature_names_out=False)


def fingerprint(frame):
    return hashlib.sha256(pd.util.hash_pandas_object(frame, index=False).values.tobytes()).hexdigest()


def row_hashes(frame, names):
    # Ignore target/identifier columns when detecting cross-split feature duplicates.
    # Bound the temporary string matrix for full multi-million-row datasets.
    parts = [pd.util.hash_pandas_object(frame.iloc[start:start + 10000][names].astype(str), index=False)
             for start in range(0, len(frame), 10000)]
    return pd.concat(parts) if parts else pd.Series(index=frame.index, dtype="uint64")


def describe(frame, labels):
    return {"rows": len(frame), "columns": len(frame.columns), "column_names": list(frame.columns),
            "data_types": {k: str(v) for k, v in frame.dtypes.items()},
            "missing_values": {k: int(v) for k, v in frame.isna().sum().items()},
            "duplicate_records": int(frame.duplicated().sum()),
            "normal_records": int((labels == "Normal").sum()), "malicious_records": int((labels != "Normal").sum()),
            "attack_distribution": {str(k): int(v) for k, v in labels.value_counts().items()}}


def read_csvs(paths, sample=None):
    if sample is not None and sample < 20:
        raise ValueError("Development sample must have at least 20 rows per input file")
    frames = [normalize_frame(pd.read_csv(Path(path), nrows=sample, low_memory=False, encoding="utf-8-sig")) for path in paths]
    if not frames:
        raise ValueError("No dataset paths supplied")
    columns = set(frames[0].columns)
    if any(set(f.columns) != columns for f in frames):
        raise ValueError("All files for a dataset must have the same normalized schema")
    return pd.concat(frames, ignore_index=True)

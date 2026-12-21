import hashlib
import json

import httpx
import pandas as pd
import pytest

from scripts.download_datasets import download, reject_html
from scripts.generate_sample_data import generate
from ml.preprocessing.streaming import prepare_streaming
from ml.preprocessing.common import row_hashes, feature_names


def test_download_reuses_matching_bytes_and_preserves_unexpected_existing_file(tmp_path):
    target = tmp_path / "raw.csv"
    body = b"dur,label\n1,Normal\n"
    digest = hashlib.sha256(body).hexdigest()
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, content=body, headers={"content-type": "text/csv"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        download(client, "https://example.test/raw.csv", target, digest)
        download(client, "https://example.test/raw.csv", target, digest)
        assert len(requests) == 1
        target.write_bytes(b"unexpected")
        with pytest.raises(ValueError, match="preserved"):
            download(client, "https://example.test/raw.csv", target, digest)
        assert target.read_bytes() == b"unexpected"
    with pytest.raises(ValueError, match="HTML"):
        reject_html(b"\xef\xbb\xbf \n<!DOCTYPE html><html>Error</html>")


def test_quarantine_deduplication_and_splits_are_chunk_independent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "raw.csv"
    generate(str(source), 90)
    frame = pd.read_csv(source)
    ambiguous = frame.iloc[[0]].copy()
    ambiguous["label"] = "DoS" if ambiguous.label.iloc[0] != "DoS" else "Normal"
    pd.concat([frame, frame.iloc[[1]], ambiguous]).to_csv(source, index=False)
    original = source.read_bytes()
    with pytest.raises(ValueError, match="conflicting labels"):
        prepare_streaming("synthetic_demo", [source], tmp_path / "reject", chunksize=7)
    first = prepare_streaming("synthetic_demo", [source], tmp_path / "a", conflict_policy="quarantine", chunksize=7)
    second = prepare_streaming("synthetic_demo", [source], tmp_path / "b", conflict_policy="quarantine", chunksize=31)
    recovered = prepare_streaming("synthetic_demo", [source], tmp_path / "reject", conflict_policy="quarantine",
                                  resume_index=True, chunksize=13)
    assert source.read_bytes() == original
    assert first["prepared_checksums"] == second["prepared_checksums"]
    assert recovered["prepared_checksums"] == first["prepared_checksums"]
    quality = first["summary"]["data_quality"]
    assert quality["conflicting_raw_rows"] == 2
    assert quality["unambiguous_duplicate_rows_removed"] == 1
    assert sum(first["counts"].values()) == 89
    keys = []
    for part in ("train", "validation", "test"):
        data = pd.read_csv(tmp_path / "a" / f"{part}.csv")
        keys.append(set(row_hashes(data, feature_names(data))))
    assert not keys[0] & keys[1] and not keys[0] & keys[2] and not keys[1] & keys[2]
    assert prepare_streaming("synthetic_demo", [source], tmp_path / "a", conflict_policy="quarantine") == first


def test_unsw_test_role_and_overlap_exclusion_do_not_use_test_labels(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    frame = pd.DataFrame({"dur": range(20), "proto": "tcp", "service": "http", "state": "FIN",
                          "spkts": 3, "dpkts": 2, "attack_cat": ["Normal"] * 10 + ["DoS"] * 10,
                          "label": [0] * 10 + [1] * 10})
    train_path, test_path = tmp_path / "train.csv", tmp_path / "test.csv"
    frame.to_csv(train_path, index=False)
    holdout = frame.iloc[[0, 1, 10]].copy()
    holdout.loc[holdout.index[0], ["attack_cat", "label"]] = ["DoS", 1]
    holdout.loc[holdout.index[1:], "dur"] = [100, 101]
    holdout.to_csv(test_path, index=False)
    result = prepare_streaming("unsw_nb15", [train_path], tmp_path / "out", test_path,
                               conflict_policy="quarantine", chunksize=3)
    assert result["test_overlap_removed"] == 1
    assert result["counts"] == {"test": 2, "train": 16, "validation": 4}
    assert set(pd.read_csv(tmp_path / "out/test.csv").dur) == {100, 101}
    assert not result["development_sample"]
    assert json.loads((tmp_path / "out/manifest.json").read_text())["summary"]["raw_rows"] == {"train": 20, "test": 3}

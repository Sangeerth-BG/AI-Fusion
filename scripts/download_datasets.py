"""Acquire only the agreed labelled CSV releases; verify existing files before reuse.

Run from the repository root: .venv/Scripts/python.exe scripts/download_datasets.py
No account details, authentication bypass, PCAP downloads or raw-data edits are used.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import sys
import time
from urllib.parse import urljoin
from zipfile import ZipFile

import httpx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.preprocessing.common import normalize_frame, validate_dataset

CIC_PAGE = "https://www.unb.ca/cic/datasets/ids-2017.html"
CIC_FORM = "https://cicresearch.ca/CICDataset/CIC-IDS-2017/"
CIC_REVISION = "811c007f08d693a8a8b4226c197c138391806ce6"
CIC_MIRROR = f"https://huggingface.co/datasets/bencorn/CICIDS2017/resolve/{CIC_REVISION}/csvs/MachineLearningCSV.zip"
CIC_SHA = "c3f26274b36c837ccf28ffd2dbf4582941c30b3ee70a635c6e5b2f87c4727928"
UNSW_PAGE = "https://research.unsw.edu.au/projects/unsw-nb15-dataset"
UNSW_SHARE = "https://unsw-my.sharepoint.com/:f:/g/personal/z5025758_ad_unsw_edu_au/EnuQZZn3XuNBjgfcUu4DIVMBLCHyoLHqOswirpOQifr1ag?e=gKWkLS"
UNSW_BASE = "https://unsw-my.sharepoint.com/personal/z5025758_ad_unsw_edu_au/_layouts/15/download.aspx?UniqueId="
UNSW_FILES = {
    "UNSW_NB15_training-set.csv": ("49413d38-3330-4358-bfa2-0349031198a5", 175341,
        "bec7dd5ec88dc2a0ccc7a07879d338395ed7421750f675fd0339e07dfe0648fa"),
    "UNSW_NB15_testing-set.csv": ("2a810f6a-cc3d-4d98-909e-37489d8daf98", 82332,
        "734fe6642edf758f7c94d7d9149426b49d202fe8e7bf0bef47392489c3c0a559"),
}
CIC_FILES = {
    "Monday-WorkingHours.pcap_ISCX.csv": 529918,
    "Tuesday-WorkingHours.pcap_ISCX.csv": 445909,
    "Wednesday-workingHours.pcap_ISCX.csv": 692703,
    "Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv": 170366,
    "Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv": 288602,
    "Friday-WorkingHours-Morning.pcap_ISCX.csv": 191033,
    "Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv": 286467,
    "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv": 225745,
}
UNSW_LABELS = {"Normal", "Analysis", "Backdoor", "DoS", "Exploits", "Fuzzers", "Generic",
               "Reconnaissance", "Shellcode", "Worms"}
CIC_LABELS = {"BENIGN", "Bot", "DDoS", "DoS GoldenEye", "DoS Hulk", "DoS Slowhttptest",
              "DoS slowloris", "FTP-Patator", "Heartbleed", "Infiltration", "PortScan", "SSH-Patator",
              "Web Attack \ufffd Brute Force", "Web Attack \ufffd Sql Injection", "Web Attack \ufffd XSS"}


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reject_html(prefix):
    prefix = prefix.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if prefix.startswith((b"<!doctype html", b"<html", b"<head", b"<body")):
        raise ValueError("Received HTML instead of a dataset")


def download(client, url, target, expected_sha):
    """Never overwrite an existing raw file, including a corrupt/unexpected one."""
    if target.exists():
        if sha256(target) != expected_sha:
            raise ValueError(f"Existing file checksum mismatch; preserved for investigation: {target}")
        print(f"Reusing verified {target.name}", flush=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    for attempt in range(3):
        try:
            with client.stream("GET", url, timeout=120) as response:
                response.raise_for_status()
                if "text/html" in response.headers.get("content-type", "").lower():
                    raise ValueError("Download endpoint returned an HTML page")
                first = True
                with partial.open("wb") as stream:
                    for block in response.iter_bytes(1024 * 1024):
                        if first:
                            reject_html(block[:1024])
                            first = False
                        stream.write(block)
            if sha256(partial) != expected_sha:
                raise ValueError("Downloaded release checksum mismatch")
            partial.rename(target)
            print(f"Downloaded and verified {target.name}", flush=True)
            return
        except (httpx.HTTPError, OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(value for key, value in attrs if key == "href" and value)


def acquire(root):
    cic, unsw = root / "datasets/raw/CICIDS2017", root / "datasets/raw/UNSW-NB15"
    cic.mkdir(parents=True, exist_ok=True)
    unsw.mkdir(parents=True, exist_ok=True)
    archive = cic / "MachineLearningCSV.zip"
    source = CIC_MIRROR
    previous = root / "datasets/DOWNLOAD_MANIFEST.json"
    if archive.exists() and previous.exists():
        source = json.loads(previous.read_text(encoding="utf-8")).get("sources", {}).get("cicids2017", {}).get("download_url", CIC_MIRROR)
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        if not archive.exists():
            # Prefer links actually exposed by CIC; never guess protected paths or fill its form.
            try:
                landing = client.get(CIC_FORM)
                landing.raise_for_status()
                links = Links()
                links.feed(landing.text)
                direct = next((urljoin(str(landing.url), link) for link in links.hrefs
                               if link.split("?")[0].endswith("MachineLearningCSV.zip")), None)
                if direct:
                    download(client, direct, archive, CIC_SHA)
                    source = direct
                else:
                    print("CIC official distribution requires registration; using documented pinned mirror.", flush=True)
            except (httpx.HTTPError, ValueError) as error:
                print(f"Official CIC download unavailable ({type(error).__name__}); trying pinned mirror.", flush=True)
        download(client, source, archive, CIC_SHA)
        with ZipFile(archive) as bundle:
            if bundle.testzip() is not None:
                raise ValueError("ZIP CRC verification failed")
            members = [item for item in bundle.infolist()
                       if item.filename.lower().endswith(".csv") and not item.filename.startswith("__MACOSX/")]
            if len(members) != 8 or {Path(item.filename).name for item in members} != set(CIC_FILES):
                raise ValueError("Unexpected CIC archive filenames")
            for item in members:
                target = (cic / item.filename).resolve()
                if not target.is_relative_to(cic.resolve()):
                    raise ValueError("Unsafe archive path")
                with bundle.open(item) as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if target.exists():
                    if sha256(target) != digest:
                        raise ValueError(f"Existing CSV differs from archive; preserved: {target}")
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(item) as stream, target.open("xb") as output:
                        shutil.copyfileobj(stream, output)
        need_unsw = any(not (unsw / name).exists() for name in UNSW_FILES)
        if need_unsw:
            client.get(UNSW_SHARE).raise_for_status()  # Normal anonymous public-sharing cookies.
        for name, (identifier, _, digest) in UNSW_FILES.items():
            download(client, UNSW_BASE + identifier, unsw / name, digest)
    return source


def summarize(path, dataset, expected_rows, root):
    with path.open("rb") as source:
        reject_html(source.read(1024))
    counts, missing, nonfinite = Counter(), Counter(), Counter()
    rows, headers, replacement = 0, None, 0
    for chunk in pd.read_csv(path, chunksize=25000, encoding="utf-8-sig", low_memory=False,
                             float_precision="round_trip"):
        if headers is None:
            headers = list(chunk.columns)
            validate_dataset(normalize_frame(chunk.head(1)), dataset)
        if list(chunk.columns) != headers or len(headers) != (79 if dataset == "cicids2017" else 45):
            raise ValueError(f"Unexpected schema: {path.name}")
        missing.update({str(k): int(v) for k, v in chunk.isna().sum().items()})
        numeric = chunk.select_dtypes(include="number")
        nonfinite.update({str(k): int(v) for k, v in np.isinf(numeric).sum().items()})
        label_col = "attack_cat" if dataset == "unsw_nb15" else next(c for c in headers if c.strip() == "Label")
        labels = chunk[label_col].astype("string").str.strip()
        allowed = UNSW_LABELS if dataset == "unsw_nb15" else CIC_LABELS
        if labels.isna().any() or not set(labels.unique()) <= allowed:
            raise ValueError(f"Missing or unexpected attack labels: {path.name}")
        if dataset == "unsw_nb15" and (not chunk["label"].isin([0, 1]).all()
                                      or not ((labels == "Normal") == (chunk["label"] == 0)).all()):
            raise ValueError("UNSW binary and multiclass labels disagree")
        counts.update(labels.value_counts().to_dict())
        replacement += int(labels.str.contains("\ufffd", regex=False).sum())
        rows += len(chunk)
    if rows != expected_rows:
        raise ValueError(f"Unexpected row count: {path.name}: {rows}, expected {expected_rows}")
    print(f"Parsed {path.name}: {rows:,} rows, {len(headers)} columns", flush=True)
    return {"dataset": dataset, "path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size,
            "sha256": sha256(path), "rows": rows, "columns": len(headers), "headers": headers,
            "missing_values": dict(missing), "nonfinite_numeric_values": dict(nonfinite),
            "label_counts": dict(sorted(counts.items())), "labels_with_unicode_replacement_character": replacement,
            "encoding_read": "utf-8-sig (strict)", "required_adapter_headers_passed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    source = acquire(root)
    files = []
    for name, expected in CIC_FILES.items():
        matches = list((root / "datasets/raw/CICIDS2017").rglob(name))
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one CSV named {name}")
        files.append(summarize(matches[0], "cicids2017", expected, root))
    for name, (_, expected, _) in UNSW_FILES.items():
        files.append(summarize(root / "datasets/raw/UNSW-NB15" / name, "unsw_nb15", expected, root))
    previous = root / "datasets/DOWNLOAD_MANIFEST.json"
    manifest = json.loads(previous.read_text(encoding="utf-8")) if previous.exists() else {"sources": {}}
    manifest.update(verified_at_utc=datetime.now(timezone.utc).isoformat(), files=files,
                    scope="Full raw CSV parsing, headers, missing/nonfinite counts, labels and release checksums; no raw edits.")
    manifest["sources"].setdefault("cicids2017", {}).update(
        publisher_page=CIC_PAGE, download_url=source, mirror_revision=CIC_REVISION,
        archive_sha256=CIC_SHA, archive_bytes=235102953,
        distribution=("Pinned public mirror; official CIC contact form was not submitted."
                      if "huggingface.co/" in source else "Direct archive link exposed by the official CIC download page."),
        verification="SHA256 matches mirror LFS metadata; all ZIP member CRCs and extracted CSV digests match archive.")
    manifest["sources"].setdefault("unsw_nb15", {}).update(
        publisher_page=UNSW_PAGE, share_url=UNSW_SHARE,
        distribution="Official publisher-linked public SharePoint; fixed verified original-release SHA256 values.",
        files={name: UNSW_BASE + item[0] for name, item in UNSW_FILES.items()})
    previous.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {"verified_at_utc": manifest["verified_at_utc"], "missing_value_definition":
        "Pandas default CSV NA tokens; numeric infinities counted separately. Raw bytes are preserved.",
        "files": files}
    (root / "datasets/DATASET_SUMMARY.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Verified all ten CSV files; download manifest and dataset summary saved.", flush=True)


if __name__ == "__main__":
    main()

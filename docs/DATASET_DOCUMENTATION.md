# Dataset documentation

Datasets are excluded from Git. The local workspace now contains the official UNSW training/test CSVs and a public mirror of CICIDS2017's eight original-format ML CSVs. See [download verification](DATASET_DOWNLOADS.md) and the [source/checksum manifest](../datasets/DOWNLOAD_MANIFEST.json). Dataset names in source code denote **schema compatibility**, not an authenticity certificate for user-supplied records. The app clearly labels manual, CSV and synthetic provenance. Never claim uploaded records are verified official observations merely because their columns match.

| Dataset | Source / files | Units and labels |
| --- | --- | --- |
| CICIDS2017 | [UNB official source](https://www.unb.ca/cic/datasets/ids-2017.html), MachineLearningCSV labelled exports in `datasets/raw/CICIDS2017/` | Flow Duration: microseconds; Label is the target. About 2.83 million rows and about 79 columns in common releases, before cleaning; actual counts are generated locally. |
| UNSW-NB15 | [UNSW official source](https://research.unsw.edu.au/projects/unsw-nb15-dataset), `UNSW_NB15_training-set.csv` and `UNSW_NB15_testing-set.csv` in `datasets/raw/UNSW-NB15/` | dur: seconds; attack_cat is the multiclass target, label is binary ground truth. Preserve the official split. |
| synthetic_demo | Locally generated `datasets/samples/synthetic_demo.csv` | Seconds; artificial Normal, DoS and Reconnaissance examples. Demonstration only. |

## Common column definitions

CIC: Destination Port is the destination transport port; Flow Duration is flow lifetime in microseconds; Total Fwd Packets and Total Backward Packets count packets by direction; packet-length statistics describe sizes; Flow Bytes/s and Flow Packets/s are rates; IAT values describe interarrival timing; SYN/ACK/FIN/RST/PSH counts describe flags; Active/Idle values describe active/idle intervals. The exact model schema comes from the actual input headers, not a hardcoded universal feature count.

UNSW: dur is flow duration, proto transport/network protocol, service application service, state connection state, spkts/dpkts source/destination packet counts, sbytes/dbytes byte counts, rate total packet rate, sttl/dttl time-to-live values, sload/dload bit rates, sloss/dloss loss counts, sinpkt/dinpkt interpacket time, sjit/djit jitter, swin/dwin windows, stcpb/dtcpb TCP bases, tcprtt/synack/ackdat TCP timing, smean/dmean mean packet size, ct_* context connection counts. `id`, `attack_cat` and `label` are never predictors.

The official release data dictionaries are authoritative. Header normalization removes surrounding whitespace, lowers case and replaces punctuation/spaces with underscores; `/` becomes `_per_`. CIC's `Flow Bytes/s` therefore becomes `flow_bytes_per_s`. Categorical UNSW proto/service/state use training-fitted one-hot encoding; other selected measurements are numeric. Missing original IPs/timestamps are not synthesized.

## Availability and summaries

The reusable [download script](../scripts/download_datasets.py) checks existing checksums before requesting a download, prefers CIC links exposed by its official download page and otherwise uses the documented pinned mirror, and accesses UNSW through its official public sharing link. It never submits personal details, downloads PCAPs or overwrites unexpected raw bytes. ZIP CRC/path checks, exact release hashes, expected filenames/counts, normalized required headers, strict CSV decoding and attack labels are verified. Existing invalid files are preserved and rejected.

```powershell
.\.venv\Scripts\python.exe scripts/download_datasets.py
.\.venv\Scripts\python.exe scripts/run_dataset_pipeline.py --skip-download --register
```

The [complete raw summary](../datasets/DATASET_SUMMARY.json) contains every file's rows, columns, original column names, byte size, SHA-256, per-column missing/infinite counts and class distribution. CIC has 2,830,743 rows and 79 columns per file: 2,273,097 BENIGN and 557,646 attack-labelled rows across 14 attack categories. Missing values: 1,358 in Flow Bytes/s. Numeric infinities: 1,509 in Flow Bytes/s and 2,867 in Flow Packets/s. These are converted to missing only in processed features and imputed from training data. The raw web-attack targets retain 2,180 existing replacement characters.

UNSW training/test files contain 175,341/82,332 rows, 45 columns each, with ten classes including Normal. Combined class counts include 93,000 Normal and 164,673 attack rows. No missing values or numeric infinities were found under the documented CSV parsing rules; categorical `-` is an original value, not silently treated as missing. All binary labels agree with attack_cat.

The [disk-backed preparation module](../ml/preprocessing/streaming.py) processes full inputs in bounded chunks, indexes canonical cleaned feature vectors in SQLite, and supports an explicit `--conflict-policy quarantine` after investigation. Every occurrence of an ambiguous vector is excluded; no target is chosen by majority vote. Detailed vector hashes, labels, counts and source references remain in each prepared directory. UNSW test vectors present in any original training row are excluded without exchanging source roles. Binary and multiclass cohorts may differ. See [actual pipeline results](DATASET_PIPELINE_RESULTS.md) for executed runs, precise exclusions, held-out metrics and SHAP evidence.

Preparation writes actual header/type/missing/duplicate/class counts, split counts, overlap-removal counts and fingerprints to its manifest and `results/metrics/*_dataset_summary.json`. Class plots are generated in `results/visualizations/`. These are local run outputs, not bundled claims. See [implementation status](../IMPLEMENTATION_STATUS.md) for actual availability and verified runs.

Large datasets and artifacts are ignored by Git. Check download terms, sufficient disk/RAM and source checksums when provided by the publisher. The application never initiates multi-gigabyte downloads.

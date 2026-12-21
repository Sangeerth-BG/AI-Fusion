# Dataset download verification

Downloaded and inspected on 2026-12-02. Raw files stay local and are excluded from Git. The [machine-readable manifest](../datasets/DOWNLOAD_MANIFEST.json) records source URLs, the pinned mirror revision, file sizes, SHA-256 checksums, original headers and actual class counts.

| Dataset | Local files | Parsed rows | Columns per CSV | Classes |
| --- | --- | --- | --- | --- |
| CICIDS2017 | Eight CSVs in [MachineLearningCVE](../datasets/raw/CICIDS2017/MachineLearningCVE/), plus retained ZIP | 2,830,743 | 79 | 15 |
| UNSW-NB15 training | [UNSW_NB15_training-set.csv](../datasets/raw/UNSW-NB15/UNSW_NB15_training-set.csv) | 175,341 | 45 | 10 |
| UNSW-NB15 test | [UNSW_NB15_testing-set.csv](../datasets/raw/UNSW-NB15/UNSW_NB15_testing-set.csv) | 82,332 | 45 | 10 |

Extracted CSVs occupy 932,319,577 bytes; the retained CIC ZIP adds 235,102,953 bytes (about 1.09 GiB total). PCAP captures and UNSW's four headerless full-export CSVs were not needed for the implemented labelled-CSV adapters.

## Sources and integrity

UNSW files came directly from the public SharePoint folder linked by the [official UNSW dataset page](https://research.unsw.edu.au/projects/unsw-nb15-dataset). Original file names and bytes were preserved. Actual row counts match the publisher's description; all rows' binary labels agree with their attack categories. The recorded SHA-256 values are local integrity fingerprints; no publisher checksum was available.

CIC's [official page](https://www.unb.ca/cic/datasets/ids-2017.html) directs downloads through a contact registration form. No contact details were submitted. The archive instead came from the **unofficial public [bencorn/CICIDS2017 mirror](https://huggingface.co/datasets/bencorn/CICIDS2017)**, pinned to revision `811c007f08d693a8a8b4226c197c138391806ce6`. Its 235,102,953-byte archive matched the mirror's Git LFS SHA-256:

`c3f26274b36c837ccf28ffd2dbf4582941c30b3ee70a635c6e5b2f87c4727928`

This verifies consistency with the mirror, not independent publisher authenticity. Every ZIP member passed CRC verification. Extraction checked paths stayed within the destination and retained only the eight CSVs. Raw file contents were not edited.

All ten CSVs were parsed completely with strict UTF-8 decoding. Each file's actual header passed the corresponding adapter's required-column checks. The [raw summary](../datasets/DATASET_SUMMARY.json) also records per-column missing/infinite values and full class counts. CIC contains an exported duplicate Fwd Header Length column (read by pandas with a `.1` suffix); the adapter excludes numbered duplicate-export columns. Its 2,180 web-attack records already contain a Unicode replacement character in their target text. Those raw labels are preserved and recorded in the manifest; no guessed repair was applied.

## Reusable acquisition and subsequent processing

Run [download_datasets.py](../scripts/download_datasets.py) from the repository root. It reuses matching existing files, rejects unexpected bytes without overwriting them, creates missing directories, verifies the ZIP and all CSVs, and regenerates the summary. Only the labelled releases are requested. Network access is needed only for missing files. Fixed hashes pin the inspected release; a changed upstream file is rejected for investigation.

Download verification alone does not certify detection performance. The subsequent [pipeline runner](../scripts/run_dataset_pipeline.py) performs disk-backed preprocessing, explicit conflicting-vector quarantine, separate binary/multiclass RF/XGBoost training, held-out evaluation, SHAP prediction/additivity checks and optional idempotent local registry insertion. [Actual results and limitations](DATASET_PIPELINE_RESULTS.md) distinguish each executed run from outstanding application acceptance. No raw dataset bytes are modified.

The README's [preparation commands](../README.md#6-obtain-and-prepare-official-datasets) now find the nested CIC CSV directory. Follow the original publishers' citation requirements when reporting results. For CIC cite Sharafaldin, Lashkari and Ghorbani, *Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization*, ICISSP 2018. UNSW's official page gives its required dataset and feature-evaluation citations and academic-use terms.

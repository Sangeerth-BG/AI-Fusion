# Model training

See [README commands](../README.md#5-run-a-clearly-labelled-synthetic-demonstration) for executable Windows instructions. Training is a CLI operation on previously saved splits. Models are separate by dataset, algorithm and binary/multiclass task.

**Random Forest** averages many decision trees. Fixed seeds and `balanced_subsample` weights address reproducibility and class imbalance; tree count and maximum depth are configurable. It uses CPU cores.

**XGBoost** sequentially learns trees that reduce prediction errors. CPU histogram training, fixed seed, configurable workers, class-balanced sample weights and configurable tree count/depth are used. Validation is supplied for monitored loss; this implementation does not automatically search hyperparameters or choose a winning model.

The pipeline is fitted on training rows only. Both classifiers use an integer LabelEncoder and restore class names on inference. Before training, saved split feature hashes are checked for overlap. Both algorithms should use the exact same prepared folder.

Each run saves `model.joblib` (model, fitted preprocessor, label encoder, schema and manifest), `metadata.json`, `feature_schema.json`, `class_labels.json` and `metrics.json` in `trained_models/<dataset>/<algorithm>_<task>_<version>/`. Metadata records a SHA-256 artifact checksum, source split fingerprints, configuration, library/runtime versions, sample/provenance flags, training duration and actual evaluation results. Do not change Python/scikit-learn versions and assume a serialized model remains compatible; retrain after dependency changes.

Use only locally generated trusted artifacts. The registry accepts metadata through the local CLI, validates artifact location/checksum and disallows arbitrary uploaded model binaries. A model whose file is unavailable/incompatible returns an explicit service error. No random or rule-based classifier is substituted.

## Reusable full-data workflow

The [pipeline runner](../scripts/run_dataset_pipeline.py) reuses verified raw releases and complete byte-verified prepared splits, trains separate binary/multiclass models for both datasets, checks SHAP on real held-out rows, and optionally registers successful trusted artifacts. [Actual results](DATASET_PIPELINE_RESULTS.md) list executed runs, exact sample counts, exclusions, per-class performance and artifact links. Demo models remain separately labelled synthetic.

```powershell
.\.venv\Scripts\python.exe scripts/download_datasets.py
.\.venv\Scripts\python.exe scripts/run_dataset_pipeline.py --skip-download --register
```

The full workflow explicitly quarantines every occurrence of feature vectors with conflicting targets and preserves raw bytes. Its data-quality reports reconcile raw, ambiguous, overlapping, duplicate and retained rows. This is cleaned-cohort evaluation, not a claim of performance on the unmodified official test benchmark. CIC uses a documented pinned public mirror; its ML CSV split does not establish host/day independence.

Training checks prepared-file checksums and feature overlap, fits imputers/encoders only on training rows, uses float32 model matrices and releases raw DataFrames before fitting trees. Temporary hashing matrices are bounded by chunks. The data-preparation index is disk-backed; model fitting still needs several GB of virtual memory for CIC's full cohort. The runner uses 150 trees/rounds, RF depth 12 and XGBoost depth 6, with four CPU workers for CIC multiclass and two for other tasks. CLI wrappers also accept `--trees`, `--max-depth` and `--jobs`. No test results select these settings.

Each algorithm pair shares the same saved train/validation/test files. Existing matching model artifacts are checked against their checksums before reuse; registry insertion is idempotent by artifact checksum. Real held-out upload examples and source-row/checksum provenance are generated during SHAP verification. Their small size serves functional testing, not representative evaluation.

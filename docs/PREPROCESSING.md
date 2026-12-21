# Preprocessing methodology

1. Read explicitly provided UTF-8 CSV paths. Inspect/normalize the real headers. Reject incompatible files and missing required measurement/target columns.
2. Trim string whitespace; normalize infinity/empty sentinels to missing. Preserve the original source files.
3. Normalize BENIGN/Normal/0 to Normal and Backdoors to Backdoor. Other categories come from the data. For binary tasks map non-normal categories to Malicious. Verify UNSW binary/multiclass targets agree.
4. Select measurements, excluding IDs, IP/timestamp identifiers, targets and label-derived columns. Exclude numbered duplicate-export columns. Never merge features across datasets.
5. Detect duplicate feature vectors without target/ID fields. Refuse conflicting labels for identical selected features, requiring investigation rather than silent target selection. Deduplicate before splitting. For UNSW remove test vectors duplicated in training and record the count.
6. Preserve UNSW's official test file. Derive validation only from its training file. CIC prefers flow_id group splits, then timestamp order; without those metadata use a documented reproducible stratified holdout after deduplication. Default proportions are 64/16/20 for train/validation/test.
7. Save feature rows and `target_label` in separate prepared train/validation/test CSVs, with manifest fingerprints. Rare/unseen-class split failures are explicit errors.
8. During training only, coerce numeric invalid values to missing, fit median imputation and categorical imputation/one-hot encoding on training rows. Keep empty numeric columns deterministically. Unknown categorical values at inference use the fitted encoder's ignore policy.
9. Transform validation/test with the same fitted pipeline. No resampling or transform is fitted to a holdout set. Weighted classes/samples handle imbalance.

## Evaluation caveats

A stratified split without grouping/time metadata does not establish independence across hosts or days. The split strategy is saved in registry metadata and shown on the evaluation page. Head sampling is explicitly development-only and can underrepresent attacks. Temporal/group splits can fail if a class is absent from training; use more representative data rather than reporting misleading performance.

The original preparation command materializes selected data in memory and keeps its default conflicting-label error. The [full-data streaming adapter](../ml/preprocessing/streaming.py) uses bounded CSV chunks and a disk-backed SQLite index. It canonicalizes selected numeric values as float64 and categories as strings before SHA-256 duplicate checks, so chunk-specific inferred dtypes do not alter duplicate identity. Raw values are retained in the source files; invalid/nonfinite processed numeric values become missing. Imputation still occurs only during training.

After the observed UNSW conflicting-label failure was investigated, the full-run command uses explicit `--conflict-policy quarantine`: every occurrence of each conflicting feature vector is excluded and audited. It never invents a label or resolves ambiguity by majority vote. Its default remains `error`. Binary ambiguity is evaluated after binary target mapping; multiclass and binary cohorts can therefore differ. Exact raw/excluded/duplicate/retained counts reconcile in the data-quality report.

For CIC ML CSVs without flow/time metadata, each retained class is ordered by seeded SHA-256 and split 64/16/20, with at least one row per split. For UNSW, original training vectors are split 80/20 into training/validation; test vectors retain their official source role, with ambiguity, duplicates and overlap with any original training vector excluded. No holdout row is moved into training. Prepared files have checksums; training verifies them and checks feature overlap before fitting. Full model training still materializes arrays; two workers, float32 model matrices and released raw frames reduce memory demand.

At inference, all feature headers must match the model schema. Manual values are required and finite; CSV blank cells may use training-fitted imputers. Invalid/nonfinite CSV numeric values are rejected. Ground truth stays in raw event metadata and never reaches the classifier. Input attributes omitted by the dataset stay absent/null.

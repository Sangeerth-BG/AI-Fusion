# Model evaluation and explanations

## Full dataset runs — 2026-12-02

Eight separate CICIDS2017/UNSW-NB15 binary/multiclass Random Forest/XGBoost models were trained on full-file, unsampled inputs after audited ambiguity quarantine and deduplication. Each algorithm pair used identical saved holdouts. All eight are registered locally and passed real held-out SHAP checks for every actual class, plus additivity within 0.001. See [full numerical results, per-class errors, cohorts, figures and artifacts](DATASET_PIPELINE_RESULTS.md).

These are cleaned-cohort results. They do not measure the unmodified official benchmark or operational traffic. CIC used a documented pinned mirror and stratified ML-CSV holdouts without host/day metadata. Rare-class uncertainty, weak precision for some classes and UNSW's multiclass macro F1 of 0.483807/0.544965 (RF/XGBoost) remain visible in the actual reports. No test score selected the hyperparameters. Original files were preserved.

## Actual local demonstration run — 2026-12-02

**Synthetic fixtures only. These numbers do not measure official datasets or operational detection quality.** Both multiclass models used identical saved splits: 192 training, 48 validation and 60 test records from 300 artificial flows.

| Model | Synthetic test accuracy | Synthetic macro F1 |
| --- | --- | --- |
| Random Forest | 1.000000 | 1.000000 |
| XGBoost | 0.983333 | 0.983323 |

Both synthetic models remain registered separately. Their full actual metrics, class reports, feature importance, fingerprints and confusion matrices are saved with their artifacts. The eight dataset models above use their own actual downloaded data and independent artifact directories.

Every training run computes real held-out test and validation metrics: accuracy, balanced accuracy, weighted precision/recall/F1, macro F1, weighted F1, confusion matrix, per-class classification report, one-vs-rest false-positive/false-negative rates, macro one-vs-rest ROC-AUC and average precision where a class has positives and negatives. The PR-AUC field is explicitly **average precision**, not trapezoidal integration. Unsupported AUC values are null, never fabricated zeroes.

Training duration and mean batch prediction latency per test flow are recorded separately. API inference latency includes per-row preprocessing/classification and excludes SHAP/database overhead. UI model comparison requires matching dataset, classification type and saved source split fingerprints. Do not select a model solely by accuracy; review minority-class recall, macro F1, false positives and per-class support. Synthetic high scores cannot validate a security detector.

Results are saved to the artifact folder, `results/metrics/` and confusion matrix PNGs. The evaluation page displays the registry's stored metrics. No official metrics are available unless official files have actually been prepared and trained. Consult [implementation status](../IMPLEMENTATION_STATUS.md) for real execution results.

## SHAP

TreeExplainer computes contributions for the predicted class using the fitted preprocessing output. One-hot feature values are therefore transformed indicators. Positive contributions support the class; negative contributions oppose it. Random Forest tree output is in probability space; binary XGBoost output is raw margin/log-odds (negated when explaining class 0). Multiclass output selects the matching class dimension. Up to ten features are retained, ranked by absolute contribution.

The plain-language text names actual computed influential features/directions. It does not assert unusualness relative to a population without a reference distribution. Unsupported combinations report explanation unavailable. SHAP explains **a model's prediction**, not the real-world cause of an attack.

## Triage risk policy

[backend/risk_policy.json](../backend/risk_policy.json) is local configurable policy, not a calibrated risk model. Normal/Benign always scores 0 and produces no alert. Known attack categories have documented baseline scores (for example Reconnaissance 55, DoS 80 and Heartbleed 90); unknown malicious categories default to 60. Add at most 10 points from the uncalibrated model score and 5 points when supplied SYN count is at least 10 and exceeds three times ACK count. Clip to 100.

Critical starts at 90, High at 70, Medium at 40 and Low at 0; alerts start at 40. Category/evidence therefore drive severity, rather than confidence alone. Every alert stores policy version, reason, score and provenance. A unique prediction foreign key prevents duplicate alerts. Policy changes affect new predictions, leaving existing evidence interpretable.

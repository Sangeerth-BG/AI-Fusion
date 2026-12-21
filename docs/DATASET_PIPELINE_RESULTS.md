# Dataset pipeline results

Updated 2026-12-02T08:29:22.465326+00:00.

Full raw files were processed without sampling; metrics cover only retained deduplicated, unambiguous, nonoverlapping holdouts. No operational or independent host/day validation is claimed.

CICIDS2017 came from the documented pinned public mirror; UNSW came from its publisher-linked public folder. Raw files were preserved. See [sources/checksums](DATASET_DOWNLOADS.md), [raw summary](../datasets/DATASET_SUMMARY.json) and [machine-readable results](../datasets/PIPELINE_RESULTS.json).

## Actual held-out results

RF uses balanced bootstrap class weights; XGBoost uses balanced training sample weights. All runs use CPU, seed 42, 150 trees/rounds, RF depth 12 and XGBoost depth 6. CIC multiclass uses four workers; other runs use two. Each algorithm pair uses exactly the same saved splits. No hyperparameters were selected using test results.

| Dataset | Task | Algorithm | Train / validation / test | Accuracy | Balanced accuracy | Macro F1 | ROC-AUC | Average precision | SHAP residual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cicids2017 | multiclass | random_forest | 1,613,413 / 403,348 / 504,205 | 0.978471 | 0.909681 | 0.746470 | 0.998916 | 0.813275 | 7.11e-14 |
| cicids2017 | multiclass | xgboost | 1,613,413 / 403,348 / 504,205 | 0.998354 | 0.932757 | 0.885529 | 0.999954 | 0.910192 | 4.77e-06 |
| cicids2017 | binary | random_forest | 1,613,418 / 403,353 / 504,195 | 0.998657 | 0.997716 | 0.997606 | 0.999941 | 0.999845 | 4.06e-13 |
| cicids2017 | binary | xgboost | 1,613,418 / 403,353 / 504,195 | 0.998983 | 0.999210 | 0.998190 | 0.999971 | 0.999923 | 1.43e-06 |
| unsw_nb15 | multiclass | random_forest | 79,410 / 19,858 / 52,283 | 0.649810 | 0.652209 | 0.483807 | 0.963839 | 0.563052 | 1.44e-15 |
| unsw_nb15 | multiclass | xgboost | 79,410 / 19,858 / 52,283 | 0.660195 | 0.698726 | 0.544965 | 0.970393 | 0.634462 | 3.81e-06 |
| unsw_nb15 | binary | random_forest | 80,648 / 20,163 / 52,640 | 0.777755 | 0.824573 | 0.776892 | 0.962248 | 0.960430 | 4.44e-15 |
| unsw_nb15 | binary | xgboost | 80,648 / 20,163 / 52,640 | 0.823632 | 0.856882 | 0.821063 | 0.969887 | 0.968754 | 8.34e-07 |

## Cleaning and split audit

Every occurrence of a feature vector with conflicting targets is quarantined; no majority-label assignment occurs. Duplicate unambiguous vectors are kept once. UNSW test features present in any original training row are removed from the test cohort, without moving test rows into training. Binary and multiclass tasks can retain different cohorts because ambiguity is evaluated against the selected target definition.

| Dataset/task | Raw rows | Ambiguous vectors / rows | Test-overlap vectors / rows | Other duplicate rows removed | Retained rows |
| --- | --- | --- | --- | --- | --- |
| cicids2017 / multiclass | 2,830,743 | 698 / 7,020 | 0 / 0 | 302,757 | 2,520,966 |
| cicids2017 / binary | 2,830,743 | 698 / 7,020 | 0 / 0 | 302,757 | 2,520,966 |
| unsw_nb15 / multiclass | 257,673 | 2,347 / 39,337 | 1,088 / 4,208 | 62,577 | 151,551 |
| unsw_nb15 / binary | 257,673 | 235 / 954 | 1,300 / 8,535 | 94,733 | 153,451 |

CIC uses a seeded stratified 64/16/20 holdout after complete deduplication, because the ML CSV release has no flow IDs, hosts or timestamps. This does not establish independence across hosts or capture days. UNSW keeps its original train/test source roles and derives 20% validation only from retained training vectors. Fitted imputers and categorical encoders use training rows only. Scores remain uncalibrated.

## Per-class test results

Read minority-class recall and support alongside aggregate accuracy. CIC's original web-attack label replacement characters are retained. Very small classes have wide uncertainty; these results are not an operational certification.

| Dataset/task/algorithm | Class | Test support | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- |
| cicids2017 / multiclass / random_forest | Bot | 392 | 0.0487 | 0.9923 | 0.0928 |
| cicids2017 / multiclass / random_forest | DDoS | 25,603 | 0.9989 | 0.9989 | 0.9989 |
| cicids2017 / multiclass / random_forest | DoS GoldenEye | 2,058 | 0.9538 | 0.9932 | 0.9731 |
| cicids2017 / multiclass / random_forest | DoS Hulk | 34,544 | 0.9917 | 0.9941 | 0.9929 |
| cicids2017 / multiclass / random_forest | DoS Slowhttptest | 1,047 | 0.9410 | 0.9895 | 0.9646 |
| cicids2017 / multiclass / random_forest | DoS slowloris | 1,078 | 0.9916 | 0.9907 | 0.9912 |
| cicids2017 / multiclass / random_forest | FTP-Patator | 1,187 | 1.0000 | 0.9992 | 0.9996 |
| cicids2017 / multiclass / random_forest | Heartbleed | 3 | 1.0000 | 1.0000 | 1.0000 |
| cicids2017 / multiclass / random_forest | Infiltration | 8 | 1.0000 | 0.6250 | 0.7692 |
| cicids2017 / multiclass / random_forest | Normal | 419,158 | 0.9995 | 0.9752 | 0.9872 |
| cicids2017 / multiclass / random_forest | PortScan | 18,052 | 0.9947 | 0.9988 | 0.9967 |
| cicids2017 / multiclass / random_forest | SSH-Patator | 644 | 0.9106 | 0.9969 | 0.9518 |
| cicids2017 / multiclass / random_forest | Web Attack � Brute Force | 295 | 0.1811 | 0.4746 | 0.2622 |
| cicids2017 / multiclass / random_forest | Web Attack � Sql Injection | 5 | 0.0571 | 0.8000 | 0.1067 |
| cicids2017 / multiclass / random_forest | Web Attack � XSS | 131 | 0.0591 | 0.8168 | 0.1101 |
| cicids2017 / multiclass / xgboost | Bot | 392 | 0.5842 | 1.0000 | 0.7375 |
| cicids2017 / multiclass / xgboost | DDoS | 25,603 | 0.9981 | 1.0000 | 0.9990 |
| cicids2017 / multiclass / xgboost | DoS GoldenEye | 2,058 | 0.9790 | 0.9981 | 0.9885 |
| cicids2017 / multiclass / xgboost | DoS Hulk | 34,544 | 0.9982 | 0.9992 | 0.9987 |
| cicids2017 / multiclass / xgboost | DoS Slowhttptest | 1,047 | 0.9576 | 0.9924 | 0.9747 |
| cicids2017 / multiclass / xgboost | DoS slowloris | 1,078 | 0.9754 | 0.9917 | 0.9834 |
| cicids2017 / multiclass / xgboost | FTP-Patator | 1,187 | 0.9950 | 1.0000 | 0.9975 |
| cicids2017 / multiclass / xgboost | Heartbleed | 3 | 1.0000 | 1.0000 | 1.0000 |
| cicids2017 / multiclass / xgboost | Infiltration | 8 | 1.0000 | 0.7500 | 0.8571 |
| cicids2017 / multiclass / xgboost | Normal | 419,158 | 1.0000 | 0.9985 | 0.9993 |
| cicids2017 / multiclass / xgboost | PortScan | 18,052 | 0.9946 | 0.9992 | 0.9969 |
| cicids2017 / multiclass / xgboost | SSH-Patator | 644 | 0.9954 | 1.0000 | 0.9977 |
| cicids2017 / multiclass / xgboost | Web Attack � Brute Force | 295 | 0.7316 | 0.6746 | 0.7019 |
| cicids2017 / multiclass / xgboost | Web Attack � Sql Injection | 5 | 0.4167 | 1.0000 | 0.5882 |
| cicids2017 / multiclass / xgboost | Web Attack � XSS | 131 | 0.3812 | 0.5878 | 0.4625 |
| cicids2017 / binary / random_forest | Malicious | 85,037 | 0.9957 | 0.9963 | 0.9960 |
| cicids2017 / binary / random_forest | Normal | 419,158 | 0.9992 | 0.9991 | 0.9992 |
| cicids2017 / binary / xgboost | Malicious | 85,037 | 0.9944 | 0.9996 | 0.9970 |
| cicids2017 / binary / xgboost | Normal | 419,158 | 0.9999 | 0.9989 | 0.9994 |
| unsw_nb15 / multiclass / random_forest | Analysis | 58 | 0.0000 | 0.0000 | 0.0000 |
| unsw_nb15 / multiclass / random_forest | Backdoor | 57 | 0.4250 | 0.5965 | 0.4964 |
| unsw_nb15 / multiclass / random_forest | DoS | 1,149 | 0.3914 | 0.4813 | 0.4317 |
| unsw_nb15 / multiclass / random_forest | Exploits | 7,041 | 0.8261 | 0.6951 | 0.7550 |
| unsw_nb15 / multiclass / random_forest | Fuzzers | 4,317 | 0.2469 | 0.8040 | 0.3778 |
| unsw_nb15 / multiclass / random_forest | Generic | 3,379 | 0.9986 | 0.8210 | 0.9011 |
| unsw_nb15 / multiclass / random_forest | Normal | 33,662 | 0.9995 | 0.5894 | 0.7415 |
| unsw_nb15 / multiclass / random_forest | Reconnaissance | 2,213 | 0.6170 | 0.9209 | 0.7389 |
| unsw_nb15 / multiclass / random_forest | Shellcode | 364 | 0.1329 | 0.9396 | 0.2328 |
| unsw_nb15 / multiclass / random_forest | Worms | 43 | 0.0927 | 0.6744 | 0.1629 |
| unsw_nb15 / multiclass / xgboost | Analysis | 58 | 0.0000 | 0.0000 | 0.0000 |
| unsw_nb15 / multiclass / xgboost | Backdoor | 57 | 0.2868 | 0.6842 | 0.4041 |
| unsw_nb15 / multiclass / xgboost | DoS | 1,149 | 0.3124 | 0.5936 | 0.4094 |
| unsw_nb15 / multiclass / xgboost | Exploits | 7,041 | 0.8144 | 0.7059 | 0.7562 |
| unsw_nb15 / multiclass / xgboost | Fuzzers | 4,317 | 0.2441 | 0.8258 | 0.3768 |
| unsw_nb15 / multiclass / xgboost | Generic | 3,379 | 0.9666 | 0.8730 | 0.9174 |
| unsw_nb15 / multiclass / xgboost | Normal | 33,662 | 0.9975 | 0.5910 | 0.7423 |
| unsw_nb15 / multiclass / xgboost | Reconnaissance | 2,213 | 0.8076 | 0.9178 | 0.8591 |
| unsw_nb15 / multiclass / xgboost | Shellcode | 364 | 0.1948 | 0.9588 | 0.3237 |
| unsw_nb15 / multiclass / xgboost | Worms | 43 | 0.5455 | 0.8372 | 0.6606 |
| unsw_nb15 / binary / random_forest | Malicious | 18,978 | 0.6198 | 0.9924 | 0.7630 |
| unsw_nb15 / binary / random_forest | Normal | 33,662 | 0.9935 | 0.6567 | 0.7908 |
| unsw_nb15 / binary / xgboost | Malicious | 18,978 | 0.6772 | 0.9761 | 0.7996 |
| unsw_nb15 / binary / xgboost | Normal | 33,662 | 0.9820 | 0.7377 | 0.8425 |

## Saved evidence

Each artifact directory contains the trusted model, fitted pipeline, label encoder, feature schema, metadata, complete validation/test metrics and SHAP verification examples. The metrics include weighted precision/recall/F1, confusion matrices and per-class false-positive/false-negative rates. Confusion-matrix figures are saved under the ignored results directory. SHAP is checked on a real held-out row per actual class, with finite nonzero contributions and additivity within 0.001 of RF probabilities or XGBoost raw margins.

- cicids2017 / multiclass / random_forest: [metadata](../trained_models/cicids2017/random_forest_multiclass_20261202T082117213605Z/metadata.json), [SHAP evidence](../trained_models/cicids2017/random_forest_multiclass_20261202T082117213605Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/random_forest_multiclass_20261202T082117213605Z.png); registry ID: 85a8c59b-6947-4882-bc52-980103f404dc.
- cicids2017 / multiclass / xgboost: [metadata](../trained_models/cicids2017/xgboost_multiclass_20261202T082744315236Z/metadata.json), [SHAP evidence](../trained_models/cicids2017/xgboost_multiclass_20261202T082744315236Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/xgboost_multiclass_20261202T082744315236Z.png); registry ID: 83b1f979-8688-4a09-8d00-2bdf375836f0.
- cicids2017 / binary / random_forest: [metadata](../trained_models/cicids2017/random_forest_binary_20261202T081224090485Z/metadata.json), [SHAP evidence](../trained_models/cicids2017/random_forest_binary_20261202T081224090485Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/random_forest_binary_20261202T081224090485Z.png); registry ID: d978678e-4dcf-459a-a831-be8e54b2e347.
- cicids2017 / binary / xgboost: [metadata](../trained_models/cicids2017/xgboost_binary_20261202T081501442331Z/metadata.json), [SHAP evidence](../trained_models/cicids2017/xgboost_binary_20261202T081501442331Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/xgboost_binary_20261202T081501442331Z.png); registry ID: 57afe6df-afae-4a4e-ad25-1a893d446d37.
- unsw_nb15 / multiclass / random_forest: [metadata](../trained_models/unsw_nb15/random_forest_multiclass_20261202T073932775453Z/metadata.json), [SHAP evidence](../trained_models/unsw_nb15/random_forest_multiclass_20261202T073932775453Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/random_forest_multiclass_20261202T073932775453Z.png); registry ID: 9e099f07-95cf-4f34-969c-b6530cf2faa9.
- unsw_nb15 / multiclass / xgboost: [metadata](../trained_models/unsw_nb15/xgboost_multiclass_20261202T074014543130Z/metadata.json), [SHAP evidence](../trained_models/unsw_nb15/xgboost_multiclass_20261202T074014543130Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/xgboost_multiclass_20261202T074014543130Z.png); registry ID: 52094b04-bcd0-4aa0-9157-47e91f2f1a35.
- unsw_nb15 / binary / random_forest: [metadata](../trained_models/unsw_nb15/random_forest_binary_20261202T074200019625Z/metadata.json), [SHAP evidence](../trained_models/unsw_nb15/random_forest_binary_20261202T074200019625Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/random_forest_binary_20261202T074200019625Z.png); registry ID: 23502840-370b-4127-9f19-5f94c7fc46b1.
- unsw_nb15 / binary / xgboost: [metadata](../trained_models/unsw_nb15/xgboost_binary_20261202T074211281688Z/metadata.json), [SHAP evidence](../trained_models/unsw_nb15/xgboost_binary_20261202T074211281688Z/shap_verification.json), [confusion matrix](../results/confusion_matrices/xgboost_binary_20261202T074211281688Z.png); registry ID: 322c3aa8-4f5f-4f26-baba-eddba1ff4330.

Small CSV upload examples copy actual normalized held-out measurements and targets, one schema-valid row per class. Their companion provenance files identify the prepared source checksum and exact source row numbers. These are functional examples, not representative evaluation samples:

- cicids2017 / binary: [CSV](../datasets/samples/cicids2017_binary_heldout_examples.csv), [provenance](../datasets/samples/cicids2017_binary_heldout_examples.provenance.json).
- cicids2017 / multiclass: [CSV](../datasets/samples/cicids2017_multiclass_heldout_examples.csv), [provenance](../datasets/samples/cicids2017_multiclass_heldout_examples.provenance.json).
- unsw_nb15 / binary: [CSV](../datasets/samples/unsw_nb15_binary_heldout_examples.csv), [provenance](../datasets/samples/unsw_nb15_binary_heldout_examples.provenance.json).
- unsw_nb15 / multiclass: [CSV](../datasets/samples/unsw_nb15_multiclass_heldout_examples.csv), [provenance](../datasets/samples/unsw_nb15_multiclass_heldout_examples.provenance.json).

## Reproduce

From the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/download_datasets.py
.\.venv\Scripts\python.exe scripts/run_dataset_pipeline.py --skip-download --register
```

Matching verified downloads, prepared splits and models are reused. Unexpected raw checksums are preserved and rejected. An incomplete preparation directory is kept for investigation; use a new output directory for a clean retry. No PCAPs or Semester IV modules are downloaded or implemented.

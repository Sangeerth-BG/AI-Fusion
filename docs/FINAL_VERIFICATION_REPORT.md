# Implementation verification report

Updated 2026-12-02 following dependency installation and the completed full dataset/ML workflow.

## Verified installation

Python 3.12.10 and all backend/ML/testing requirements are installed in the repository virtual environment. Frontend dependencies are installed and locked. Native PostgreSQL 17.12-2 plus pgAdmin 4 are available in the project's ignored local runtime directory; the binary archive matched the publisher's SHA-256 checksum.

Generated private credentials configure a restricted application role and separate main/test databases. Both databases are at migration 0001; Alembic reports no schema drift. Secrets were not printed and their file ACLs are restricted to the current user.

The backend started and its health endpoint confirmed a connected, migrated PostgreSQL database. The frontend started, returned HTTP 200 and rendered the real login page at desktop/mobile widths without horizontal overflow.

## Executed checks

| Check | Result |
| --- | --- |
| Full Python suite, PostgreSQL opt-in enabled | 35 passed; no failed/skipped tests |
| PostgreSQL integration subset | 4 passed, including CLI provisioning and complete CSV/prediction/SHAP/persistence/alert/dashboard workflow |
| Frontend Vitest suite | 12 passed |
| Frontend production build | Passed |
| Dependency compatibility | pip check passed |
| Installed Python advisory scan | No known vulnerabilities at scan time |
| npm advisory scan | Zero known vulnerabilities at scan time |
| Syntax/source consistency | Passed |

Non-failing warnings remain for third-party deprecations (Starlette's legacy httpx TestClient integration and Matplotlib/Pyparsing) and Vite's bundle size. Audit results are advisory-database snapshots, not proof of absence of all security defects.

## Actual model output

Two multiclass synthetic demonstration models were trained on the same 192/48/60 train/validation/test split and registered locally. Random Forest test accuracy/macro F1: 1.000000/1.000000. XGBoost: 0.983333/0.983323. Full metrics and artifacts exist in the ignored output directories. These results are artificial-fixture measurements and are not CICIDS2017/UNSW-NB15 or real-world detection performance.

Binary and multiclass RF/XGBoost training, actual SHAP contributions and artifact checksum rejection also passed in isolated automated tests. PostgreSQL tests roll back their fixture writes and do not mutate the main database's event history.

## Dataset download verification

Official UNSW training/test CSVs downloaded and parsed: 175,341/82,332 rows, 45 columns each, consistent binary/multiclass labels. CICIDS2017 downloaded from an explicitly identified public mirror pinned to a repository revision: eight CSVs, 2,830,743 rows, 79 columns each. Its archive matched the mirror's LFS SHA-256 and passed ZIP CRC checks. All ten CSVs parsed fully and passed required adapter-header checks. Raw files are ignored by Git. See [provenance, caveats and checksums](DATASET_DOWNLOADS.md). These checks do not establish trained performance.

## Full dataset model verification

Full preprocessing without sampling completed for both binary and multiclass tasks. Every ambiguous vector occurrence was quarantined and audited; unambiguous duplicates were removed. UNSW train/test source roles were preserved and overlapping test vectors excluded. CIC retained all 15 multiclass categories. Eight RF/XGBoost models were trained/evaluated on matched algorithm-pair splits and registered locally.

Real held-out examples from every actual class passed prediction and finite, nonzero SHAP checks for all eight models. Full contribution sums matched RF probabilities/XGBoost raw margins within 0.001. Complete metrics, minority-class errors, exact exclusions, registry IDs and figures are in [DATASET_PIPELINE_RESULTS.md](DATASET_PIPELINE_RESULTS.md). Small real-data upload examples have source-row/checksum provenance; they are functional examples, not performance samples. The repeat download-script run reused every original release and confirmed its unchanged hashes.

The registry check at dataset completion found ten total models (eight dataset models plus two synthetic demonstrations), zero permanent application users and zero application events. The initial permanent `admin` account was subsequently provisioned and verified on 2026-12-03: active, assigned the Administrator role, with a stored password hash and provisioning audit record. Each of the eight model records matched its requested dataset/task. All four real holdout example CSVs passed the actual backend CSV parser against both matching model schemas: 15 CIC multiclass, 10 UNSW multiclass and two binary examples per dataset. No training traffic was imported as application events.

The original CSV upload incompatibility with CIC's known duplicate export header was reproduced on an actual raw row and fixed with a dataset-specific regression test. Other duplicate headers remain rejected. Numeric infinity sentinels in CIC processed inputs use training-fitted imputation while raw strings remain evidence. CPU fitting uses bounded hashing and float32 matrices. No Semester IV functionality or raw PCAPs were added.

## Remaining acceptance

- Initial administrator setup is complete. The user chose the password privately; a read-only database check verified the active `admin` account, Administrator role and provisioning audit record. The CLI also passed isolated test-database provisioning and password-error regression checks.
- Authenticated desktop/mobile browser flows have not yet been visually verified. The real login page was inspected; API and component tests cover authentication and prediction behavior.
- pgAdmin files are installed; its graphical startup has not been tested interactively.
- Dataset execution is complete. Evaluation still has documented limits: cleaned cohorts, small minority classes, lower UNSW multiclass performance, uncalibrated scores and no CIC host/day independence or operational certification. CIC mirror provenance and original label-text artifacts remain explicit.
- Full third-semester acceptance remains open for those checks. Semester IV features remain intentionally unimplemented.

For restart, pgAdmin and administrator commands see [LOCAL_INSTALLATION.md](LOCAL_INSTALLATION.md). For complete results, source changes and next steps see [IMPLEMENTATION_STATUS.md](../IMPLEMENTATION_STATUS.md).

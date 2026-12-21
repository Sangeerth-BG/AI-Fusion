# AI-SHIELD Fusion — implementation status

Updated: 2026-12-03 after verified administrator provisioning; dataset/ML results were completed on 2026-12-02.

## Current outcome

The requested dataset/ML workflow is complete: verified original CSV releases, full-file preprocessing without sampling, separate binary/multiclass Random Forest and XGBoost models for both datasets, held-out evaluation, actual SHAP/additivity checks and eight local model registrations. Raw files remain unchanged. CIC uses a documented pinned public mirror; UNSW came from its publisher-linked download. **The initial administrator is provisioned and verified; the complete application milestone still awaits signed-in desktop/mobile browser acceptance.** No operational detection quality is certified.

| Phase | Weight | Verification status |
| --- | --- | --- |
| 1: Project foundation | 10% | Local acceptance passed: Python/frontend builds, running API/UI, PostgreSQL, migration and schema check |
| 2: Authentication/dashboard | 10% | Automated login, expiry, RBAC, revocation, audit, real dashboard SQL and CLI provisioning passed; initial main-database admin verified active with Administrator role and provisioning audit; signed-in browser review remains |
| 3: Dataset preparation | 5% | Ten raw CSVs verified; full binary/multiclass preparation completed, with audited ambiguity quarantine, deduplication and disjoint saved splits |
| 4: Intrusion detection | 15% | Eight full-cohort RF/XGBoost models evaluated, SHAP/additivity verified and registered; PostgreSQL workflow passed; signed-in visual acceptance remains |

Third-semester target: 40%. Fourth-semester reserved scope: 60%. No fourth-semester tables or working modules were added.

## Installed environment

- Python **3.12.10** installed for this user and selected for the repository's `.venv`; the previous venv used Python 3.13.
- pip **26.3**; all pinned backend/ML/testing packages installed. `pip check` reports no broken requirements.
- Node.js **24.20.0**, npm **11.19.0**, Git and VS Code already available.
- Frontend packages installed with a generated [package-lock.json](frontend/package-lock.json).
- Native PostgreSQL **17.12-2** binaries and included pgAdmin 4 extracted under ignored `.runtime/postgresql/pgsql/`. The archive was verified against the publisher's SHA-256 checksum. This installation is project-local, not a Windows service.
- PostgreSQL cluster runs only on **127.0.0.1:5432**. The restricted `ai_shield_app` role and `ai_shield_fusion` / `ai_shield_fusion_test` databases were created.
- A private `.env` contains generated database credentials and a JWT secret. The PostgreSQL superuser secret is in `.runtime/postgres-superuser-password`. File permissions restrict both secret files to the current Windows user; neither is tracked or printed in reports.
- Restart/pgAdmin instructions: [LOCAL_INSTALLATION.md](docs/LOCAL_INSTALLATION.md).

## Database and runtime verification

- Alembic revision **0001** applied successfully to both application and separate test databases.
- `alembic current`: **0001 (head)**. `alembic check`: **No new upgrade operations detected**.
- All eight application tables, constraints/indexes and default roles exist. The documented extra `users.token_version` supports atomic session revocation.
- Backend Uvicorn startup passed at localhost:8000; `/health` returned HTTP 200 with `status=ok`, `database=connected`, `migration=0001`.
- Frontend Vite startup passed at localhost:5173; frontend HTTP request returned 200.
- The real browser rendered the login page at desktop 1440px and mobile 375px widths without horizontal overflow. Signed-in browser flows are not yet inspected.
- The user's permanent `admin` account was provisioned through the private CLI prompt on 2026-12-03. A read-only database check verified its active state, Administrator role, stored password hash and `users.admin_provisioned` audit record. No password or hash is included in this report. Earlier CLI tests used a unique temporary account in the separate test database, then removed that test account/audit data.

## Tests actually executed

| Command/check | Latest outcome |
| --- | --- |
| `RUN_POSTGRES_TESTS=1 python -m pytest -q --tb=short` | **35 passed**, zero failed/skipped; 15 third-party deprecation warnings |
| PostgreSQL integration subset | **4 passed**, including CLI administrator provisioning |
| `npm.cmd --prefix frontend test` | **12 passed** |
| `npm.cmd --prefix frontend run build` | Passed; Vite reports a non-failing bundle size warning |
| `python -m pip check` | No broken requirements |
| `python -m pip_audit` | No known vulnerabilities found in installed environment at scan time |
| `npm.cmd --prefix frontend audit --audit-level=low` | Zero known vulnerabilities at scan time |
| Python syntax/source consistency checks | Passed; ORM/migration inventories and requested endpoint sets match |
| VS Code Problems | No diagnostics reported at latest check |

The four integration tests verify actual PostgreSQL login/RBAC/audits/revocation, CSV → inference → SHAP → event/prediction/alert persistence → dashboard counts, alert updates, invalid upload rejection, and secure CLI account creation. Tests use a separately named `_test` database and roll back fixture writes. No destructive tests were run against the application database.

## Dataset and model results

Dataset acquisition is complete: **CICIDS2017: eight CSVs, 2,830,743 rows** from a pinned public mirror of the ML archive; **UNSW-NB15: 175,341 training and 82,332 test rows** from the official publisher-linked SharePoint. All ten files parsed fully and passed required-header checks. CIC ZIP SHA-256 matches the mirror's LFS digest; archive CRC passed. UNSW binary/multiclass labels agree throughout. Raw bytes are preserved and ignored by Git. The final repeat download-script run reused all releases without downloading or editing them. See [download verification](docs/DATASET_DOWNLOADS.md), [source/checksum manifest](datasets/DOWNLOAD_MANIFEST.json) and [missing-value/class summary](datasets/DATASET_SUMMARY.json).

Full-file processing used disk-backed duplicate indexes and no sampling. For each task, every occurrence of an ambiguously labelled vector was quarantined; no majority label was selected. CIC excluded 7,020 ambiguous rows and 302,757 other duplicate rows, retaining 2,520,966 vectors and all 15 original classes for multiclass. UNSW multiclass excluded 39,337 ambiguous rows, 4,208 test-overlap rows and 62,577 other duplicates, retaining 151,551 vectors. Its binary task retained 153,451 vectors after 954 ambiguous, 8,535 test-overlap and 94,733 other duplicate rows were excluded. Original UNSW source roles were preserved; no test row was moved into training.

**Actual held-out cleaned-cohort results:**

| Dataset | Task | Random Forest accuracy / macro F1 | XGBoost accuracy / macro F1 |
| --- | --- | --- | --- |
| CICIDS2017 | Binary | 0.998657 / 0.997606 | 0.998983 / 0.998190 |
| CICIDS2017 | Multiclass | 0.978471 / 0.746470 | 0.998354 / 0.885529 |
| UNSW-NB15 | Binary | 0.777755 / 0.776892 | 0.823632 / 0.821063 |
| UNSW-NB15 | Multiclass | 0.649810 / 0.483807 | 0.660195 / 0.544965 |

Every algorithm pair uses identical saved splits. All eight models passed real held-out inference and finite, nonzero SHAP checks for each actual class, plus full SHAP additivity with maximum residual below 0.001. Eight models are registered alongside the two synthetic demonstrations. [Complete results](docs/DATASET_PIPELINE_RESULTS.md) include validation/test metrics, per-class recall/FPR/FNR, confusion matrices, exact cohorts, training configurations, registry IDs, SHAP evidence and real held-out upload examples. [Machine-readable results](datasets/PIPELINE_RESULTS.json) preserve the numerical evidence.

These measurements describe deduplicated, unambiguous retained cohorts, not the unmodified official benchmark or operational traffic. CIC's stratified ML-CSV split does not establish independence across hosts/days. Small minority classes and UNSW's lower multiclass macro F1 remain material limitations. No model was selected or tuned using test scores.

The labelled [synthetic fixture](datasets/samples/synthetic_demo.csv) contains 300 artificial rows: 100 Normal, 100 DoS, 100 Reconnaissance. It has five measurement features and no fabricated IPs/timestamps. Saved development splits contain 192 training, 48 validation and 60 test rows.

**Actual synthetic demonstration results only — these do not establish real-world detection quality:**

| Algorithm | Classification | Test accuracy | Macro F1 | Registered |
| --- | --- | --- | --- | --- |
| Random Forest | Multiclass | 1.000000 | 1.000000 | Yes |
| XGBoost | Multiclass | 0.983333 | 0.983323 | Yes |

Both use identical saved split fingerprints. Artifacts, fitted preprocessing/encoders, feature schemas, metadata, metrics and confusion matrices were generated under ignored [trained_models/](trained_models/), [datasets/processed/](datasets/processed/) and [results/](results/). Unit tests additionally trained binary models in temporary directories. SHAP tests returned actual nonzero feature contributions.

## Files created or modified during installation

- [backend/requirements.txt](backend/requirements.txt): updated FastAPI/Starlette, JWT, multipart and Pytest pins after observed advisories; added pip-audit.
- [backend/requirements.lock.txt](backend/requirements.lock.txt): actual installed direct/transitive Python versions.
- [frontend/package.json](frontend/package.json) and [package-lock.json](frontend/package-lock.json): compatible patched Axios/Router/Vite/Vitest versions and dependency lock.
- [scripts/local_postgres.py](scripts/local_postgres.py): repeatable native local cluster setup/start/stop/status with generated secrets and port/data-directory guards.
- [backend/app/database/connection.py](backend/app/database/connection.py): five-second connection timeout.
- [backend/tests/conftest.py](backend/tests/conftest.py): preserve actual test-database credentials for integration tests.
- [backend/tests/test_integration.py](backend/tests/test_integration.py): bounded connections and real secure CLI provisioning coverage/cleanup.
- [frontend/src/test/app.test.jsx](frontend/src/test/app.test.jsx): account for observed jsdom required-file validity mismatch while exercising real upload state/FormData submission.
- [.gitignore](.gitignore): local runtime/data/secrets excluded. The unused optional Docker configuration and its initialization helper were removed during workspace cleanup; the native PostgreSQL setup remains supported.
- [README.md](README.md), [local installation guide](docs/LOCAL_INSTALLATION.md), [testing report](docs/TESTING_REPORT.md), [evaluation notes](docs/MODEL_EVALUATION.md) and [verification report](docs/FINAL_VERIFICATION_REPORT.md): current results and remaining steps.

The original workspace was empty. All application source was created in this session, and the attached brief remains untouched. Git is initialized on main; no commits were created. Private runtime files, raw/processed datasets and model binaries are ignored.

## Issues observed and resolved

- Initial npm audit: seven vulnerable packages. Compatible upgrades, including Vitest 4.1.12, reduced current npm advisories to zero.
- Initial Python audit: 48 advisories across five packages. Updated compatible pins and pip; current audit reports zero known advisories.
- Windows localhost resolved to IPv6 before the IPv4-only cluster, stalling connections. Project configuration now uses 127.0.0.1, with bounded connection timeouts.
- Integration fixtures incorrectly replaced the real test database password with a unit-test placeholder. Corrected fixture scope; integration tests now pass.
- jsdom reported a required file missing despite its populated FileList. The test verifies upload state and directly submits the handler; native browser CSV interaction remains a browser-review item.
- Windows getpass reads a real console even when stdin is piped. The unattended CLI test uses its non-console fallback; the production CLI retains interactive hidden-password prompts.
- Administrator setup fix (2026-12-03): password length/mismatch failures now re-prompt with generic messages; schema failures no longer display entered passwords in validation tracebacks. Four input-handling regression cases and the PostgreSQL CLI provisioning test passed (5 focused checks). The user then completed private password entry and the permanent account was verified.
- Full UNSW preprocessing exposed conflicting targets on identical measurements. Investigated the actual label groups, then explicitly quarantined every occurrence in processed copies; originals and audit hashes/counts remain available.
- Large CIC audit queries traversed payloads through an unsuitable SQLite index. A runtime stack and query-plan check identified the cause. Added a compact covering audit index and sequential payload export; completed ingestion was recovered only after full raw re-scan/schema/row-count checks.
- CIC's original CSV repeats Fwd Header Length. The upload parser now recognizes only that known CIC export duplicate, preserves it as raw metadata and excludes it from inputs. Known CIC infinite/NaN measurements use fitted imputation; other duplicate/invalid columns remain rejected. A real original row and regression test verified the fix.
- Full fitting uses bounded temporary hashing, float32 model matrices and released raw frames; worker counts are recorded. Fifteen-class confusion matrices were resized and visually checked for readable labels/counts.

## Remaining user setup and acceptance work

1. Administrator setup is complete: sign in as `admin` using the password chosen in the private prompt. No hardcoded or default administrator credentials exist. Restart/account instructions remain in [LOCAL_INSTALLATION.md](docs/LOCAL_INSTALLATION.md).
2. Start the local services and sign in at localhost:5173. Eight dataset models and two separate synthetic models are registered; inspect manual prediction, small CSV batches, alerts, evaluation and administration screens.
3. Use the small real held-out upload examples linked in the [results report](docs/DATASET_PIPELINE_RESULTS.md), within the app's batch limits. Review minority-class results and the cleaned-cohort limitations when presenting the models.
4. Complete signed-in desktop/mobile browser acceptance before certifying the full application milestone. Dataset acquisition, full preparation, training, evaluation and supported SHAP verification are complete.

Next application acceptance task: signed-in desktop/mobile demonstration. The requested download and full ML workflow is complete within Semester III scope; Semester IV features remain unimplemented.

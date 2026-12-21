# Testing report

Latest execution (2026-12-02, Python 3.12.10): **35 Python tests passed** with PostgreSQL integration enabled, including four integration tests; **12 frontend tests passed**; production frontend build passed. Installed dependency advisory scans returned zero known vulnerabilities after compatible upgrades. See the status report and [actual dataset run evidence](DATASET_PIPELINE_RESULTS.md) for full-file execution beyond the isolated regression tests.

This file describes the suite; [IMPLEMENTATION_STATUS.md](../IMPLEMENTATION_STATUS.md) is the source of truth for executed commands, outcomes and blockers. A written test is not a passing test.

## Coverage

- Backend unit tests: Argon2 verification, invalid hash/password, JWT expiry/tampering, secret validation, weak-password rejection, category/evidence risk policy, unauthenticated endpoints, role denial, CSV schema/encoding/malformed records/targets/row limits, nonfinite values. The exact known CIC duplicate export header is accepted only in CIC context and excluded from model inputs; known nonfinite CIC measurements map to missing while original strings remain raw evidence. Other duplicate headers remain rejected.
- ML tests: actual header normalization, per-dataset validation, training-only imputation and categorical encoding, unknown categories, target exclusion, UNSW separate-test requirement, binary and multiclass RF/XGBoost training, saved metrics, trusted artifact loading/checksum failures and actual SHAP values.
- Dataset workflow tests: checksum-based download reuse without repeat requests, unexpected-byte preservation, HTML rejection, whole-vector ambiguity quarantine, duplicate removal, chunk-independent splits, completed-index recovery and UNSW official-role/overlap preservation independent of test targets.
- Frontend tests: login and show/hide password, login error, protected routes/loading/permission denial, backend-derived dashboard values/empty state/errors, dynamic fields, manual prediction submission/results, CSV FormData upload, unavailable models, viewer access and alert filter API queries.
- PostgreSQL opt-in tests: migration version/connectivity, secure login/logout revocation, invalid login audit, viewer RBAC, persisted dashboard reads, complete CSV → inference → SHAP → event/prediction/alert → dashboard update, audit records, alert status update and rejected-upload persistence invariants.

## Isolation and commands

Default `python -m pytest -q` skips database tests unless `RUN_POSTGRES_TESTS=1`. A separate `_test` database must already be migrated. The guard refuses the main application database name. Fixtures use nested transactions/savepoints, then roll back their own rows. They do not drop/create tables or wipe the main database. See [README](../README.md#7-tests-and-production-builds).

Frontend: `npm.cmd --prefix frontend test`; release build: `npm.cmd --prefix frontend run build`. ML training tests use small labelled synthetic fixtures in temporary directories and do not claim official detection performance.

## Security review

Source controls include parameterized SQLAlchemy operations, Argon2, JWT issuer/audience/expiry/revocation, explicit CORS, Origin checks, CSRF, body/file/row limits, trusted artifact root/checksum and server-side RBAC. Cookie Secure must be enabled behind HTTPS for a future deployment. Login limits share PostgreSQL state across API workers. Do not trust forwarded IP headers without an explicitly configured proxy.

Dependency versions are recorded in the Python requirements and frontend package manifest. Run `pip check`, `pip-audit` and `npm audit` against current advisories before deployment. An unexecuted advisory scan is not a clean security bill. Update dependencies only with regression tests and retrain serialized models after library changes.

## Remaining practical validation

Full raw verification and unsampled dataset preparation/training/evaluation/SHAP runs are now recorded in the results report, including real rare-class supports and all exclusions. PostgreSQL migrations/provisioning and isolated integration tests passed. Initial administrator setup was verified complete on 2026-12-03; signed-in desktop/mobile visual acceptance remains. Four CLI password-error regression cases and the isolated PostgreSQL CLI provisioning test passed after the password-validation fix. Testing does not establish independent publisher authenticity for the CIC mirror, attack causation, score calibration, host/day independence or production capacity. Review current execution status before an academic demonstration.

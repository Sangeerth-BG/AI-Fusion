# AI-SHIELD Fusion

**Local installation and the dataset/ML workflow are ready.** Python 3.12 dependencies, frontend packages and project-local PostgreSQL/pgAdmin are present. Eight full-cohort CICIDS2017/UNSW-NB15 models and two separately labelled synthetic demonstrations are registered. See [actual evaluation and SHAP results](docs/DATASET_PIPELINE_RESULTS.md), including cleaned-cohort limitations. The initial `admin` account is provisioned and verified active with the Administrator role. Use [local restart/account instructions](docs/LOCAL_INSTALLATION.md) to start the app, then complete signed-in browser acceptance. [Verification status](IMPLEMENTATION_STATUS.md) distinguishes completed work from remaining application acceptance.

An explainable network intrusion analysis platform for the **40% Semester III milestone** of an MCA cybersecurity project. FastAPI, PostgreSQL, React/Vite, Random Forest, XGBoost and SHAP form a defensive, locally hosted application. Semester IV modules remain disabled navigation labels.

The application stores evidence, predictions, alerts and audit records. A model prediction is **not a confirmed incident**. Model scores are uncalibrated. Synthetic fixtures and their evaluation results are explicitly demonstration only.

## Implementation and verification

Read [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for actual execution results, prerequisites and acceptance gates. Source availability does not imply a completed milestone. PostgreSQL connectivity, official dataset validation and complete integration require the prerequisites below.

## 1. Install prerequisites on Windows 11

Install [Python 3.12](https://www.python.org/downloads/windows/), [Node.js LTS](https://nodejs.org/en/download), [Git](https://git-scm.com/download/win), [PostgreSQL 17 with pgAdmin 4](https://www.postgresql.org/download/windows/) and [VS Code](https://code.visualstudio.com/). Select **Add Python to PATH** and keep the PostgreSQL server password private. No GPU is needed.

If Windows Package Manager is available, these commands install the prerequisites (review installer prompts):

```powershell
winget install --id Python.Python.3.12 --exact
winget install --id OpenJS.NodeJS.LTS --exact
winget install --id Git.Git --exact
winget install --id PostgreSQL.PostgreSQL.17 --exact --interactive
winget install --id Microsoft.VisualStudioCode --exact
```

Open a new PowerShell terminal and this repository in VS Code. Run commands from the repository root unless a step says otherwise. Prefer the Microsoft Python extension and select the repository's virtual environment with **Python: Select Interpreter**.

```powershell
node --version
npm.cmd --version
git --version
py -3.12 --version
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend install
$env:PYTHONPATH = "$PWD;$PWD\backend"
```

Python 3.12 is the intended deployment runtime. The development machine may offer Python 3.13; see the status document for what was actually tested. Do not assume that checks on one Python version certify another.

## 2. Create PostgreSQL databases and restricted user

Use pgAdmin: register the local PostgreSQL server, open Query Tool on the `postgres` maintenance database as a superuser, and run the role creation first. Use a new, long password of your own. The following `psql` workflow prompts for it without putting it in shell history:

```powershell
$env:Path += ';C:\Program Files\PostgreSQL\17\bin'
psql -h localhost -U postgres -d postgres
```

Inside `psql`:

```sql
CREATE ROLE ai_shield_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
\password ai_shield_app
CREATE DATABASE ai_shield_fusion OWNER ai_shield_app;
CREATE DATABASE ai_shield_fusion_test OWNER ai_shield_app;
REVOKE ALL ON DATABASE ai_shield_fusion FROM PUBLIC;
REVOKE ALL ON DATABASE ai_shield_fusion_test FROM PUBLIC;
\connect ai_shield_fusion
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO ai_shield_app;
\connect ai_shield_fusion_test
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO ai_shield_app;
\quit
```

In pgAdmin, use **Login/Group Roles → Create**, set the password in Definition, enable login, leave superuser/database/role creation disabled. Create the two databases with this role as owner, then apply the REVOKE/GRANT SQL in each database. Back up existing databases before changing permissions.

The owner role is restricted at cluster level and can migrate its own databases. For a deployed service, separate the migration owner from a runtime role with only table SELECT/INSERT/UPDATE and sequence permissions. This project is intended for local development.

## 3. Configure environment and migrate

```powershell
.\scripts\initialize_env.ps1
code .env
```

The script refuses to overwrite an existing environment file and generates a random JWT secret without printing it. Set `DATABASE_PASSWORD` to your role password. If a dotenv value contains special characters, quote it according to dotenv syntax. Keep `.env` private. Leave CORS restricted to the frontend origin. Keep `COOKIE_SECURE=false` for local HTTP; use `true` with HTTPS in future deployment.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\backend"
python -m alembic -c backend\alembic.ini upgrade head
python -m alembic -c backend\alembic.ini current
python -m app.cli create-admin --username admin --email you@example.com --full-name 'Your Name'
```

Administrator provisioning prompts for a password of at least 12 characters and confirmation. There are no default credentials or public registration. Migration `0001` creates eight application tables plus Alembic's version table, seeds three roles and adds database constraints/indexes. `users.token_version` is an extra security field for session revocation.

## 4. Start the application

Open two PowerShell terminals in the repository root:

```powershell
# Terminal 1
.\scripts\start_backend.ps1
```

```powershell
# Terminal 2
.\scripts\start_frontend.ps1
```

- Frontend: <http://localhost:5173>
- API: <http://localhost:8000>
- Swagger: <http://localhost:8000/docs>
- Health/database readiness: <http://localhost:8000/health>

VS Code also provides **Terminal → Run Task → Fusion: backend / Fusion: frontend**. Both servers bind to loopback. Use `localhost` consistently for the frontend and API so the session and CSRF cookies share a host. No public exposure is configured.

Sign in with your provisioned account. Empty tables and charts are expected until you analyze evidence. No statistics or predictions are fabricated.

## 5. Run a clearly labelled synthetic demonstration

```powershell
$env:PYTHONPATH = "$PWD;$PWD\backend"
python scripts\generate_sample_data.py --rows 300
python -m ml.preprocessing.prepare --dataset synthetic_demo --input datasets/samples/synthetic_demo.csv --output datasets/processed/demo_multiclass
python -m ml.training.train_random_forest --prepared datasets/processed/demo_multiclass --trees 150 --max-depth 12
python -m ml.training.train_xgboost --prepared datasets/processed/demo_multiclass --trees 150 --max-depth 6
```

The output identifies actual artifact directories. Register the two metadata files generated by training. This PowerShell loop registers all current demo metadata; run it once per new model (repeat registration returns a uniqueness conflict):

```powershell
Get-ChildItem trained_models\synthetic_demo -Filter metadata.json -Recurse | ForEach-Object {
    python -m app.cli register-model --metadata $_.FullName
}
```

In Intrusion Detection select **Synthetic demonstration** and a model. Upload `datasets/samples/synthetic_demo.csv`, or choose Manual input and enter every schema field. Check the result's model score, triage risk and actual SHAP contributions. Look for persisted events in Network History and qualifying alerts in Security Alerts. Return to Overview to inspect database-derived counts.

For binary models, prepare a separate directory:

```powershell
python -m ml.preprocessing.prepare --dataset synthetic_demo --input datasets/samples/synthetic_demo.csv --output datasets/processed/demo_binary --classification binary
python -m ml.training.train_random_forest --prepared datasets/processed/demo_binary
python -m ml.training.train_xgboost --prepared datasets/processed/demo_binary
```

Synthetic labels encode artificial patterns intended to exercise software. Good fixture accuracy is **not evidence of real-world detection quality**.

## 6. Obtain and prepare official datasets

The labelled CSV releases are downloaded locally: CICIDS2017 (2,830,743 rows, from an explicitly recorded public mirror) and the official UNSW-NB15 training/test files (175,341/82,332 rows). See [download verification and provenance](docs/DATASET_DOWNLOADS.md), the [checksum manifest](datasets/DOWNLOAD_MANIFEST.json), [raw missing-value/class summary](datasets/DATASET_SUMMARY.json) and [actual pipeline results](docs/DATASET_PIPELINE_RESULTS.md). The reusable full workflow is:

```powershell
.\.venv\Scripts\python.exe scripts/download_datasets.py
.\.venv\Scripts\python.exe scripts/run_dataset_pipeline.py --skip-download --register
```

It reuses verified downloads/splits/models, preserves raw files, explicitly quarantines all conflicting-target vectors in processed copies, trains binary and multiclass RF/XGBoost on matching splits, checks real SHAP values/additivity and registers successful models. Full-file processing is not sampling; metrics describe the retained cleaned cohorts. For a new installation, the expected releases are:

- **CICIDS2017**: [official UNB page](https://www.unb.ca/cic/datasets/ids-2017.html). Extract the labelled **MachineLearningCSV** release into `datasets/raw/CICIDS2017/`. Common filenames include `Monday-WorkingHours.pcap_ISCX.csv` and `Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv`; use the exact extracted filenames. The adapter inspects normalized CSV headers and rejects missing required fields. Different exports may require a documented adapter change.
- **UNSW-NB15**: [official UNSW page](https://research.unsw.edu.au/projects/unsw-nb15-dataset). Place `UNSW_NB15_training-set.csv` and `UNSW_NB15_testing-set.csv` into `datasets/raw/UNSW-NB15/`. Use the labelled feature CSV split, not a headerless raw packet-export CSV. Training and testing separation is preserved.

```powershell
$cicFiles = (Get-ChildItem datasets\raw\CICIDS2017 -Recurse -Filter *.csv).FullName
python -m ml.preprocessing.cicids_preprocessor --input $cicFiles --output datasets/processed/cicids_multiclass --sample 50000
python -m ml.preprocessing.unsw_preprocessor --input datasets/raw/UNSW-NB15/UNSW_NB15_training-set.csv --test-input datasets/raw/UNSW-NB15/UNSW_NB15_testing-set.csv --output datasets/processed/unsw_multiclass --sample 50000
python -m ml.training.train_random_forest --prepared datasets/processed/cicids_multiclass
python -m ml.training.train_xgboost --prepared datasets/processed/cicids_multiclass
python -m ml.training.train_random_forest --prepared datasets/processed/unsw_multiclass
python -m ml.training.train_xgboost --prepared datasets/processed/unsw_multiclass
```

`--sample N` reads the **first N rows per file**, marks the run as development sampling and may omit rare classes. It is not a representative population estimate. For full training omit the flag and budget sufficient RAM; this implementation materializes the selected CSVs in memory. Use separate outputs and `--classification binary` for binary training. Never combine CICIDS2017 and UNSW features.

Training automatically evaluates saved validation/test splits, writes model/preprocessing/encoder bundles, feature schemas, metadata, metrics and confusion matrix images. Both algorithms must use the same prepared directory for a fair comparison. Register trusted artifacts using the CLI and the **actual** generated metadata paths. Do not download arbitrary Joblib files or edit registry checksums to bypass integrity checks.

## 7. Tests and production builds

```powershell
python -m pytest -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

Default Python tests run unit/ML tests and **skip** opt-in database tests. For PostgreSQL integration first migrate the separate database without modifying the main database:

```powershell
$env:DATABASE_NAME = 'ai_shield_fusion_test'
python -m alembic -c backend\alembic.ini upgrade head
Remove-Item Env:DATABASE_NAME
$env:TEST_DATABASE_NAME = 'ai_shield_fusion_test'
$env:RUN_POSTGRES_TESTS = '1'
python -m pytest backend/tests/test_integration.py -v
Remove-Item Env:RUN_POSTGRES_TESTS
```

Tests reject a database name matching the application DB or lacking `_test`. They use a connection transaction/savepoints and roll back their own fixture writes. The complete inference test also requires a locally trained synthetic multiclass Random Forest artifact and sample CSV. Migrations never run automatically on application startup.

Dependency checks:

```powershell
python -m pip check
python -m pip install pip-audit
python -m pip_audit -r backend/requirements.txt
npm.cmd --prefix frontend audit
```

Audit findings change over time; review compatible fixes and rerun tests. See [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md) for performed checks and limitations.

## Troubleshooting

- **Python not found**: install Python 3.12, reopen the terminal, use `py -3.12`; select `.venv` in VS Code. The Store launcher can require permission outside an agent sandbox.
- **PowerShell blocks activation**: use the process-scoped policy command above, or call `.venv\Scripts\python.exe` directly. Use `npm.cmd` if npm's PowerShell shim is blocked.
- **Connection refused**: start PostgreSQL via Windows Services, check `DATABASE_HOST/PORT`, and run `Test-NetConnection localhost -Port 5432`.
- **Password authentication failed**: verify role login privileges and the same password in `.env`; do not paste secrets into logs or screenshots.
- **Relation does not exist**: run Alembic on the correct database; inspect `/health` for the migration version.
- **JWT_SECRET error**: run the environment initialization script once or create a random secret of at least 32 characters. Restart the backend after changes.
- **CSRF or missing session**: use `localhost` on both services, allow cookies and the configured CORS origin, and sign in again. Do not use secure cookies on plain HTTP. Swagger mutations need the `X-CSRF-Token` header; browser frontend handles it automatically.
- **Too many attempts**: wait for the configured login window. Rate limits use persisted failed-login audit records and a PostgreSQL transaction lock across workers.
- **Model unavailable**: check active status, local artifact path and checksum; retrain and register rather than accepting unknown serialized artifacts.
- **Rare class split failure**: include more records or use a documented binary task; never drop test records merely to improve accuracy.
- **Memory pressure**: use development sampling, fewer trees or reduced depth. No model training runs on API requests.
- **Port already in use**: stop the existing process or update server, API and CORS settings together.

## Documentation

[Project overview](docs/PROJECT_OVERVIEW.md) · [Architecture](docs/SYSTEM_ARCHITECTURE.md) · [Database](docs/DATABASE_DESIGN.md) · [ER diagram](docs/ER_DIAGRAM.md) · [Datasets](docs/DATASET_DOCUMENTATION.md) · [Preprocessing](docs/PREPROCESSING.md) · [Training](docs/MODEL_TRAINING.md) · [Evaluation](docs/MODEL_EVALUATION.md) · [API](docs/API_DOCUMENTATION.md) · [Testing](docs/TESTING_REPORT.md) · [Windows setup](docs/WINDOWS_SETUP.md) · [Demonstration](docs/SEMESTER_3_DEMONSTRATION.md) · [Semester IV roadmap](docs/SEMESTER_4_ROADMAP.md).

# Local dependency installation

This workspace uses a Python 3.12 virtual environment and native, project-local PostgreSQL. See the implementation status for installation checks and actual test outcomes. Labelled dataset CSVs were downloaded separately; [download verification](DATASET_DOWNLOADS.md) records counts and CIC mirror provenance. Full-file preparation and eight RF/XGBoost binary/multiclass model runs, held-out evaluation, SHAP/additivity checks and local registration are complete. See [actual results](DATASET_PIPELINE_RESULTS.md). Initial application account setup is complete; signed-in browser acceptance remains.

## PostgreSQL and pgAdmin

The official EDB PostgreSQL 17.12-2 Windows binary archive was downloaded from the [publisher's binary distribution page](https://www.enterprisedb.com/download-postgresql-binaries) and verified against the published SHA-256 checksum:

`520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91`

The archive contains PostgreSQL, command-line tools and pgAdmin 4. Files are extracted into `.runtime/postgresql/pgsql/`, excluded from Git. The redundant downloaded archive was removed after installation; the extracted binaries remain installed. This is a native Windows installation local to this project; it is not registered as a Windows service. The cluster is in `.runtime/postgres-data/` and listens only on 127.0.0.1:5432.

```powershell
.\.venv\Scripts\python.exe scripts\local_postgres.py setup
.\.venv\Scripts\python.exe scripts\local_postgres.py status
.\.venv\Scripts\python.exe scripts\local_postgres.py stop
.\.venv\Scripts\python.exe scripts\local_postgres.py start
```

Setup generates private credentials, creates the restricted `ai_shield_app` role and separate application/test databases, and refuses to replace a populated cluster or take over another service's port. The application password/JWT secret are kept in `.env`; the local PostgreSQL superuser password is in `.runtime/postgres-superuser-password`. These files are ignored by Git. Keep them private and back up the data directory before changing installations.

On later visits, start this cluster before launching the API. If you instead use a PostgreSQL Windows service, stop this project cluster first to free port 5432. Never run both on the same port.

The local environment uses `DATABASE_HOST=127.0.0.1` to match the IPv4-only listener and avoid delays from Windows resolving localhost to IPv6 first. Application database connections have a five-second connection timeout.

To open the included pgAdmin graphical application yourself:

```powershell
& '.\.runtime\postgresql\pgsql\pgAdmin 4\runtime\pgAdmin4.exe'
```

Register a server at host 127.0.0.1, port 5432 and user `ai_shield_app`, using the database password from your private environment file. Its maintenance database is `ai_shield_fusion`. Use the separate PostgreSQL superuser only when administrative tasks require it. pgAdmin startup itself has not been interactively tested.

## Application setup

After dependencies and PostgreSQL are ready:

```powershell
$env:PYTHONPATH = "$PWD;$PWD\backend"
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m app.cli create-admin --username admin --email you@example.com --full-name 'Your Name'
```

The initial application administrator password is chosen interactively and must contain 12-128 characters. Password typing is hidden. If the length is invalid or confirmation differs, setup asks again without printing the entered values. PostgreSQL's superuser credentials are separate from application login credentials. Do not reuse the database password as an application password.

Use the existing backend/frontend PowerShell startup scripts. See the [README](../README.md) for official dataset placement, demonstration training, model registration and tests.

The current installation's transitive Python versions are recorded in [requirements.lock.txt](../backend/requirements.lock.txt); frontend versions are locked in [package-lock.json](../frontend/package-lock.json). The direct requirement pins include security-compatible updates selected after advisory scans.

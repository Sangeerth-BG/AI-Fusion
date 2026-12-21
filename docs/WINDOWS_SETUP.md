# Windows and VS Code setup

Follow the complete numbered [README](../README.md) for prerequisite installers, PowerShell commands, virtual environment, restricted PostgreSQL role/databases, environment initialization, Alembic, initial administrator, dataset preparation, model training, registration, servers and tests.

Quick terminal sequence after prerequisites/database installation:

```powershell
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend install
.\scripts\initialize_env.ps1
code .env
$env:PYTHONPATH = "$PWD;$PWD\backend"
python -m alembic -c backend\alembic.ini upgrade head
python -m app.cli create-admin --username admin --email you@example.com --full-name 'Your Name'
```

Set the real database password before running migrations. Initial admin passwords are interactive and never supplied as command arguments. Use the pgAdmin or psql instructions in the README; SQLite is not supported.

Run `scripts/start_backend.ps1` and `scripts/start_frontend.ps1` in separate terminals, or use the provided VS Code tasks. Visit the frontend at localhost:5173, API at localhost:8000 and Swagger at localhost:8000/docs. Binding stays on loopback. Close the terminal or press Ctrl+C to stop a server.

In VS Code select `.venv/Scripts/python.exe`. If activation is unavailable, call the interpreter directly. If `npm` is blocked by execution policy, use `npm.cmd`. If PostgreSQL is not on PATH, add its actual installed `bin` directory for the current session. For a Windows Store interpreter, an agent sandbox may require approval to run even a repository-local venv.

Native Windows installation is the primary path. The optional Compose definition runs PostgreSQL only. It does not substitute another database or require containerized Python/frontend development. Never publish the development server or include `.env` in Git.

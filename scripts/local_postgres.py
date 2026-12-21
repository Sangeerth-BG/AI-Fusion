"""Manage the project-local, loopback-only PostgreSQL installation on Windows."""
import argparse
import os
from pathlib import Path
import secrets
import socket
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
BIN = RUNTIME / "postgresql" / "pgsql" / "bin"
DATA = RUNTIME / "postgres-data"
PASSWORD_FILE = RUNTIME / "postgres-superuser-password"
LOG = ROOT / "logs" / "postgresql.log"


def run(*args, check=True):
    return subprocess.run([str(a) for a in args], check=check,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)


def configure_env():
    from dotenv import dotenv_values
    target = ROOT / ".env"
    existing = dotenv_values(target) if target.exists() else {}
    for key, expected in [("DATABASE_PORT", "5432"),
                          ("DATABASE_USER", "ai_shield_app"), ("DATABASE_NAME", "ai_shield_fusion")]:
        if existing.get(key) not in (None, "", expected):
            raise RuntimeError(f"Existing {key} targets another configuration; refusing to change it")
    if existing.get("DATABASE_HOST") not in (None, "", "localhost", "127.0.0.1"):
        raise RuntimeError("Existing DATABASE_HOST targets another configuration; refusing to change it")
    text = target.read_text(encoding="utf-8") if target.exists() else (ROOT / ".env.example").read_text(encoding="utf-8")
    values = {"DATABASE_HOST": "127.0.0.1", "JWT_SECRET": existing.get("JWT_SECRET") or secrets.token_urlsafe(48),
              "DATABASE_PASSWORD": existing.get("DATABASE_PASSWORD") or secrets.token_urlsafe(36)}
    lines = text.splitlines()
    for key, value in values.items():
        for index, line in enumerate(lines):
            if line.startswith(key + "="):
                lines[index] = f"{key}={value}"
                break
        else:
            lines.append(f"{key}={value}")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return values


def running():
    if not (DATA / "PG_VERSION").exists():
        return False
    result = subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(DATA), "status"], capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    return result.returncode == 0


def start():
    if running():
        print("Project PostgreSQL is already running on 127.0.0.1:5432")
        return
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 5432)) == 0:
            raise RuntimeError("Port 5432 is already occupied by another service; refusing to take it over")
    LOG.parent.mkdir(exist_ok=True)
    run(BIN / "pg_ctl.exe", "-D", DATA, "-l", LOG, "-o", "-h 127.0.0.1 -p 5432", "-w", "start")


def setup():
    import psycopg
    from psycopg import sql
    if not (BIN / "initdb.exe").is_file():
        raise RuntimeError("Extract the verified official PostgreSQL binaries under .runtime/postgresql first")
    values = configure_env()
    if not (DATA / "PG_VERSION").exists():
        if DATA.exists() and any(DATA.iterdir()):
            raise RuntimeError("PostgreSQL data directory is not empty; refusing to initialize over it")
        PASSWORD_FILE.write_text(secrets.token_urlsafe(48), encoding="utf-8")
        run(BIN / "initdb.exe", "-D", DATA, "--username=postgres", "--encoding=UTF8", "--locale=C",
            "--auth-host=scram-sha-256", "--auth-local=scram-sha-256", f"--pwfile={PASSWORD_FILE}")
    start()
    with psycopg.connect(host="127.0.0.1", port=5432, dbname="postgres", user="postgres",
                         password=PASSWORD_FILE.read_text(encoding="utf-8"), autocommit=True) as connection:
        if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", ("ai_shield_app",)).fetchone():
            connection.execute(sql.SQL("CREATE ROLE ai_shield_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}")
                               .format(sql.Literal(values["DATABASE_PASSWORD"])))
        for name in ["ai_shield_fusion", "ai_shield_fusion_test"]:
            if not connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
                connection.execute(sql.SQL("CREATE DATABASE {} OWNER ai_shield_app").format(sql.Identifier(name)))
            connection.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name)))
            with psycopg.connect(host="127.0.0.1", dbname=name, user="ai_shield_app",
                                 password=values["DATABASE_PASSWORD"]) as app_connection:
                app_connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
                app_connection.execute("GRANT USAGE, CREATE ON SCHEMA public TO ai_shield_app")
    print("Restricted application role and application/test databases are ready.")
    print("Private database password and JWT secret are in .env; no credentials were printed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["setup", "start", "stop", "status"])
    args = parser.parse_args()
    if args.command == "setup":
        setup()
    elif args.command == "start":
        start()
    elif args.command == "stop":
        if running():
            run(BIN / "pg_ctl.exe", "-D", DATA, "-m", "fast", "-w", "stop")
        else:
            print("Project PostgreSQL is stopped")
    else:
        print("Project PostgreSQL is running" if running() else "Project PostgreSQL is stopped")


if __name__ == "__main__":
    main()

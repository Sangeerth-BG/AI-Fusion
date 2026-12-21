"""Opt-in PostgreSQL integration. Refuses the main database and cleans only its own rows."""
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from app.core.config import get_settings
from app.core.security import hash_password
from app.database.connection import get_db
from app.main import app
from app.models import AuditLog, ModelRegistry, NetworkEvent, Prediction, Role, SecurityAlert, User
from app.services.roles import seed_roles

pytestmark = pytest.mark.integration


@pytest.fixture
def integration(monkeypatch):
    if os.getenv("RUN_POSTGRES_TESTS") != "1":
        pytest.skip("Set RUN_POSTGRES_TESTS=1 after migrating a separate PostgreSQL test database")
    settings = get_settings()
    database = settings.test_database_name
    if database == settings.database_name or not database.endswith("_test"):
        pytest.fail("TEST_DATABASE_NAME must end in _test and differ from the application database")
    # Integration credentials may be supplied separately without being printed.
    url = settings.database_url.set(database=database)
    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0002"
        outer = connection.begin_nested()
        session = Session(connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        def override():
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise
        app.dependency_overrides[get_db] = override
        seed_roles(session)
        admin_role = session.scalar(select(Role).where(Role.role_name == "Administrator"))
        viewer_role = session.scalar(select(Role).where(Role.role_name == "Viewer"))
        suffix = uuid4().hex[:10]
        password = "integration-test-passphrase"
        admin = User(username=f"admin-{suffix}", email=f"admin-{suffix}@example.com", full_name="Test Admin",
                     password_hash=hash_password(password), roles=[admin_role])
        viewer = User(username=f"viewer-{suffix}", email=f"viewer-{suffix}@example.com", full_name="Test Viewer",
                      password_hash=hash_password(password), roles=[viewer_role])
        session.add_all([admin, viewer]); session.commit()
        try:
            with TestClient(app, client=("127.0.0.1", 50000)) as client:
                yield client, session, admin, viewer, password
        finally:
            app.dependency_overrides.clear()
            session.close()
            outer.rollback()
    engine.dispose()


def login(client, username, password):
    response = client.post("/api/v1/auth/login", json={"identifier": username, "password": password})
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = client.cookies["fusion_csrf"]


def test_login_rbac_audit_and_revocation(integration):
    client, db, admin, viewer, password = integration
    assert client.post("/api/v1/auth/login", json={"identifier": "missing", "password": "wrong"}).status_code == 401
    login(client, viewer.username, password)
    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.post("/api/v1/network/predict", json={"model_id": str(uuid4()), "dataset_name": "synthetic_demo", "features": {"a": 1}}).status_code == 403
    assert client.get("/api/v1/dashboard/summary").status_code == 200
    saved_cookie = client.cookies["fusion_session"]
    assert client.post("/api/v1/auth/logout").status_code == 200
    client.cookies.set("fusion_session", saved_cookie)
    assert client.get("/api/v1/auth/me").status_code == 401
    assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.user_id == viewer.user_id)) >= 2


def test_complete_prediction_workflow(integration):
    client, db, admin, viewer, password = integration
    metadata_files = sorted(Path("trained_models/synthetic_demo").glob("random_forest_multiclass_*/metadata.json"))
    if not metadata_files:
        pytest.skip("Train a synthetic Random Forest multiclass model before the end-to-end database test")
    metadata = json.loads(metadata_files[-1].read_text())
    from datetime import datetime
    metadata["trained_at"] = datetime.fromisoformat(metadata["trained_at"])
    model = ModelRegistry(**metadata)
    # Avoid registry uniqueness collisions if a demonstration model is already registered in this test DB.
    model.model_version += "-test-" + uuid4().hex[:8]
    db.add(model); db.commit()
    login(client, admin.username, password)
    before = client.get("/api/v1/dashboard/summary").json()
    sample = Path("datasets/samples/synthetic_demo.csv").read_text().splitlines()
    uploaded = (sample[0] + "\n" + sample[2] + "\n").encode()
    response = client.post("/api/v1/network/predict-batch", data={"model_id": str(model.model_id), "dataset_name": "synthetic_demo"}, files={"file": ("sample.csv", uploaded, "text/csv")})
    assert response.status_code == 201, response.text
    result = response.json()["items"][0]
    assert result["is_simulated"] and result["explanation"]["status"] == "available"
    assert result["alert"] and result["event"]["source_ip"] is None
    assert db.get(NetworkEvent, result["network_id"]) is not None
    assert db.get(Prediction, result["prediction_id"]) is not None
    assert db.get(SecurityAlert, result["alert"]["alert_id"]) is not None
    after = client.get("/api/v1/dashboard/summary").json()
    assert after["total_events"] == before["total_events"] + 1
    assert after["active_alerts"] == before["active_alerts"] + 1
    assert client.patch(f"/api/v1/alerts/{result['alert']['alert_id']}/status", json={"status": "Investigating"}).status_code == 200
    assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "network.batch_predicted", AuditLog.user_id == admin.user_id)) >= 1


def test_malformed_csv_does_not_persist(integration):
    client, db, admin, viewer, password = integration
    login(client, admin.username, password)
    before = db.scalar(select(func.count()).select_from(NetworkEvent))
    response = client.post("/api/v1/network/predict-batch", data={"model_id": str(uuid4()), "dataset_name": "synthetic_demo"}, files={"file": ("not-a-csv.txt", b"bad")})
    assert response.status_code == 422
    assert db.scalar(select(func.count()).select_from(NetworkEvent)) == before


def test_initial_admin_cli(integration):
    import secrets
    import subprocess
    import sys
    from sqlalchemy import delete
    from app.core.security import verify_password
    from app.models import UserRole

    client, db, admin, viewer, password = integration
    username = "cli-check-" + uuid4().hex[:12]
    cli_password = secrets.token_urlsafe(24)
    invalid_password = "short-token"
    environment = dict(os.environ, DATABASE_NAME=get_settings().test_database_name,
                       PYTHONPATH=os.pathsep.join([str(Path.cwd()), str(Path.cwd() / "backend")]))
    # Windows getpass reads the console even with redirected stdin. Wrap stdin so its
    # documented non-console fallback can exercise both prompts in an unattended test.
    wrapper = "import io,sys; sys.stdin=io.StringIO(sys.stdin.read()); from app.cli import main; main()"
    result = subprocess.run([sys.executable, "-c", wrapper, "create-admin", "--username", username,
                             "--email", f"{username}@example.com", "--full-name", "CLI verification"],
                            input="\n".join([invalid_password, invalid_password, cli_password, cli_password]) + "\n", text=True,
                            capture_output=True, env=environment, timeout=30)
    assert result.returncode == 0, result.stderr
    assert "Invalid password" in result.stdout
    assert invalid_password not in result.stdout + result.stderr
    assert cli_password not in result.stdout + result.stderr
    created = db.scalar(select(User).where(User.username == username))
    assert created is not None
    try:
        assert verify_password(cli_password, created.password_hash)
        assert any(role.role_name == "Administrator" for role in created.roles)
        assert "Administrator created" in result.stdout
    finally:
        # The CLI owns a separate transaction; remove only its unique test account and audit entry.
        with db.bind.engine.begin() as cleanup_connection:
            cleanup_connection.execute(delete(AuditLog).where(AuditLog.user_id == created.user_id))
            cleanup_connection.execute(delete(UserRole).where(UserRole.user_id == created.user_id))
            cleanup_connection.execute(delete(User).where(User.user_id == created.user_id))

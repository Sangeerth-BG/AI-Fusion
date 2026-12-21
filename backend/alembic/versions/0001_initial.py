"""Frozen PostgreSQL schema for Semester III.

Revision ID: 0001
"""
from pathlib import Path
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
import uuid
import json

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    sql = (Path(__file__).with_name("0001_schema.sql")).read_text(encoding="utf-8")
    for statement in sql.split(";"):
        if statement.strip():
            op.execute(sa.text(statement))
    read = ["dashboard:read", "network:read", "models:read", "alerts:read"]
    analyst = read + ["network:predict", "alerts:update"]
    admin = analyst + ["users:manage", "roles:manage", "models:manage", "audit:read"]
    for name, description, permissions in [
        ("Administrator", "Application administration and security operations", admin),
        ("Security Analyst", "Network detection and alert investigation", analyst),
        ("Viewer", "Read-only security monitoring", read),
    ]:
        # Frozen constants only; literals support both online and offline Alembic execution.
        role_id = uuid.uuid5(uuid.NAMESPACE_URL, f"fusion-role-{name}")
        permission_json = json.dumps(permissions)
        op.execute(f"INSERT INTO roles (role_id, role_name, description, permissions) "
                   f"VALUES ('{role_id}', '{name}', '{description}', '{permission_json}'::jsonb)")


def downgrade():
    for name in ["audit_logs", "security_alerts", "model_predictions", "network_events", "model_registry", "user_roles", "roles", "users"]:
        op.drop_table(name)

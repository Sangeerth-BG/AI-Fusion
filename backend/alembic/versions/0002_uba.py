"""Authentication behaviour evidence and model provenance."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision = "0002"
down_revision = "0001"
branch_labels = depends_on = None


def upgrade():
    op.add_column("model_registry", sa.Column("source_module", sa.String(40), nullable=False, server_default="network"))
    op.create_table("user_behaviour_profiles",
        sa.Column("profile_id", UUID, primary_key=True),
        sa.Column("source", sa.Text, nullable=False), sa.Column("subject", sa.Text, nullable=False),
        sa.Column("user_id", UUID, sa.ForeignKey("users.user_id", ondelete="SET NULL")),
        sa.Column("history", JSONB, nullable=False), sa.Column("event_count", sa.Integer, nullable=False),
        sa.UniqueConstraint("source","subject"))
    op.create_table("authentication_events",
        sa.Column("event_id", UUID, primary_key=True),
        sa.Column("profile_id", UUID, sa.ForeignKey("user_behaviour_profiles.profile_id"), nullable=False),
        sa.Column("source_event_id", UUID), sa.Column("login_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("login_status", sa.String(12), nullable=False), sa.Column("details", JSONB, nullable=False),
        sa.UniqueConstraint("profile_id","source_event_id"))
    op.create_index("ix_authentication_profile_time","authentication_events",["profile_id","login_timestamp"])
    op.create_table("behaviour_predictions",
        sa.Column("prediction_id", UUID, primary_key=True),
        sa.Column("event_id", UUID, sa.ForeignKey("authentication_events.event_id"), nullable=False, unique=True),
        sa.Column("model_id", UUID, sa.ForeignKey("model_registry.model_id"), nullable=False),
        sa.Column("classification",sa.Text, nullable=False), sa.Column("assessment",JSONB,nullable=False))
    op.alter_column("security_alerts","prediction_id",nullable=True)
    op.add_column("security_alerts",sa.Column("behaviour_prediction_id",UUID,sa.ForeignKey("behaviour_predictions.prediction_id"),unique=True))
    op.create_check_constraint("ck_alert_one_prediction","security_alerts","num_nonnulls(prediction_id, behaviour_prediction_id) = 1")


def downgrade():
    raise RuntimeError("UBA data is retained. Restore a verified pre-upgrade backup for rollback.")


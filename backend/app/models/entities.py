import uuid
from datetime import datetime

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, DateTime, Float, ForeignKey,
                        Index, Integer, String, Text, UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def uid():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def timestamp():
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[uuid.UUID] = uid()
    username: Mapped[str] = mapped_column(String(80), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    full_name: Mapped[str] = mapped_column(String(160))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = timestamp()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A version counter revokes old JWTs on logout, password changes and admin updates.
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    roles: Mapped[list["Role"]] = relationship(secondary="user_roles", lazy="selectin")


Index("ix_users_lower_username", func.lower(User.username), unique=True)
Index("ix_users_lower_email", func.lower(User.email), unique=True)


class Role(Base):
    __tablename__ = "roles"
    role_id: Mapped[uuid.UUID] = uid()
    role_name: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str] = mapped_column(Text)
    permissions: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = timestamp()


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id"),)
    id: Mapped[uuid.UUID] = uid()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.role_id", ondelete="CASCADE"), index=True)
    assigned_at: Mapped[datetime] = timestamp()


class NetworkEvent(Base):
    __tablename__ = "network_events"
    __table_args__ = (
        CheckConstraint("source_port IS NULL OR source_port BETWEEN 0 AND 65535"),
        CheckConstraint("destination_port IS NULL OR destination_port BETWEEN 0 AND 65535"),
        CheckConstraint("flow_duration IS NULL OR flow_duration >= 0"),
        CheckConstraint("total_fwd_packets IS NULL OR total_fwd_packets >= 0"),
        CheckConstraint("total_bwd_packets IS NULL OR total_bwd_packets >= 0"),
    )
    network_id: Mapped[uuid.UUID] = uid()
    source_ip: Mapped[str | None] = mapped_column(INET)
    destination_ip: Mapped[str | None] = mapped_column(INET)
    source_port: Mapped[int | None] = mapped_column(Integer)
    destination_port: Mapped[int | None] = mapped_column(Integer)
    protocol: Mapped[str | None] = mapped_column(String(32))
    flow_duration: Mapped[float | None] = mapped_column(Float)
    duration_unit: Mapped[str] = mapped_column(String(32))
    total_fwd_packets: Mapped[int | None] = mapped_column(BigInteger)
    total_bwd_packets: Mapped[int | None] = mapped_column(BigInteger)
    flow_bytes_per_second: Mapped[float | None] = mapped_column(Float)
    flow_packets_per_second: Mapped[float | None] = mapped_column(Float)
    syn_flag_count: Mapped[int | None] = mapped_column(Integer)
    ack_flag_count: Mapped[int | None] = mapped_column(Integer)
    raw_features: Mapped[dict] = mapped_column(JSONB)
    actual_label: Mapped[str | None] = mapped_column(String(100))
    dataset_source: Mapped[str] = mapped_column(String(40), index=True)
    ingestion_source: Mapped[str] = mapped_column(String(40))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    event_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"), index=True)


class ModelRegistry(Base):
    __tablename__ = "model_registry"
    __table_args__ = (UniqueConstraint("dataset_name", "algorithm", "classification_type", "model_version"),)
    model_id: Mapped[uuid.UUID] = uid()
    source_module: Mapped[str] = mapped_column(String(40), server_default="network")
    model_name: Mapped[str] = mapped_column(String(160))
    algorithm: Mapped[str] = mapped_column(String(40))
    dataset_name: Mapped[str] = mapped_column(String(40), index=True)
    model_version: Mapped[str] = mapped_column(String(80))
    classification_type: Mapped[str] = mapped_column(String(20))
    artifact_path: Mapped[str] = mapped_column(Text)
    artifact_checksum: Mapped[str] = mapped_column(String(64))
    feature_schema: Mapped[list] = mapped_column(JSONB)
    class_labels: Mapped[list] = mapped_column(JSONB)
    training_parameters: Mapped[dict] = mapped_column(JSONB)
    evaluation_metrics: Mapped[dict] = mapped_column(JSONB)
    training_records: Mapped[int] = mapped_column(BigInteger)
    testing_records: Mapped[int] = mapped_column(BigInteger)
    training_duration: Mapped[float] = mapped_column(Float)
    trained_at: Mapped[datetime] = timestamp()
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    model_status: Mapped[str] = mapped_column(String(40), default="ready")


class Prediction(Base):
    __tablename__ = "model_predictions"
    __table_args__ = (
        CheckConstraint("confidence_score IS NULL OR confidence_score BETWEEN 0 AND 1"),
        CheckConstraint("risk_score IS NULL OR risk_score BETWEEN 0 AND 100"),
    )
    prediction_id: Mapped[uuid.UUID] = uid()
    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("model_registry.model_id"), index=True)
    network_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("network_events.network_id"), index=True)
    predicted_label: Mapped[str] = mapped_column(String(100), index=True)
    confidence_score: Mapped[float | None] = mapped_column(Float)
    risk_score: Mapped[float | None] = mapped_column(Float)
    score_type: Mapped[str] = mapped_column(String(60))
    class_probabilities: Mapped[dict | None] = mapped_column(JSONB)
    explanation: Mapped[dict | None] = mapped_column(JSONB)
    inference_time_ms: Mapped[float] = mapped_column(Float)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class SecurityAlert(Base):
    __tablename__ = "security_alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('Low','Medium','High','Critical')"),
        CheckConstraint("status IN ('Open','Investigating','Resolved','False Positive')"),
        CheckConstraint("risk_score IS NULL OR risk_score BETWEEN 0 AND 100"),
    )
    alert_id: Mapped[uuid.UUID] = uid()
    prediction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("model_predictions.prediction_id"), unique=True)
    behaviour_prediction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("behaviour_predictions.prediction_id"), unique=True)
    source_module: Mapped[str] = mapped_column(String(40), default="network")
    alert_type: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20), index=True)
    risk_score: Mapped[float | None] = mapped_column(Float)
    evidence: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(30), default="Open", index=True)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    log_id: Mapped[uuid.UUID] = uid()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    resource_type: Mapped[str] = mapped_column(String(80))
    resource_id: Mapped[str | None] = mapped_column(String(100))
    ip_address: Mapped[str | None] = mapped_column(INET)
    status: Mapped[str] = mapped_column(String(30))
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = timestamp()


Index("ix_audit_logs_login_rate", AuditLog.ip_address, AuditLog.created_at,
      postgresql_where=(AuditLog.action == "auth.login") & (AuditLog.status == "failure"))

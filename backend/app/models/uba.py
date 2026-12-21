from datetime import datetime
from uuid import UUID
from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from .entities import Base, uid


class BehaviourProfile(Base):
    __tablename__ = "user_behaviour_profiles"
    __table_args__ = (UniqueConstraint("source", "subject"),)
    profile_id: Mapped[UUID] = uid()
    subject: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    history: Mapped[list] = mapped_column(JSONB)
    event_count: Mapped[int] = mapped_column(Integer)


class AuthenticationEvent(Base):
    __tablename__ = "authentication_events"
    __table_args__ = (UniqueConstraint("profile_id","source_event_id"),
                      Index("ix_authentication_profile_time","profile_id","login_timestamp"))
    event_id: Mapped[UUID] = uid()
    profile_id: Mapped[UUID] = mapped_column(ForeignKey("user_behaviour_profiles.profile_id"))
    source_event_id: Mapped[UUID | None]
    login_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    login_status: Mapped[str] = mapped_column(String(12))
    details: Mapped[dict] = mapped_column(JSONB)


class BehaviourPrediction(Base):
    __tablename__ = "behaviour_predictions"
    prediction_id: Mapped[UUID] = uid()
    event_id: Mapped[UUID] = mapped_column(ForeignKey("authentication_events.event_id"), unique=True)
    model_id: Mapped[UUID] = mapped_column(ForeignKey("model_registry.model_id"))
    classification: Mapped[str] = mapped_column(Text)
    assessment: Mapped[dict] = mapped_column(JSONB)


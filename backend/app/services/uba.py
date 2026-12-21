import hashlib
import hmac
import io
import logging
from datetime import datetime, timezone
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from uuid import UUID
import joblib
from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, IPvAnyAddress
from sqlalchemy import select, text
from app.models import AuthenticationEvent, BehaviourPrediction, BehaviourProfile, ModelRegistry, SecurityAlert
from app.core.config import ROOT, get_settings
from ml.uba.detection import assess, features, observation


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    user_id: str = Field(min_length=1, max_length=100)
    event_id: UUID | None = None
    login_timestamp: AwareDatetime
    login_status: Literal["success","failure"]
    failed_attempts: int = Field(0, ge=0, le=100000)
    ip_address: IPvAnyAddress | None = None
    device_id: str | None = Field(None,max_length=100)
    device_type: str | None = Field(None,max_length=40)
    browser: str | None = Field(None,max_length=40)
    operating_system: str | None = Field(None,max_length=40)
    country: str | None = Field(None,max_length=80)
    city: str | None = Field(None,max_length=80)


@lru_cache(maxsize=2)
def forest(checksum):
    data = (ROOT/"trained_models/user_behaviour/v1/forest.joblib").read_bytes()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("UBA artifact checksum mismatch")
    return joblib.load(io.BytesIO(data))


def active_model(db):
    model = db.scalar(select(ModelRegistry).where(ModelRegistry.source_module=="uba",ModelRegistry.is_active)
                      .order_by(ModelRegistry.trained_at.desc()).limit(1))
    if not model:
        raise HTTPException(503,"No active UBA model is registered")
    return model


def record(db, row, source, model, user_id=None):
    subject = row.user_id
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:subject, 47))"), {"subject":source+"/"+subject})
    profile = db.scalar(select(BehaviourProfile).where(BehaviourProfile.source==source,BehaviourProfile.subject==subject))
    if profile is None:
        profile = BehaviourProfile(source=source,subject=subject,user_id=user_id,history=[],event_count=0)
        db.add(profile)
        db.flush()
    if row.event_id and db.scalar(select(AuthenticationEvent.event_id).where(
            AuthenticationEvent.profile_id==profile.profile_id,AuthenticationEvent.source_event_id==row.event_id)):
        raise ValueError("Duplicate event ID")
    data = row.model_dump(mode="json")
    current = observation(data)
    if profile.history and current["time"] < profile.history[-1]["time"]:
        raise ValueError("Event predates the latest event in this profile")
    params = model.training_parameters
    vector, count = features(current,profile.history,row.failed_attempts,params["policy"])
    score = -forest(model.artifact_checksum).score_samples([vector])[0]
    result = assess(vector,count,score,params["threshold"],params["policy"])
    profile.history = (profile.history+[current])[-64:]
    profile.event_count += 1
    event = AuthenticationEvent(profile_id=profile.profile_id,source_event_id=row.event_id,
                                login_timestamp=row.login_timestamp,login_status=row.login_status,details=data)
    db.add(event)
    db.flush()
    prediction = BehaviourPrediction(event_id=event.event_id,model_id=model.model_id,
                                     classification=result["classification"],assessment=result)
    db.add(prediction)
    db.flush()
    if result["classification"] == "suspicious":
        db.add(SecurityAlert(behaviour_prediction_id=prediction.prediction_id,source_module="uba",
               alert_type="Suspicious authentication",title="Authentication activity requires review",
               description=", ".join(result["reasons"]),severity=result["severity"],risk_score=result["risk_score"],
               evidence=result | {"is_simulated":source!="live","source":source,"event_id":str(event.event_id)}))
    return result | {"event_id":str(event.event_id),"source":source}


def observe_login(db, request, identifier, user, status):
    # Observer failure must not change the login decision or audit transaction.
    try:
        with db.begin_nested():
            secret = get_settings().jwt_secret.get_secret_value().encode()
            subject = str(user.user_id) if user else hmac.new(secret,identifier.encode(),"sha256").hexdigest()
            agent = request.headers.get("user-agent","")[:512].lower()
            browser = next((b for b in ("edg","firefox","chrome","safari") if b in agent),None)
            os = next((v for v in ("android","iphone","windows","macintosh","linux") if v in agent),None)
            address = request.client.host if request.client else None
            try:
                address = str(ip_address(address))
            except ValueError:
                address = None
            row = Input(user_id=subject,login_timestamp=datetime.now(timezone.utc),login_status=status,
                        ip_address=address,browser=browser,operating_system=os,
                        device_id=f"{browser}/{os}" if browser and os else None)
            record(db,row,"live",active_model(db),user.user_id if user else None)
    except Exception as exc:
        logging.getLogger("fusion").warning("UBA observation unavailable (%s)",type(exc).__name__)


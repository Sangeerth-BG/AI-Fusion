from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from app.core.dependencies import require
from app.database.connection import get_db
from app.models import AuthenticationEvent, BehaviourPrediction, BehaviourProfile, ModelRegistry, NetworkEvent, Prediction, SecurityAlert
from app.repositories.common import serialize

router = APIRouter(prefix="/dashboard", tags=["Dashboard"], dependencies=[Depends(require("dashboard:read"))])
NORMAL = ["normal", "benign"]


@router.get("/summary")
def summary(db=Depends(get_db)):
    def count(entity, *conditions):
        return db.scalar(select(func.count()).select_from(entity).where(*conditions))
    normal_ids = select(Prediction.network_id).where(func.lower(Prediction.predicted_label).in_(NORMAL))
    malicious_ids = select(Prediction.network_id).where(~func.lower(Prediction.predicted_label).in_(NORMAL))
    recent = db.execute(select(AuthenticationEvent.login_timestamp, BehaviourProfile.subject, BehaviourProfile.source,
        BehaviourPrediction.assessment).join(BehaviourProfile).join(BehaviourPrediction,
        BehaviourPrediction.event_id == AuthenticationEvent.event_id).where(BehaviourPrediction.classification == "suspicious")
        .order_by(AuthenticationEvent.login_timestamp.desc()).limit(5))
    return {"authentication_events": count(AuthenticationEvent),
            "successful_logins": count(AuthenticationEvent, AuthenticationEvent.login_status=="success"),
            "failed_logins": count(AuthenticationEvent, AuthenticationEvent.login_status=="failure"),
            "normal_behaviour": count(BehaviourPrediction, BehaviourPrediction.classification=="normal"),
            "suspicious_behaviour": count(BehaviourPrediction, BehaviourPrediction.classification=="suspicious"),
            "behaviour_alerts": count(SecurityAlert, SecurityAlert.source_module=="uba"),
            "network_alerts": count(SecurityAlert, SecurityAlert.source_module=="network"),
            "total_alerts": count(SecurityAlert),
            "recent_authentication": [{"timestamp": ts,"subject":subject,"source":src,"severity":assessment["severity"]} for ts,subject,src,assessment in recent],
            "total_events": count(NetworkEvent),
            "normal_events": count(NetworkEvent, NetworkEvent.network_id.in_(normal_ids)),
            "malicious_events": count(NetworkEvent, NetworkEvent.network_id.in_(malicious_ids)),
            "active_alerts": count(SecurityAlert, SecurityAlert.status.in_(["Open", "Investigating"])),
            "critical_alerts": count(SecurityAlert, SecurityAlert.severity == "Critical", SecurityAlert.status.in_(["Open", "Investigating"])),
            "high_alerts": count(SecurityAlert, SecurityAlert.severity == "High", SecurityAlert.status.in_(["Open", "Investigating"])),
            "registered_models": count(ModelRegistry),
            "simulated_events": count(NetworkEvent, NetworkEvent.is_simulated.is_(True)),
            "latest_events": [serialize(e) for e in db.scalars(select(NetworkEvent).order_by(NetworkEvent.created_at.desc()).limit(5))],
            "models": [serialize(m) for m in db.scalars(select(ModelRegistry).where(ModelRegistry.source_module=='network').order_by(ModelRegistry.trained_at.desc()).limit(8))]}


@router.get("/attack-distribution")
def distribution(db=Depends(get_db)):
    return [{"name": label, "value": count} for label, count in db.execute(
        select(Prediction.predicted_label, func.count()).group_by(Prediction.predicted_label))]


@router.get("/network-trends")
def trends(db=Depends(get_db)):
    # Ingestion date is explicit; missing dataset timestamps are never invented.
    return [{"date": str(date), "events": count} for date, count in db.execute(
        select(func.date(NetworkEvent.created_at), func.count()).group_by(func.date(NetworkEvent.created_at))
        .order_by(func.date(NetworkEvent.created_at).desc()).limit(30))][::-1]


@router.get("/recent-alerts")
def recent(db=Depends(get_db)):
    return [serialize(a) for a in db.scalars(select(SecurityAlert).order_by(SecurityAlert.created_at.desc()).limit(5))]

from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, select
from app.core.dependencies import require
from app.database.connection import get_db
from app.models import SecurityAlert, User
from app.repositories.common import find_or_404, page, serialize
from app.schemas.requests import AlertStatus
from app.services.audit import audit

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("")
def alerts(page_number: int = Query(1, alias="page", ge=1), page_size: int = Query(20, ge=1, le=100),
           search: str = Query("", max_length=100), status: str | None = Query(None, max_length=30),
           source_module: str | None = Query(None, pattern="^(network|uba)$"),
           severity: str | None = Query(None, max_length=20), user=Depends(require("alerts:read")), db=Depends(get_db)):
    stmt = select(SecurityAlert).where(or_(SecurityAlert.title.ilike(f"%{search}%"),
                                          SecurityAlert.alert_type.ilike(f"%{search}%")))
    if source_module:
        stmt = stmt.where(SecurityAlert.source_module == source_module)
    if status:
        stmt = stmt.where(SecurityAlert.status == status)
    if severity:
        stmt = stmt.where(SecurityAlert.severity == severity)
    return page(db, stmt.order_by(SecurityAlert.created_at.desc()), page_number, page_size)


@router.get("/{alert_id}")
def alert(alert_id: UUID, user=Depends(require("alerts:read")), db=Depends(get_db)):
    return serialize(find_or_404(db, SecurityAlert, alert_id))


@router.patch("/{alert_id}/status")
def update(alert_id: UUID, body: AlertStatus, request: Request,
           user=Depends(require("alerts:update")), db=Depends(get_db)):
    record = find_or_404(db, SecurityAlert, alert_id)
    if body.assigned_to:
        assignee = find_or_404(db, User, body.assigned_to)
        if not assignee.is_active:
            raise HTTPException(422, "Assignee must be active")
    record.status = body.status
    if "assigned_to" in body.model_fields_set:
        record.assigned_to = body.assigned_to
    elif body.status == "Investigating":
        record.assigned_to = user.user_id
    record.resolved_at = datetime.now(timezone.utc) if body.status in {"Resolved", "False Positive"} else None
    audit(db, "alerts.status_changed", "security_alerts", user, request, alert_id, details={"status": body.status})
    return serialize(record)

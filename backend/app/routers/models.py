from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from app.core.dependencies import require
from app.database.connection import get_db
from app.models import ModelRegistry
from app.repositories.common import find_or_404, serialize
from app.schemas.requests import ModelStatus
from app.services.audit import audit

router = APIRouter(prefix="/models", tags=["Models"])


@router.get("")
def models(source_module: str | None = None, dataset: str | None = Query(None, max_length=40), user=Depends(require("models:read")), db=Depends(get_db)):
    stmt = select(ModelRegistry).order_by(ModelRegistry.trained_at.desc())
    if source_module:
        stmt = stmt.where(ModelRegistry.source_module == source_module)
    if dataset:
        stmt = stmt.where(ModelRegistry.dataset_name == dataset)
    return [serialize(m) for m in db.scalars(stmt)]


@router.get("/{model_id}")
def model(model_id: UUID, user=Depends(require("models:read")), db=Depends(get_db)):
    return serialize(find_or_404(db, ModelRegistry, model_id))


@router.get("/{model_id}/metrics")
def metrics(model_id: UUID, user=Depends(require("models:read")), db=Depends(get_db)):
    return find_or_404(db, ModelRegistry, model_id).evaluation_metrics


@router.get("/{model_id}/features")
def features(model_id: UUID, user=Depends(require("models:read")), db=Depends(get_db)):
    return find_or_404(db, ModelRegistry, model_id).feature_schema


@router.patch("/{model_id}/status")
def update(model_id: UUID, body: ModelStatus, request: Request,
           user=Depends(require("models:manage")), db=Depends(get_db)):
    record = find_or_404(db, ModelRegistry, model_id)
    record.is_active = body.is_active
    audit(db, "models.status_changed", "model_registry", user, request, model_id, details={"is_active": body.is_active})
    return serialize(record)

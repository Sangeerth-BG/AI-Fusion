import csv
import io
import json
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy import or_, select
from app.core.config import get_settings
from app.core.dependencies import require
from app.database.connection import get_db
from app.models import ModelRegistry, NetworkEvent, Prediction, SecurityAlert
from app.repositories.common import find_or_404, page, serialize
from app.schemas.requests import PredictionInput
from app.services.audit import audit
from app.services.detection import persist_prediction, selected_model
from ml.inference.engine import validate_features
from ml.preprocessing.common import DATASETS, METADATA, TARGETS, normalize_column

router = APIRouter(prefix="/network", tags=["Network detection"])


@router.get("/datasets")
def datasets(user=Depends(require("network:read")), db=Depends(get_db)):
    records = list(db.scalars(select(ModelRegistry).where(ModelRegistry.is_active.is_(True))))
    return [{"name": name, "duration_unit": spec["duration_unit"], "is_simulated": name == "synthetic_demo",
             "available_models": sum(m.dataset_name == name for m in records)} for name, spec in DATASETS.items()]


@router.get("/features")
def features(model_id: UUID, user=Depends(require("network:read")), db=Depends(get_db)):
    return find_or_404(db, ModelRegistry, model_id).feature_schema


@router.post("/predict", status_code=201)
def single(body: PredictionInput, request: Request, user=Depends(require("network:predict")), db=Depends(get_db)):
    model, bundle = selected_model(db, body.model_id, body.dataset_name)
    try:
        values = validate_features(body.features, model.feature_schema)
        result = persist_prediction(db, model, bundle, values, values, user, "manual")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    audit(db, "network.predicted", "model_predictions", user, request, result["prediction_id"], details={"rows": 1})
    return result


def parse_csv(data, schema, row_limit, dataset=None):
    try:
        decoded = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("CSV must be UTF-8 encoded") from None
    if "\x00" in decoded:
        raise ValueError("CSV contains binary content")
    reader = csv.reader(io.StringIO(decoded, newline=""), strict=True)
    headers = next(reader, None)
    if not headers or len(headers) > 220:
        raise ValueError("CSV needs a header with at most 220 columns")
    normalized = [normalize_column(c) for c in headers]
    # The verified CIC ML release exports this measurement twice. Match pandas'
    # preparation naming and retain the second value only as raw metadata.
    if dataset == "cicids2017" and normalized.count("fwd_header_length") == 2:
        second = normalized.index("fwd_header_length", normalized.index("fwd_header_length") + 1)
        normalized[second] = "fwd_header_length_1"
    if len(set(normalized)) != len(normalized):
        raise ValueError("CSV has duplicate normalized column names")
    names = {f["name"] for f in schema}
    ignored_exports = {"fwd_header_length_1"} if dataset == "cicids2017" and "fwd_header_length" in names else set()
    extra = set(normalized) - names - TARGETS - METADATA - {"source_port", "sport", "dsport"} - ignored_exports
    if extra or not names <= set(normalized):
        raise ValueError(f"CSV schema mismatch. Missing: {sorted(names - set(normalized))}; unexpected: {sorted(extra)}")
    records = []
    for number, row in enumerate(reader, start=2):
        if not row:
            continue
        if len(records) >= row_limit:
            raise ValueError(f"Batch exceeds the {row_limit} row limit")
        if len(row) != len(normalized):
            raise ValueError(f"Malformed column count at CSV row {number}")
        raw = {name: value.strip() or None for name, value in zip(normalized, row)}
        measurement_values = {name: raw[name] for name in names}
        if dataset == "cicids2017":
            # Same explicit infinity/NaN handling used in the training adapter;
            # original strings stay in raw metadata and targets never enter features.
            measurement_values = {name: None if isinstance(value, str) and value.lower() in
                                  {"nan", "inf", "-inf", "infinity", "-infinity"} else value
                                  for name, value in measurement_values.items()}
        try:
            features = validate_features(measurement_values, schema, allow_missing=True)
        except ValueError as exc:
            raise ValueError(f"CSV row {number}: {exc}") from None
        # Ground truth is retained as event metadata; it is never passed to the model.
        actual_label = raw.get("attack_cat") or raw.get("label")
        records.append((features, raw, actual_label))
    if not records:
        raise ValueError("CSV contains no records")
    return records


@router.post("/predict-batch", status_code=201)
def batch(request: Request, model_id: UUID = Form(...), dataset_name: str = Form(...),
                file: UploadFile = File(...), user=Depends(require("network:predict")), db=Depends(get_db)):
    settings = get_settings()
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(422, "Upload a .csv file")
    data = file.file.read(settings.max_upload_bytes + 1)
    file.file.close()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "CSV exceeds the configured upload size limit")
    model, bundle = selected_model(db, model_id, dataset_name)
    try:
        records = parse_csv(data, model.feature_schema, settings.max_batch_rows, dataset=dataset_name)
        # Every row shares the surrounding transaction: a failed batch persists no partial results.
        results = [persist_prediction(db, model, bundle, features, raw, user, "csv_upload", label)
                   for features, raw, label in records]
    except (ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc)) from None
    audit(db, "network.batch_predicted", "model_predictions", user, request,
          details={"rows": len(results), "model_id": str(model_id)})
    return {"items": results, "total": len(results), "is_simulated": model.dataset_name == "synthetic_demo"}


@router.get("/events")
def events(page_number: int = Query(1, alias="page", ge=1), page_size: int = Query(20, ge=1, le=100),
           search: str = Query("", max_length=100), dataset: str | None = Query(None, max_length=40),
           user=Depends(require("network:read")), db=Depends(get_db)):
    stmt = select(NetworkEvent).where(or_(NetworkEvent.dataset_source.ilike(f"%{search}%"),
                                          NetworkEvent.actual_label.ilike(f"%{search}%")))
    if dataset:
        stmt = stmt.where(NetworkEvent.dataset_source == dataset)
    result = page(db, stmt.order_by(NetworkEvent.created_at.desc()), page_number, page_size)
    ids = [item["network_id"] for item in result["items"]]
    linked = db.execute(select(Prediction, SecurityAlert).outerjoin(SecurityAlert, SecurityAlert.prediction_id == Prediction.prediction_id)
                        .where(Prediction.network_id.in_(ids))).all() if ids else []
    by_event = {}
    for prediction, alert in linked:
        by_event.setdefault(prediction.network_id, []).append({"prediction_id": prediction.prediction_id,
            "predicted_label": prediction.predicted_label, "alert_id": alert.alert_id if alert else None})
    for item in result["items"]:
        item["predictions"] = by_event.get(item["network_id"], [])
    return result


@router.get("/events/{event_id}")
def event(event_id: UUID, user=Depends(require("network:read")), db=Depends(get_db)):
    return serialize(find_or_404(db, NetworkEvent, event_id))


@router.get("/predictions")
def predictions(page_number: int = Query(1, alias="page", ge=1), page_size: int = Query(20, ge=1, le=100),
                search: str = Query("", max_length=100), user=Depends(require("network:read")), db=Depends(get_db)):
    return page(db, select(Prediction).where(Prediction.predicted_label.ilike(f"%{search}%"))
                .order_by(Prediction.predicted_at.desc()), page_number, page_size)


@router.get("/predictions/{prediction_id}")
def prediction(prediction_id: UUID, user=Depends(require("network:read")), db=Depends(get_db)):
    record = find_or_404(db, Prediction, prediction_id)
    return {**serialize(record), "event": serialize(find_or_404(db, NetworkEvent, record.network_id))}

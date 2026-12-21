from datetime import datetime
import ipaddress
import math
import pickle

from fastapi import HTTPException
from app.models import ModelRegistry, NetworkEvent, Prediction, SecurityAlert
from app.repositories.common import find_or_404, serialize
from app.services.risk import assess
from ml.inference.engine import load_bundle, predict, validate_features
from ml.preprocessing.common import DATASETS


def selected_model(db, model_id, dataset):
    model = find_or_404(db, ModelRegistry, model_id)
    if model.dataset_name != dataset:
        raise HTTPException(422, "The selected model is incompatible with this dataset")
    if not model.is_active:
        raise HTTPException(409, "Model is inactive")
    try:
        bundle = load_bundle(model.artifact_path, model.artifact_checksum)
    except (ValueError, OSError, ImportError, EOFError, AttributeError, KeyError, TypeError, pickle.UnpicklingError):
        raise HTTPException(503, "Model unavailable. Verify the locally trained artifact and checksum.") from None
    if bundle["feature_schema"] != model.feature_schema:
        raise HTTPException(503, "Model schema does not match the registry")
    return model, bundle


def optional_number(raw, *names, integer=False):
    value = next((raw[n] for n in names if raw.get(n) is not None), None)
    if value is None:
        return None
    try:
        number = float(value)
        if not math.isfinite(number) or number < 0:
            return None
        if integer and not number.is_integer():
            return None
        return int(number) if integer else number
    except (ValueError, TypeError):
        return None


def optional_ip(raw, *names):
    value = next((raw[n] for n in names if raw.get(n)), None)
    if value is None:
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        raise ValueError("Invalid IP address in CSV metadata") from None


def persist_prediction(db, model, bundle, features, raw, user, ingestion, actual_label=None):
    result = predict(bundle, features)
    risk = assess(result["predicted_label"], result["confidence_score"], features)
    dataset = model.dataset_name
    event = NetworkEvent(
        source_ip=optional_ip(raw, "source_ip", "src_ip", "srcip"),
        destination_ip=optional_ip(raw, "destination_ip", "dst_ip", "dstip"),
        source_port=optional_number(raw, "source_port", "sport", integer=True),
        destination_port=optional_number(raw, "destination_port", "dsport", integer=True),
        protocol=str(raw.get("protocol", raw.get("proto"))) if raw.get("protocol", raw.get("proto")) is not None else None,
        flow_duration=optional_number(raw, "flow_duration", "dur"),
        duration_unit=DATASETS[dataset]["duration_unit"],
        total_fwd_packets=optional_number(raw, "total_fwd_packets", "spkts", integer=True),
        total_bwd_packets=optional_number(raw, "total_backward_packets", "total_bwd_packets", "dpkts", integer=True),
        flow_bytes_per_second=optional_number(raw, "flow_bytes_per_s", "flow_bytes_per_second"),
        flow_packets_per_second=optional_number(raw, "flow_packets_per_s", "flow_packets_per_second", "rate"),
        syn_flag_count=optional_number(raw, "syn_flag_count", integer=True),
        ack_flag_count=optional_number(raw, "ack_flag_count", integer=True),
        raw_features=raw, actual_label=actual_label, dataset_source=dataset, ingestion_source=ingestion,
        is_simulated=dataset == "synthetic_demo", event_timestamp=None, uploaded_by=user.user_id)
    # Only ISO timestamps with an explicit timezone are accepted. No timezone is invented for source data.
    timestamp = raw.get("event_timestamp")
    if timestamp:
        dt = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError("event_timestamp must include a timezone")
        event.event_timestamp = dt
    db.add(event)
    db.flush()
    prediction = Prediction(model_id=model.model_id, network_id=event.network_id,
                            risk_score=risk["risk_score"], **result)
    db.add(prediction)
    db.flush()
    alert = None
    if risk["create_alert"]:
        alert = SecurityAlert(prediction_id=prediction.prediction_id, alert_type=result["predicted_label"],
                              title=f"Potential {result['predicted_label']} network activity",
                              description=risk["reason"], severity=risk["severity"], risk_score=risk["risk_score"],
                              evidence={"risk_policy": risk, "is_simulated": event.is_simulated,
                                        "model_score": result["confidence_score"], "network_id": str(event.network_id),
                                        "dataset_source": dataset, "ingestion_source": ingestion})
        db.add(alert)
        db.flush()
    return {**serialize(prediction), "event": serialize(event), "alert": serialize(alert) if alert else None,
            "risk_assessment": risk, "is_simulated": event.is_simulated}

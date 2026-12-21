from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.core.dependencies import current_user, require
from app.main import app
from app.routers.network import parse_csv
from ml.inference.engine import validate_features

SCHEMA = [{"name": "dur", "type": "number"}, {"name": "proto", "type": "categorical"}]


def test_unauthenticated_routes():
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        for route in ["/api/v1/auth/me", "/api/v1/dashboard/summary", "/api/v1/network/events", "/api/v1/admin/users"]:
            response = client.get(route)
            assert response.status_code == 401
            assert response.json()["error"]["message"]


def test_backend_permission_denied():
    viewer = SimpleNamespace(roles=[SimpleNamespace(permissions=["network:read"])])
    with pytest.raises(HTTPException) as exc:
        require("network:predict")(viewer)
    assert exc.value.status_code == 403


def test_csv_excludes_ground_truth_and_accepts_missing_cells():
    records = parse_csv(b"dur,proto,label,attack_cat\n1,tcp,1,DoS\n,udp,0,Normal\n", SCHEMA, 10)
    assert set(records[0][0]) == {"dur", "proto"}
    assert records[0][2] == "DoS"
    assert records[1][0]["dur"] is None


@pytest.mark.parametrize("data", [b"", b"dur,proto\n", b"dur,dur,proto\n1,2,tcp", b"dur,proto\nfoo,tcp", b"dur,proto\ninf,tcp", b"dur,proto\n1,tcp,extra", b"dur,proto\n1", b"dur,proto,evil\n1,tcp,1", b"dur,proto\n\xff,tcp"])
def test_invalid_csv(data):
    with pytest.raises(ValueError):
        parse_csv(data, SCHEMA, 10)


def test_batch_row_limit():
    with pytest.raises(ValueError, match="row limit"):
        parse_csv(b"dur,proto\n1,tcp\n2,udp", SCHEMA, 1)


def test_feature_schema_rejects_target_and_nonfinite():
    for values in [{"dur": 1, "proto": "tcp", "label": 1}, {"dur": float("nan"), "proto": "tcp"}, {"dur": 1}]:
        with pytest.raises(ValueError):
            validate_features(values, SCHEMA)


def test_cic_known_duplicate_export_and_infinite_measurement_keep_raw_evidence():
    schema = [{"name": "fwd_header_length", "type": "number"}, {"name": "flow_bytes_per_s", "type": "number"}]
    data = b" Fwd Header Length, Fwd Header Length,Flow Bytes/s,Label\n40,41,Infinity,BENIGN\n"
    values, raw, label = parse_csv(data, schema, 10, dataset="cicids2017")[0]
    assert values == {"fwd_header_length": 40.0, "flow_bytes_per_s": None}
    assert raw["fwd_header_length_1"] == "41" and raw["flow_bytes_per_s"] == "Infinity"
    assert label == "BENIGN" and "label" not in values
    with pytest.raises(ValueError, match="duplicate"):
        parse_csv(data, schema, 10)
    with pytest.raises(ValueError, match="duplicate"):
        parse_csv(b"Fwd Header Length,Fwd Header Length,Fwd Header Length,Flow Bytes/s\n1,2,3,4", schema, 10, dataset="cicids2017")

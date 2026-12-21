from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from app.core.config import Settings, get_settings
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.schemas.requests import UserCreate
from app.services.risk import assess


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-" + "x" * 48)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_password_hash_and_invalid_password():
    encoded = hash_password("a long testing passphrase")
    assert encoded != "a long testing passphrase"
    assert verify_password("a long testing passphrase", encoded)
    assert not verify_password("wrong", encoded)
    assert not verify_password("anything", "not-a-hash")


def test_jwt_expiration_and_required_claims():
    user = SimpleNamespace(user_id=uuid4(), token_version=1)
    token, csrf = create_token(user)
    claims = decode_token(token)
    assert claims["csrf"] == csrf and claims["ver"] == 1
    claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=5)
    expired = jwt.encode(claims, get_settings().jwt_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(expired)
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(token + "tampered")


def test_configuration_requires_secrets():
    with pytest.raises(ValueError):
        Settings(_env_file=None, jwt_secret="short", database_password="").validate_secrets()


def test_risk_is_not_confidence_and_has_category_evidence():
    normal = assess("Normal", .999, {})
    assert normal["risk_score"] == 0 and not normal["create_alert"]
    dos = assess("DoS", .8, {})
    scan = assess("Reconnaissance", .8, {})
    assert dos["risk_score"] > scan["risk_score"] and dos["create_alert"]
    evidence = assess("DoS", .8, {"syn_flag_count": 20, "ack_flag_count": 0})
    assert evidence["risk_score"] > dos["risk_score"]


def test_weak_password_rejected():
    with pytest.raises(ValueError):
        UserCreate(username="tester", email="test@example.com", full_name="Tester", password="short", role_ids=[uuid4()])

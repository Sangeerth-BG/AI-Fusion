from datetime import datetime, timedelta, timezone
import secrets

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from app.core.config import get_settings

hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def create_token(user):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    csrf = secrets.token_urlsafe(32)
    payload = {"sub": str(user.user_id), "ver": user.token_version, "iat": now,
               "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
               "jti": secrets.token_urlsafe(24), "csrf": csrf, "iss": "ai-shield-fusion", "aud": "fusion-web"}
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256"), csrf


def decode_token(token: str):
    return jwt.decode(token, get_settings().jwt_secret.get_secret_value(), algorithms=["HS256"],
                      issuer="ai-shield-fusion", audience="fusion-web",
                      options={"require": ["sub", "ver", "iat", "exp", "jti", "csrf"]})


def revoke_sessions(db, user):
    from sqlalchemy import update
    from app.models import User
    # SQL increments are atomic across concurrent logout/password/admin requests.
    db.execute(update(User).where(User.user_id == user.user_id)
               .values(token_version=User.token_version + 1)
               .execution_options(synchronize_session="fetch"))

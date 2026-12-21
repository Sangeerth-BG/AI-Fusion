from uuid import UUID
import secrets

from fastapi import Depends, Header, HTTPException, Request, Security
from fastapi.security import APIKeyCookie
import jwt
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import decode_token
from app.database.connection import get_db
from app.models import User

session_cookie = APIKeyCookie(name="fusion_session", auto_error=False)


def current_user(request: Request, db: Session = Depends(get_db), token: str | None = Security(session_cookie),
                 csrf_token: str | None = Header(default=None, alias="X-CSRF-Token")):
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        claims = decode_token(token)
        user = db.get(User, UUID(claims["sub"]))
        if not user or not user.is_active or user.token_version != claims["ver"]:
            raise ValueError("Revoked session")
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        raise HTTPException(401, "Session expired or invalid") from None
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_origin(request)
        if not secrets.compare_digest(csrf_token or "", claims["csrf"]):
            raise HTTPException(403, "CSRF verification failed")
    return user


def check_origin(request):
    origin = request.headers.get("origin")
    if origin and origin not in get_settings().cors_origins:
        raise HTTPException(403, "Origin is not allowed")


def permissions(user):
    return set(p for role in user.roles for p in role.permissions)


def require(permission):
    def dependency(user=Depends(current_user)):
        if permission not in permissions(user):
            raise HTTPException(403, "You do not have permission for this action")
        return user
    return dependency

from datetime import datetime, timedelta, timezone
from uuid import uuid4
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.dependencies import check_origin, current_user
from app.core.security import create_token, hash_password, revoke_sessions, verify_password
from app.database.connection import get_db
from app.models import AuditLog, User
from app.repositories.common import user_profile
from app.schemas.requests import Login, PasswordChange
from app.services.audit import audit
from app.services.uba import observe_login

router = APIRouter(prefix="/auth", tags=["Authentication"])
# A hash of a random value makes missing-user checks do the same Argon2 work.
DUMMY_HASH = hash_password(str(uuid4()))


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    check_origin(request)
    settings = get_settings()
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.login_window_seconds)
    ip = request.client.host if request.client else None
    # A transaction-scoped lock keeps rate-limit decisions consistent across API workers.
    lock_key = int.from_bytes(hashlib.sha256((ip or "unknown").encode()).digest()[:8], "big", signed=True)
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
    attempts = db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.action == "auth.login", AuditLog.status == "failure",
        AuditLog.ip_address == ip, AuditLog.created_at >= cutoff))
    if attempts >= settings.login_attempts:
        raise HTTPException(429, "Too many login attempts. Try again later.",
                            headers={"Retry-After": str(settings.login_window_seconds)})
    identifier = body.identifier.strip().lower()
    user = db.scalar(select(User).where(or_(func.lower(User.username) == identifier,
                                           func.lower(User.email) == identifier)))
    valid = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid or not user.is_active:
        audit(db, "auth.login", "authentication", request=request, status="failure")
        observe_login(db, request, identifier, user, "failure")
        db.commit()  # Failed logins must persist even though the response is an error.
        raise HTTPException(401, "Invalid credentials or inactive account")
    observe_login(db, request, identifier, user, "success")
    user.last_login = datetime.now(timezone.utc)
    token, csrf = create_token(user)
    options = {"secure": settings.cookie_secure, "samesite": "strict", "path": "/",
               "max_age": settings.access_token_expire_minutes * 60}
    response.set_cookie("fusion_session", token, httponly=True, **options)
    response.set_cookie("fusion_csrf", csrf, httponly=False, **options)
    response.headers["Cache-Control"] = "no-store"
    audit(db, "auth.login", "authentication", user, request)
    return user_profile(user)


@router.get("/me")
def me(user=Depends(current_user)):
    return user_profile(user)


@router.post("/logout")
def logout(request: Request, response: Response, user=Depends(current_user), db=Depends(get_db)):
    revoke_sessions(db, user)
    for name in ["fusion_session", "fusion_csrf"]:
        response.delete_cookie(name, path="/")
    audit(db, "auth.logout", "authentication", user, request)
    return {"message": "All sessions for this account have been signed out"}


@router.post("/change-password")
def change_password(body: PasswordChange, request: Request, response: Response,
                    user=Depends(current_user), db=Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        audit(db, "auth.password_change", "users", user, request, user.user_id, status="failure")
        db.commit()
        raise HTTPException(400, "Current password is incorrect")
    if body.current_password == body.new_password:
        raise HTTPException(400, "Choose a different password")
    user.password_hash = hash_password(body.new_password)
    revoke_sessions(db, user)
    response.delete_cookie("fusion_session", path="/")
    response.delete_cookie("fusion_csrf", path="/")
    audit(db, "auth.password_changed", "users", user, request, user.user_id)
    return {"message": "Password changed. Sign in again."}

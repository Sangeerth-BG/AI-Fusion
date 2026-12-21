from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from app.core.dependencies import require
from app.core.security import hash_password, revoke_sessions
from app.database.connection import get_db
from app.models import AuditLog, Role, User
from app.repositories.common import find_or_404, page, serialize, user_profile
from app.schemas.requests import RoleUpdate, UserCreate, UserUpdate
from app.services.audit import audit
from app.services.roles import ADMIN, DEFAULT_ROLES

router = APIRouter(prefix="/admin", tags=["Administration"])


def resolve_roles(db, ids):
    unique_ids = set(ids)
    roles = list(db.scalars(select(Role).where(Role.role_id.in_(unique_ids))))
    if len(roles) != len(unique_ids):
        raise HTTPException(422, "Unknown role")
    return roles


@router.get("/users")
def users(page_number: int = Query(1, alias="page", ge=1), page_size: int = Query(20, ge=1, le=100),
          search: str = Query("", max_length=100), user=Depends(require("users:manage")), db=Depends(get_db)):
    stmt = select(User).where(User.username.ilike(f"%{search}%")).order_by(User.created_at.desc())
    result = page(db, stmt, page_number, page_size)
    ids = [item["user_id"] for item in result["items"]]
    rows = list(db.scalars(select(User).where(User.user_id.in_(ids))).unique()) if ids else []
    profiles = {u.user_id: user_profile(u) for u in rows}
    result["items"] = [profiles[key] for key in ids]
    return result


@router.post("/users", status_code=201)
def create_user(body: UserCreate, request: Request, user=Depends(require("users:manage")), db=Depends(get_db)):
    record = User(username=body.username.lower(), email=str(body.email).lower(), full_name=body.full_name,
                  password_hash=hash_password(body.password), roles=resolve_roles(db, body.role_ids))
    db.add(record)
    db.flush()
    audit(db, "users.created", "users", user, request, record.user_id)
    return user_profile(record)


@router.patch("/users/{user_id}")
def update_user(user_id: UUID, body: UserUpdate, request: Request,
                user=Depends(require("users:manage")), db=Depends(get_db)):
    record = find_or_404(db, User, user_id)
    if record.user_id == user.user_id and (body.is_active is False or body.role_ids is not None):
        raise HTTPException(400, "Another administrator must change your access")
    if body.full_name is not None:
        record.full_name = body.full_name
    if body.is_active is not None:
        record.is_active = body.is_active
    if body.role_ids is not None:
        record.roles = resolve_roles(db, body.role_ids)
    revoke_sessions(db, record)
    audit(db, "users.updated", "users", user, request, user_id)
    return user_profile(record)


@router.get("/roles")
def roles(user=Depends(require("roles:manage")), db=Depends(get_db)):
    return [serialize(r) for r in db.scalars(select(Role).order_by(Role.role_name))]


@router.patch("/roles/{role_id}")
def update_role(role_id: UUID, body: RoleUpdate, request: Request,
                user=Depends(require("roles:manage")), db=Depends(get_db)):
    role = find_or_404(db, Role, role_id)
    if role.role_name == "Administrator":
        raise HTTPException(400, "Administrator permissions are fixed to preserve recovery access")
    permitted = DEFAULT_ROLES.get(role.role_name, ("", ADMIN))[1]
    if not set(body.permissions) <= set(permitted):
        raise HTTPException(422, "Permissions exceed the allowed scope for this role")
    role.description, role.permissions = body.description, sorted(set(body.permissions))
    audit(db, "roles.updated", "roles", user, request, role_id)
    return serialize(role)


@router.get("/audit-logs")
def logs(page_number: int = Query(1, alias="page", ge=1), page_size: int = Query(20, ge=1, le=100),
         search: str = Query("", max_length=100), user=Depends(require("audit:read")), db=Depends(get_db)):
    return page(db, select(AuditLog).where(AuditLog.action.ilike(f"%{search}%"))
                .order_by(AuditLog.created_at.desc()), page_number, page_size)

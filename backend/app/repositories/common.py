from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import func, select


def find_or_404(db, entity, key: UUID):
    item = db.get(entity, key)
    if item is None:
        raise HTTPException(404, "Record not found")
    return item


def page(db, stmt, page_number, page_size):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    items = db.scalars(stmt.offset((page_number - 1) * page_size).limit(page_size)).all()
    return {"items": [serialize(item) for item in items], "total": total,
            "page": page_number, "page_size": page_size}


def serialize(item):
    data = {column.name: getattr(item, column.name) for column in item.__table__.columns
            if column.name not in {"password_hash", "token_version", "artifact_path"}}
    return data


def user_profile(user):
    result = serialize(user)
    result["roles"] = [{"role_id": r.role_id, "role_name": r.role_name} for r in user.roles]
    result["permissions"] = sorted(set(p for r in user.roles for p in r.permissions))
    return result

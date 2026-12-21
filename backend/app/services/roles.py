from sqlalchemy import select
from app.models import Role

READ = ["dashboard:read", "network:read", "models:read", "alerts:read"]
ANALYST = READ + ["network:predict", "alerts:update"]
ADMIN = ANALYST + ["users:manage", "roles:manage", "models:manage", "audit:read"]
DEFAULT_ROLES = {
    "Administrator": ("Application administration and security operations", ADMIN),
    "Security Analyst": ("Network detection and alert investigation", ANALYST),
    "Viewer": ("Read-only security monitoring", READ),
}


def seed_roles(db):
    for name, (description, permissions) in DEFAULT_ROLES.items():
        if not db.scalar(select(Role).where(Role.role_name == name)):
            db.add(Role(role_name=name, description=description, permissions=permissions))
    db.flush()

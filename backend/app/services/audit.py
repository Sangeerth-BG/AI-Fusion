from app.models import AuditLog


def audit(db, action, resource, user=None, request=None, resource_id=None, status="success", details=None):
    # Callers pass an allowlist of metadata; never request bodies, passwords, tokens or feature dumps.
    db.add(AuditLog(user_id=user.user_id if user else None, action=action, resource_type=resource,
                    resource_id=str(resource_id) if resource_id else None,
                    ip_address=request.client.host if request and request.client else None,
                    status=status, details=details or {}))

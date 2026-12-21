"""Run from the repository root with PYTHONPATH=backend (see Windows setup)."""
import argparse
from datetime import datetime
from getpass import getpass
import json
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import hash_password
from app.database.connection import get_engine
from app.models import ModelRegistry, Role, User
from app.schemas.requests import UserCreate
from app.services.audit import audit
from app.services.roles import seed_roles
from ml.inference.engine import load_bundle, trusted_path


def prompt_admin_details(username, email, full_name, role_id):
    """Retry password errors without exposing submitted values in exceptions."""
    while True:
        password = getpass("Administrator password (12-128 characters): ")
        if password != getpass("Confirm password: "):
            print("Passwords do not match. Please try again.")
            continue
        try:
            return UserCreate(username=username, email=email, full_name=full_name,
                              password=password, role_ids=[role_id])
        except ValidationError as error:
            errors = error.errors(include_input=False, include_context=False, include_url=False)
            if all(item["loc"] == ("password",) for item in errors):
                print("Invalid password: use 12-128 characters. Please try again.")
                continue
            fields = ", ".join(sorted({str(item["loc"][0]) for item in errors}))
            raise SystemExit(f"Invalid administrator details: check {fields}. No account was created.") from None


def main():
    parser = argparse.ArgumentParser(description="Secure local administration; no passwords in command arguments")
    sub = parser.add_subparsers(dest="command", required=True)
    admin = sub.add_parser("create-admin")
    admin.add_argument("--username", required=True)
    admin.add_argument("--email", required=True)
    admin.add_argument("--full-name", required=True)
    register = sub.add_parser("register-model")
    register.add_argument("--metadata", required=True, help="Trusted locally generated metadata.json only")
    args = parser.parse_args()
    get_settings().validate_secrets()
    with Session(get_engine()) as db, db.begin():
        seed_roles(db)
        if args.command == "create-admin":
            role = db.scalar(select(Role).where(Role.role_name == "Administrator"))
            data = prompt_admin_details(args.username, args.email, args.full_name, role.role_id)
            username, email = data.username.lower(), str(data.email).lower()
            if db.scalar(select(User).where(or_(func.lower(User.username) == username, func.lower(User.email) == email))):
                raise SystemExit("Username or email already exists")
            user = User(username=username, email=email, full_name=data.full_name,
                        password_hash=hash_password(data.password), roles=[role])
            db.add(user)
            db.flush()
            audit(db, "users.admin_provisioned", "users", user=user, resource_id=user.user_id)
            print("Administrator created; no credentials were written to logs.")
        else:
            metadata_path = trusted_path(args.metadata)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            artifact_path = trusted_path(metadata["artifact_path"])
            if artifact_path.parent != metadata_path.parent:
                raise SystemExit("Model artifact and metadata must share a trusted directory")
            bundle = load_bundle(artifact_path, metadata["artifact_checksum"])
            if bundle["feature_schema"] != metadata["feature_schema"] or bundle["manifest"]["dataset"] != metadata["dataset_name"]:
                raise SystemExit("Artifact schema or dataset does not match metadata")
            metadata["trained_at"] = datetime.fromisoformat(metadata["trained_at"])
            metadata["artifact_path"] = str(artifact_path)
            model = ModelRegistry(**metadata)
            db.add(model)
            db.flush()
            audit(db, "models.registered_locally", "model_registry", resource_id=model.model_id)
            print(f"Registered {model.model_id}: {model.model_name}")


if __name__ == "__main__":
    main()

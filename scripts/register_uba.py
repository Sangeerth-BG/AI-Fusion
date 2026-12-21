"""Register the verified workspace artifact in the configured database."""
import hashlib
import json
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database.connection import get_engine
from app.models import ModelRegistry
from scripts.train_uba import OUT


def register():
    meta = json.loads((OUT/"metadata.json").read_text())
    digest = hashlib.sha256((OUT/"forest.joblib").read_bytes()).hexdigest()
    if digest != meta["artifact_checksum"]:
        raise ValueError("Artifact checksum mismatch")
    meta["model_version"] = "synthetic-" + digest[:16]
    with Session(get_engine()) as db, db.begin():
        existing = db.scalar(select(ModelRegistry).where(ModelRegistry.source_module=="uba",
                             ModelRegistry.model_version==meta["model_version"]))
        if existing is None:
            db.add(ModelRegistry(**meta, source_module="uba"))
    print("UBA model registered", meta["model_version"])


if __name__ == "__main__":
    register()


from contextlib import asynccontextmanager
import json
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException
from app.core.config import get_settings
from app.database.connection import get_engine

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("fusion")


@asynccontextmanager
async def lifespan(app):
    get_settings().validate_secrets()
    yield
    get_engine().dispose()


app = FastAPI(title="AI-SHIELD Fusion", version="0.1.0", lifespan=lifespan,
              description="Semester III defensive network threat intelligence. Predictions require investigation.")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                   allow_headers=["Content-Type", "X-CSRF-Token"])


@app.middleware("http")
async def request_logging(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    start = time.perf_counter()
    if request.method in {"POST", "PATCH"}:
        maximum = get_settings().max_upload_bytes + 65536 if request.url.path.endswith("predict-batch") else 262144
        content_length = request.headers.get("content-length")
        if content_length and (not content_length.isdigit() or int(content_length) > maximum):
            return error(request, 413, "Request exceeds the configured size limit")
        received = 0
        original_receive = request._receive
        async def limited_receive():
            nonlocal received
            message = await original_receive()
            received += len(message.get("body", b""))
            if received > maximum:
                raise HTTPException(413, "Request exceeds the configured size limit")
            return message
        request._receive = limited_receive
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    logger.info(json.dumps({"request_id": request.state.request_id, "method": request.method,
                            "path": request.url.path, "status": response.status_code,
                            "duration_ms": round((time.perf_counter() - start) * 1000, 2)}))
    return response


def error(request, status, message, details=None, headers=None):
    return JSONResponse(status_code=status, content={"error": {"message": message, "details": details,
                        "request_id": getattr(request.state, "request_id", None)}}, headers=headers)


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error(request, exc.status_code, str(exc.detail), headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Omit rejected input values: login/password fields can contain credentials.
    details = [{"location": list(e["loc"]), "message": e["msg"], "type": e["type"]} for e in exc.errors()]
    return error(request, 422, "Request validation failed", details)


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return error(request, 409, "The operation conflicts with an existing record or database constraint")


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    logger.error(json.dumps({"event": "database_error", "request_id": getattr(request.state, "request_id", None),
                             "type": type(exc).__name__}))
    return error(request, 503, "Database unavailable. Check PostgreSQL and run migrations.")


@app.exception_handler(Exception)
async def internal_error(request, exc):
    logger.error(json.dumps({"event": "internal_error", "type": type(exc).__name__}))
    return error(request, 500, "An unexpected error occurred. Refer to the request ID.")


@app.get("/health", tags=["Health"])
def health():
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
            migration = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        return {"status": "ok", "database": "connected", "migration": migration}
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "degraded", "database": "unavailable or unmigrated"})


from app.routers import admin, alerts, auth, dashboard, models, network, uba
for router in [auth.router, dashboard.router, admin.router, models.router, network.router, alerts.router, uba.router]:
    app.include_router(router, prefix="/api/v1")

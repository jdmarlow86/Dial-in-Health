from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.clinic import router as clinic_router
from app.api.clinic_intake import router as clinic_intake_router
from app.api.documents import router as documents_router
from app.api.identity import router as identity_router
from app.api.patient_intake import router as patient_intake_router
from app.core.config import settings
from app.db.session import engine

app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description="Dial-In Health development API. Synthetic-data intake workflow only; not for real patient information.",
)

# Explicit origin allowlist. Bearer-token requests do not require cookie credentials.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Organization-ID"],
)

app.include_router(identity_router)
app.include_router(clinic_router)
app.include_router(patient_intake_router)
app.include_router(clinic_intake_router)
app.include_router(documents_router)


@app.get("/health/live", tags=["operations"])
def liveness():
    return {"status": "ok"}


@app.get("/health/ready", tags=["operations"])
def readiness():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Service temporarily unavailable")
    return {"status": "ready"}

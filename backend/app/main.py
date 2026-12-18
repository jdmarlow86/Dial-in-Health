from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.clinic import router as clinic_router
from app.api.identity import router as identity_router
from app.core.config import settings
from app.db.session import engine

app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    description="Dial-In Health development API. No patient-data endpoints are enabled.",
)
app.include_router(identity_router)
app.include_router(clinic_router)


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

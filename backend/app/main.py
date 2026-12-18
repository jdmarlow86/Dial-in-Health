from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import engine

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Development foundation for Dial-In Health. No patient-data endpoints are enabled.",
)


@app.get("/health/live", tags=["operations"])
def liveness():
    """Process-level liveness check; does not expose infrastructure details."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["operations"])
def readiness():
    """Readiness check verifies that the configured database can be reached."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Service temporarily unavailable")
    return {"status": "ready"}

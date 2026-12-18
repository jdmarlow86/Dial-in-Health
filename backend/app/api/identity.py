from fastapi import APIRouter, Depends

from app.core.identity import Identity, require_patient_identity, require_workforce_identity

router = APIRouter(prefix="/identity", tags=["identity"])


@router.get("/patient")
def patient_identity(identity: Identity = Depends(require_patient_identity)):
    """Return minimal identity metadata; never exposes patient records."""
    return {"realm": identity.realm, "subject": identity.subject}


@router.get("/workforce")
def workforce_identity(identity: Identity = Depends(require_workforce_identity)):
    """Return minimal workforce identity metadata; no tenant access is implied."""
    return {"realm": identity.realm, "subject": identity.subject}

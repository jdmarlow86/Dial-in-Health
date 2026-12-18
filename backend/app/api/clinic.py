from fastapi import APIRouter, Depends

from app.core.tenant import ClinicContext, get_clinic_context

router = APIRouter(prefix="/clinic", tags=["clinic"])


@router.get("/context")
def clinic_context(context: ClinicContext = Depends(get_clinic_context)):
    """Return the authorized clinic scope without exposing patient information."""
    return {
        "organization_id": str(context.organization_id),
        "role": context.role,
    }

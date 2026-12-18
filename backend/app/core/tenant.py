from dataclasses import dataclass
from typing import Callable
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.identity import Identity, require_patient_identity, require_workforce_identity
from app.db.session import get_db
from app.models.entities import OrganizationMembership, Patient, PatientAccountLink


@dataclass(frozen=True)
class ClinicContext:
    organization_id: UUID
    workforce_subject: str
    role: str


@dataclass(frozen=True)
class PatientContext:
    organization_id: UUID
    patient_id: UUID
    patient_subject: str


def identity_account_key(identity: Identity) -> str:
    """Namespace an OIDC subject by issuer to avoid cross-provider collisions."""
    return f"{len(identity.issuer)}:{identity.issuer}{identity.subject}"


def get_clinic_context(
    organization_id: UUID = Header(alias="X-Organization-ID"),
    identity: Identity = Depends(require_workforce_identity),
    db: Session = Depends(get_db),
) -> ClinicContext:
    """Authorize an active workforce membership and set transaction-local RLS scope."""
    db.execute(
        text("SELECT set_config('app.current_organization_id', :organization_id, true)"),
        {"organization_id": str(organization_id)},
    )
    db.execute(text("SELECT set_config('app.access_mode', 'workforce', true)"))
    membership = (
        db.query(OrganizationMembership)
        .filter(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.account_subject == identity_account_key(identity),
            OrganizationMembership.status == "active",
        )
        .one_or_none()
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active membership for this clinic",
        )
    return ClinicContext(
        organization_id=organization_id,
        workforce_subject=identity.subject,
        role=membership.role,
    )


def get_patient_context(
    organization_id: UUID = Header(alias="X-Organization-ID"),
    identity: Identity = Depends(require_patient_identity),
    db: Session = Depends(get_db),
) -> PatientContext:
    """Resolve a verified patient-account link, then set row-level patient scope."""
    account_key = identity_account_key(identity)
    db.execute(
        text("SELECT set_config('app.current_organization_id', :organization_id, true)"),
        {"organization_id": str(organization_id)},
    )
    db.execute(text("SELECT set_config('app.access_mode', 'patient', true)"))
    db.execute(
        text("SELECT set_config('app.current_account_subject', :subject, true)"),
        {"subject": account_key},
    )
    link = (
        db.query(PatientAccountLink)
        .filter(
            PatientAccountLink.organization_id == organization_id,
            PatientAccountLink.account_subject == account_key,
            PatientAccountLink.verification_status == "verified",
        )
        .one_or_none()
    )
    if link is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No verified patient record is linked to this account for this clinic",
        )
    db.execute(
        text("SELECT set_config('app.current_patient_id', :patient_id, true)"),
        {"patient_id": str(link.patient_id)},
    )
    patient = (
        db.query(Patient)
        .filter(Patient.id == link.patient_id, Patient.organization_id == organization_id)
        .one_or_none()
    )
    if patient is None or patient.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The linked patient record is not active",
        )
    return PatientContext(
        organization_id=organization_id,
        patient_id=patient.id,
        patient_subject=account_key,
    )


def require_clinic_roles(*allowed_roles: str) -> Callable:
    """Require both active clinic membership and one of the specified roles."""
    allowed = frozenset(allowed_roles)

    def dependency(context: ClinicContext = Depends(get_clinic_context)) -> ClinicContext:
        if context.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient clinic permissions",
            )
        return context

    return dependency

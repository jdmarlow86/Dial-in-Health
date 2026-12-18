from dataclasses import dataclass
from typing import Callable
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.identity import Identity, require_workforce_identity
from app.db.session import get_db
from app.models.entities import OrganizationMembership


@dataclass(frozen=True)
class ClinicContext:
    organization_id: UUID
    workforce_subject: str
    role: str


def identity_account_key(identity: Identity) -> str:
    """Namespace an OIDC subject by issuer to avoid cross-provider collisions."""
    return f"{len(identity.issuer)}:{identity.issuer}{identity.subject}"


def get_clinic_context(
    organization_id: UUID = Header(alias="X-Organization-ID"),
    identity: Identity = Depends(require_workforce_identity),
    db: Session = Depends(get_db),
) -> ClinicContext:
    """Authorize an active workforce membership and set transaction-local RLS scope.

    The requested organization ID is untrusted input. It becomes usable only
    after the database confirms an active membership for this verified issuer+sub.
    """
    db.execute(
        text("SELECT set_config('app.current_organization_id', :organization_id, true)"),
        {"organization_id": str(organization_id)},
    )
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

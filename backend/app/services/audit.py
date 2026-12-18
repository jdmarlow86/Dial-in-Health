from uuid import UUID

from sqlalchemy.orm import Session

from app.core.tenant import ClinicContext
from app.models.entities import AuditEvent


def append_audit_event(
    db: Session,
    context: ClinicContext,
    *,
    action: str,
    resource_type: str,
    resource_id: UUID | str,
) -> AuditEvent:
    """Stage a minimal audit event in the caller's transaction.

    Deliberately accepts no arbitrary metadata or clinical content. The caller
    owns transaction commit/rollback; RLS independently checks organization scope.
    """
    if not action or len(action) > 100:
        raise ValueError("action must contain 1 to 100 characters")
    if not resource_type or len(resource_type) > 80:
        raise ValueError("resource_type must contain 1 to 80 characters")

    event = AuditEvent(
        organization_id=context.organization_id,
        actor_subject=context.workforce_subject,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        metadata_json={},
    )
    db.add(event)
    db.flush()
    return event

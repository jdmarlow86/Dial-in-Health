import pytest
from fastapi import HTTPException

from app.core.identity import Identity
from app.core.tenant import identity_account_key, require_clinic_roles, ClinicContext


def test_identity_key_namespaces_subject_by_issuer():
    first = Identity(subject="user-123", issuer="https://staff-a.example", realm="workforce")
    second = Identity(subject="user-123", issuer="https://staff-b.example", realm="workforce")
    assert identity_account_key(first) != identity_account_key(second)


def test_identity_key_is_stable():
    identity = Identity(subject="staff-42", issuer="https://issuer.example", realm="workforce")
    assert identity_account_key(identity) == identity_account_key(identity)


def test_role_dependency_rejects_unlisted_role():
    dependency = require_clinic_roles("clinic_admin", "clinician")
    context = ClinicContext(
        organization_id="00000000-0000-0000-0000-000000000001",
        workforce_subject="staff-42",
        role="front_desk",
    )
    with pytest.raises(HTTPException) as error:
        dependency(context)
    assert error.value.status_code == 403


def test_role_dependency_accepts_allowed_role():
    dependency = require_clinic_roles("clinic_admin", "clinician")
    context = ClinicContext(
        organization_id="00000000-0000-0000-0000-000000000001",
        workforce_subject="staff-42",
        role="clinician",
    )
    assert dependency(context) == context

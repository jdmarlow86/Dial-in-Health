from app.db.session import Base
from app.models import entities  # noqa: F401


def test_core_tables_are_registered():
    expected = {
        "organizations",
        "organization_memberships",
        "patients",
        "patient_account_links",
        "intake_forms",
        "intake_submissions",
        "audit_events",
    }
    assert expected.issubset(set(Base.metadata.tables))


def test_tenant_owned_tables_include_organization_id():
    tenant_tables = {
        "organization_memberships",
        "patients",
        "patient_account_links",
        "intake_forms",
        "intake_submissions",
        "audit_events",
    }
    for table_name in tenant_tables:
        assert "organization_id" in Base.metadata.tables[table_name].columns


def test_patient_identity_link_is_separate_from_staff_membership():
    patient_links = Base.metadata.tables["patient_account_links"]
    staff_memberships = Base.metadata.tables["organization_memberships"]

    assert patient_links is not staff_memberships
    assert "organization_id" in patient_links.columns
    assert "organization_id" in staff_memberships.columns

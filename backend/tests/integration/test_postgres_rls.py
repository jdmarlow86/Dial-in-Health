"""Real PostgreSQL RLS tests using disposable database credentials only."""
import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

MIGRATOR_URL = os.getenv("DIALIN_TEST_MIGRATOR_DATABASE_URL")
APP_URL = os.getenv("DIALIN_TEST_APP_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not MIGRATOR_URL or not APP_URL,
    reason="Set disposable PostgreSQL migrator/app URLs to run RLS integration tests",
)


def _set_scope(conn, organization_id, mode="workforce", patient_id=None, account_subject=None):
    conn.execute(
        text("SELECT set_config('app.current_organization_id', :org, true)"),
        {"org": str(organization_id)},
    )
    conn.execute(
        text("SELECT set_config('app.access_mode', :mode, true)"),
        {"mode": mode},
    )
    conn.execute(
        text("SELECT set_config('app.current_patient_id', :patient, true)"),
        {"patient": str(patient_id) if patient_id else ""},
    )
    conn.execute(
        text("SELECT set_config('app.current_account_subject', :subject, true)"),
        {"subject": account_subject or ""},
    )


def test_app_role_is_non_owner_and_cannot_bypass_rls():
    engine = create_engine(APP_URL)
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT current_user, role.rolsuper, role.rolbypassrls
                    FROM pg_roles AS role WHERE role.rolname = current_user
                    """
                )
            ).one()
            assert row.rolsuper is False
            assert row.rolbypassrls is False
    finally:
        engine.dispose()


def test_two_tenants_are_isolated_and_cross_tenant_fk_is_rejected():
    migrator = create_engine(MIGRATOR_URL)
    app = create_engine(APP_URL)
    org_a, org_b = uuid4(), uuid4()
    patient_a, patient_b = uuid4(), uuid4()
    form_a = uuid4()

    try:
        with migrator.begin() as conn:
            for org_id, slug in ((org_a, f"test-{org_a}"), (org_b, f"test-{org_b}")):
                _set_scope(conn, org_id)
                conn.execute(
                    text(
                        """
                        INSERT INTO organizations
                        (id, name, slug, branding_config, status, created_at)
                        VALUES (:id, :name, :slug, '{}'::jsonb, 'active', CURRENT_TIMESTAMP)
                        """
                    ),
                    {"id": org_id, "name": "Synthetic test clinic", "slug": slug},
                )
                patient_id = patient_a if org_id == org_a else patient_b
                conn.execute(
                    text(
                        """
                        INSERT INTO patients
                        (id, organization_id, medical_record_number, status, created_at)
                        VALUES (:patient, :org, :mrn, 'active', CURRENT_TIMESTAMP)
                        """
                    ),
                    {"patient": patient_id, "org": org_id, "mrn": f"SYN-{str(org_id)[:8]}"},
                )

            _set_scope(conn, org_a)
            conn.execute(
                text(
                    """
                    INSERT INTO intake_forms
                    (id, organization_id, name, version, form_schema, status, created_at)
                    VALUES (:id, :org, 'Synthetic form', 1, '{}'::jsonb, 'active', CURRENT_TIMESTAMP)
                    """
                ),
                {"id": form_a, "org": org_a},
            )

        with app.begin() as conn:
            _set_scope(conn, org_a)
            visible = conn.execute(text("SELECT id FROM patients ORDER BY id")).scalars().all()
            assert visible == [patient_a]
            visible_orgs = conn.execute(text("SELECT id FROM organizations")).scalars().all()
            assert visible_orgs == [org_a]

        # Use a savepoint so the expected FK violation does not poison the outer transaction.
        with migrator.begin() as conn:
            _set_scope(conn, org_a)
            with pytest.raises(DBAPIError):
                with conn.begin_nested():
                    conn.execute(
                        text(
                            """
                            INSERT INTO intake_submissions
                            (id, organization_id, patient_id, form_id, responses, status, submitted_at)
                            VALUES (:id, :org, :other_patient, :form, '{}'::jsonb, 'submitted', CURRENT_TIMESTAMP)
                            """
                        ),
                        {"id": uuid4(), "org": org_a, "other_patient": patient_b, "form": form_a},
                    )

        with app.begin() as conn:
            _set_scope(conn, org_a)
            with pytest.raises(DBAPIError):
                conn.execute(text("DELETE FROM audit_events WHERE false"))

    finally:
        with migrator.begin() as conn:
            _set_scope(conn, org_a)
            conn.execute(text("DELETE FROM intake_forms WHERE id = :id"), {"id": form_a})
            for org_id, patient_id in ((org_a, patient_a), (org_b, patient_b)):
                _set_scope(conn, org_id)
                conn.execute(text("DELETE FROM patients WHERE id = :id"), {"id": patient_id})
                conn.execute(text("DELETE FROM organizations WHERE id = :id"), {"id": org_id})
        migrator.dispose()
        app.dispose()

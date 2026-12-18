"""Real PostgreSQL RLS tests.

Set DIALIN_TEST_MIGRATOR_DATABASE_URL and DIALIN_TEST_APP_DATABASE_URL to
disposable test-database credentials before running this module. These tests
create and remove synthetic fixtures; never point them at production.
"""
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


def test_app_role_is_non_owner_and_cannot_bypass_rls():
    engine = create_engine(APP_URL)
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT current_user, role.rolsuper, role.rolbypassrls
                    FROM pg_roles AS role
                    WHERE role.rolname = current_user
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
    now_sql = "CURRENT_TIMESTAMP"

    try:
        with migrator.begin() as conn:
            conn.execute(
                text(
                    f"""
                    INSERT INTO organizations (id, name, slug, branding_config, status, created_at)
                    VALUES (:id, 'Synthetic A', :slug, '{{}}'::jsonb, 'active', {now_sql}),
                           (:id_b, 'Synthetic B', :slug_b, '{{}}'::jsonb, 'active', {now_sql})
                    """
                ),
                {"id": org_a, "slug": f"test-{org_a}", "id_b": org_b, "slug_b": f"test-{org_b}"},
            )
            conn.execute(
                text(
                    f"""
                    INSERT INTO patients (id, organization_id, medical_record_number, status, created_at)
                    VALUES (:patient_a, :org_a, 'SYN-A', 'active', {now_sql}),
                           (:patient_b, :org_b, 'SYN-B', 'active', {now_sql})
                    """
                ),
                {"patient_a": patient_a, "org_a": org_a, "patient_b": patient_b, "org_b": org_b},
            )

        with app.begin() as conn:
            conn.execute(
                text("SELECT set_config('app.current_organization_id', :org, true)"),
                {"org": str(org_a)},
            )
            visible = conn.execute(text("SELECT id FROM patients")).scalars().all()
            assert visible == [patient_a]

            # Direct attempts to associate tenant A submission with tenant B patient
            # must fail at the composite foreign key even if an identifier is guessed.
            form_id = uuid4()
            conn.execute(
                text(
                    f"""
                    INSERT INTO intake_forms
                    (id, organization_id, name, version, form_schema, status, created_at)
                    VALUES (:form, :org, 'Synthetic form', 1, '{{}}'::jsonb, 'active', {now_sql})
                    """
                ),
                {"form": form_id, "org": org_a},
            )
            with pytest.raises(DBAPIError):
                conn.execute(
                    text(
                        f"""
                        INSERT INTO intake_submissions
                        (id, organization_id, patient_id, form_id, responses, status, submitted_at)
                        VALUES (:submission, :org_a, :patient_b, :form, '{{}}'::jsonb, 'submitted', {now_sql})
                        """
                    ),
                    {"submission": uuid4(), "org_a": org_a, "patient_b": patient_b, "form": form_id},
                )
            conn.rollback()

        # The app role cannot mutate or truncate audit events.
        with app.begin() as conn:
            with pytest.raises(DBAPIError):
                conn.execute(text("DELETE FROM audit_events WHERE false"))
            conn.rollback()
    finally:
        with migrator.begin() as conn:
            conn.execute(text("DELETE FROM patients WHERE id IN (:a, :b)").bindparams(a=patient_a, b=patient_b))
            conn.execute(text("DELETE FROM organizations WHERE id IN (:a, :b)").bindparams(a=org_a, b=org_b))
        migrator.dispose()
        app.dispose()

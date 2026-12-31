"""row-level security and append-only audit

Tenant isolation is enforced by the database: every tenant-owned table only
shows rows whose organisation matches the transaction-local setting
`app.current_org`. FORCE makes the policies apply to the table owner too, so
the application role is bound by them. Superusers still bypass RLS, which is
why the application must never connect as one.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CURRENT_ORG = "nullif(current_setting('app.current_org', true), '')::uuid"

# table -> column holding the organisation id
TENANT_TABLES = {
    "organisations": "id",
    "users": "organisation_id",
    "students": "organisation_id",
    "cases": "organisation_id",
    "documents": "organisation_id",
    "audit_events": "organisation_id",
}


def upgrade() -> None:
    for table, column in TENANT_TABLES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} "
            f"USING ({column} = {CURRENT_ORG}) WITH CHECK ({column} = {CURRENT_ORG})"
        )

    # Sign-in has to find a user by email before the organisation is known.
    # Read-only, and only while the transaction has switched the lookup on.
    op.execute(
        "CREATE POLICY auth_lookup ON users FOR SELECT "
        "USING (current_setting('app.auth_lookup', true) = 'on')"
    )

    op.execute(
        """
        CREATE FUNCTION audit_events_append_only() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER audit_events_no_update_delete "
        "BEFORE UPDATE OR DELETE ON audit_events "
        "FOR EACH ROW EXECUTE FUNCTION audit_events_append_only()"
    )
    op.execute(
        "CREATE TRIGGER audit_events_no_truncate "
        "BEFORE TRUNCATE ON audit_events "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_events_append_only()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_events_no_truncate ON audit_events")
    op.execute("DROP TRIGGER audit_events_no_update_delete ON audit_events")
    op.execute("DROP FUNCTION audit_events_append_only()")
    op.execute("DROP POLICY auth_lookup ON users")
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

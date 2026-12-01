"""The one RLS helper (AD-3). Every table migration calls it.

It enables row level security with no policies. The backend connects as the
table owner, which bypasses RLS; no table uses FORCE. With the Data API off,
this keeps any other role from reading the tables.
"""

from alembic import op


def enable_rls(table_name: str) -> None:
    quoted = op.get_bind().dialect.identifier_preparer.quote(table_name)
    op.execute(f"ALTER TABLE {quoted} ENABLE ROW LEVEL SECURITY")


def disable_rls(table_name: str) -> None:
    quoted = op.get_bind().dialect.identifier_preparer.quote(table_name)
    op.execute(f"ALTER TABLE {quoted} DISABLE ROW LEVEL SECURITY")

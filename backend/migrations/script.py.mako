<%!
def q(value):
    """Python literal with double quotes, as ruff format writes it."""
    if value is None:
        return "None"
    if isinstance(value, (tuple, list)):
        items = ", ".join('"%s"' % v for v in value)
        return "(%s,)" % items if len(value) == 1 else "(%s)" % items
    return '"%s"' % value
%>"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
${imports if imports else ""}
from migrations.rls import enable_rls

revision: str = ${q(up_revision)}
down_revision: str | None = ${q(down_revision)}
branch_labels: str | Sequence[str] | None = ${q(branch_labels)}
depends_on: str | Sequence[str] | None = ${q(depends_on)}


def upgrade() -> None:
    # Every new table: call enable_rls("<table>") right after creating it (AD-3).
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}

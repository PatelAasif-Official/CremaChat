"""
${message}

Revision: ${up_revision}
Before it: ${down_revision | comma,n}
"""

import sqlalchemy as sa
from alembic import op
${imports if imports else ""}
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    """
    Apply this change to the database.

    Returns:
        None
    """
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """
    Undo this change.

    Returns:
        None
    """
    ${downgrades if downgrades else "pass"}

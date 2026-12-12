from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "realign_previews",
        "external_version",
        type_=sa.Integer(),
        existing_type=sa.Text(),
        existing_nullable=True,
        postgresql_using="external_version::integer",
    )


def downgrade() -> None:
    op.alter_column(
        "realign_previews",
        "external_version",
        type_=sa.Text(),
        existing_type=sa.Integer(),
        existing_nullable=True,
        postgresql_using="external_version::text",
    )

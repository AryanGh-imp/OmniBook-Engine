"""Secure UI read access for the administrator-only membership directory."""

from pathlib import Path

from alembic import op
from sqlalchemy import text

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    source = Path(__file__).resolve().parents[1] / "sql/ui_read_access.sql"
    op.execute(text(source.read_text(encoding="utf8")))


def downgrade() -> None:
    raise RuntimeError(
        "UI read access migration requires an explicit forward migration or verified restore"
    )

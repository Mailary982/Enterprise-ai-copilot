"""enable pgvector extension

Revision ID: bf9c348b4019
Revises: e3229cb3b5ec
Create Date: 2026-08-29 11:16:40.888023

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bf9c348b4019'
down_revision: Union[str, Sequence[str], None] = 'e3229cb3b5ec'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE EXTENSION IF NOT EXISTS vector"
    )


def downgrade() -> None:
    op.execute(
        "DROP EXTENSION IF EXISTS vector"
    )
"""add document chunk embeddings

Revision ID: 0ba8be2d75a6
Revises: bf9c348b4019
Create Date: 2026-08-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector


revision: str = "0ba8be2d75a6"
down_revision: Union[str, Sequence[str], None] = (
    "bf9c348b4019"
)

branch_labels = None
depends_on = None


def upgrade() -> None:

    op.alter_column(
        "document_chunks",
        "meta_data",
        new_column_name="metadata",
    )

    op.add_column(
        "document_chunks",
        sa.Column(
            "embedding",
            Vector(768),
            nullable=True,
        ),
    )


def downgrade() -> None:

    op.drop_column(
        "document_chunks",
        "embedding",
    )

    op.alter_column(
        "document_chunks",
        "metadata",
        new_column_name="meta_data",
    )
"""Initial proposals and proposal_dna tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-12
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "proposals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("uploaded_by", sa.String(length=128), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_proposals_tenant_id", "proposals", ["tenant_id"])
    op.create_index("ix_proposals_sha256_hash", "proposals", ["sha256_hash"])
    op.create_index("ix_proposals_status", "proposals", ["status"])
    op.create_index(
        "ix_proposals_tenant_sha256", "proposals", ["tenant_id", "sha256_hash"]
    )
    op.create_index(
        "ix_proposals_tenant_created", "proposals", ["tenant_id", "created_at"]
    )

    op.create_table(
        "proposal_dna",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "proposal_id",
            sa.String(length=36),
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("domain", sa.String(length=128), nullable=False),
        sa.Column(
            "dna_payload",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("extractor_provider", sa.String(length=64), nullable=False),
        sa.Column("extractor_model", sa.String(length=128), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_proposal_dna_proposal_id", "proposal_dna", ["proposal_id"])
    op.create_index("ix_proposal_dna_tenant_id", "proposal_dna", ["tenant_id"])
    op.create_index("ix_proposal_dna_domain", "proposal_dna", ["domain"])
    op.create_index(
        "ix_proposal_dna_tenant_domain", "proposal_dna", ["tenant_id", "domain"]
    )


def downgrade() -> None:
    op.drop_index("ix_proposal_dna_tenant_domain", table_name="proposal_dna")
    op.drop_index("ix_proposal_dna_domain", table_name="proposal_dna")
    op.drop_index("ix_proposal_dna_tenant_id", table_name="proposal_dna")
    op.drop_index("ix_proposal_dna_proposal_id", table_name="proposal_dna")
    op.drop_table("proposal_dna")

    op.drop_index("ix_proposals_tenant_created", table_name="proposals")
    op.drop_index("ix_proposals_tenant_sha256", table_name="proposals")
    op.drop_index("ix_proposals_status", table_name="proposals")
    op.drop_index("ix_proposals_sha256_hash", table_name="proposals")
    op.drop_index("ix_proposals_tenant_id", table_name="proposals")
    op.drop_table("proposals")

"""Add dorm transfer requests and approval records."""

import sqlalchemy as sa
from alembic import op

revision = "ef732bb278d0"
down_revision = "62bf5aa18734"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dorm_transfer",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column(
            "source_stay_id", sa.Uuid(), sa.ForeignKey("dorm_stay.id"), nullable=False
        ),
        sa.Column(
            "target_bed_id", sa.Uuid(), sa.ForeignKey("dorm_bed.id"), nullable=False
        ),
        sa.Column(
            "new_stay_id", sa.Uuid(), sa.ForeignKey("dorm_stay.id"), nullable=True
        ),
        sa.Column("source_location", sa.String(), nullable=False),
        sa.Column("target_location", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), sa.ForeignKey("user.id"), nullable=True),
        sa.Column("note", sa.String(), nullable=True),
    )
    op.create_index("ix_dorm_transfer_student_id", "dorm_transfer", ["student_id"])
    op.create_index(
        "ix_dorm_transfer_source_stay_id", "dorm_transfer", ["source_stay_id"]
    )
    op.create_index(
        "uq_pending_dorm_transfer_student",
        "dorm_transfer",
        ["student_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table("dorm_transfer")

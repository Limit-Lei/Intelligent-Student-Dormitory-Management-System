"""Add repair tickets, history, roles and vector knowledge."""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "48801b18b812"
down_revision = "fe56fa70289e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "user_repair_role",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("role", sa.String(), nullable=False),
    )
    op.create_table(
        "repair_ticket",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("user.id"), nullable=True),
        sa.Column("location", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("discovered_at", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_repair_ticket_student_id", "repair_ticket", ["student_id"])
    op.create_index("ix_repair_ticket_worker_id", "repair_ticket", ["worker_id"])
    op.create_table(
        "repair_event",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "ticket_id", sa.Uuid(), sa.ForeignKey("repair_ticket.id"), nullable=False
        ),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_repair_event_ticket_id", "repair_event", ["ticket_id"])
    op.create_table(
        "repair_knowledge_chunk",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("section", sa.String(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("repair_knowledge_chunk")
    op.drop_table("repair_event")
    op.drop_table("repair_ticket")
    op.drop_table("user_repair_role")

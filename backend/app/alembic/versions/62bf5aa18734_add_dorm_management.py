"""Add dormitory catalog, occupancy history and knowledge topics."""

import sqlalchemy as sa
from alembic import op

revision = "62bf5aa18734"
down_revision = "48801b18b812"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dorm_building",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.UniqueConstraint("name", name="uq_dorm_building_name"),
    )
    op.create_table(
        "dorm_room",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("building_id", sa.Uuid(), sa.ForeignKey("dorm_building.id"), nullable=False),
        sa.Column("number", sa.String(), nullable=False),
        sa.UniqueConstraint("building_id", "number", name="uq_dorm_room_number"),
    )
    op.create_table(
        "dorm_bed",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("room_id", sa.Uuid(), sa.ForeignKey("dorm_room.id"), nullable=False),
        sa.Column("number", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("room_id", "number", name="uq_dorm_bed_number"),
    )
    op.create_table(
        "dorm_stay",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("bed_id", sa.Uuid(), sa.ForeignKey("dorm_bed.id"), nullable=False),
        sa.Column("building_name", sa.String(), nullable=False),
        sa.Column("room_number", sa.String(), nullable=False),
        sa.Column("bed_number", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_by", sa.Uuid(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("ended_by", sa.Uuid(), sa.ForeignKey("user.id"), nullable=True),
    )
    for field in ("student", "bed"):
        op.create_index(
            f"uq_active_dorm_stay_{field}",
            "dorm_stay",
            [f"{field}_id"],
            unique=True,
            postgresql_where=sa.text("ended_at IS NULL"),
        )

    op.add_column(
        "repair_knowledge_chunk",
        sa.Column("topic", sa.String(), server_default="maintenance", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("repair_knowledge_chunk", "topic")
    op.drop_table("dorm_stay")
    op.drop_table("dorm_bed")
    op.drop_table("dorm_room")
    op.drop_table("dorm_building")

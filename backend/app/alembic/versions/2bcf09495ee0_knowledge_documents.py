"""Add managed knowledge documents and import the bundled baseline."""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "2bcf09495ee0"
down_revision = "ef732bb278d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "knowledge_document",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("topic", sa.String(), nullable=False),
        sa.Column("markdown", sa.String(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_title", sa.String()),
        sa.Column("published_topic", sa.String()),
        sa.Column("published_markdown", sa.String()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("job_id", sa.Uuid()),
        sa.Column("error", sa.String()),
    )
    root = Path(__file__).resolve().parents[2] / "knowledge"
    connection = op.get_bind()
    for directory, topic, prefix in (
        (root, "maintenance", ""),
        (root / "policies", "policy", "policy/"),
    ):
        for path in sorted(directory.glob("*.md")):
            heading, _, markdown = (
                path.read_text(encoding="utf-8").strip().partition("\n")
            )
            title = heading.removeprefix("# ").strip()
            connection.execute(
                table.insert().values(
                    id=prefix + path.stem,
                    title=title,
                    topic=topic,
                    markdown=markdown.strip(),
                    revision=1,
                    updated_at=sa.func.now(),
                    published_title=title,
                    published_topic=topic,
                    published_markdown=markdown.strip(),
                    published_at=sa.func.now(),
                    active=True,
                )
            )


def downgrade() -> None:
    op.drop_table("knowledge_document")

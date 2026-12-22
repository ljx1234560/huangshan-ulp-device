"""Add official Fufu generation mode and review metadata.

Revision ID: 20261201_0006
Revises: 20261124_0005
"""

import sqlalchemy as sa
from alembic import op

revision = "20261201_0006"
down_revision = "20261124_0005"
branch_labels = None
depends_on = None


def has_column(table: str, name: str) -> bool:
    return any(column["name"] == name for column in sa.inspect(op.get_bind()).get_columns(table))


def add_column(table: str, column: sa.Column) -> None:
    if not has_column(table, column.name):
        op.add_column(table, column)


def has_index(table: str, name: str) -> bool:
    return any(index["name"] == name for index in sa.inspect(op.get_bind()).get_indexes(table))


def add_index(table: str, name: str, columns: list[str], *, unique: bool = False) -> None:
    if not has_index(table, name):
        op.create_index(name, table, columns, unique=unique)


def upgrade() -> None:
    add_column(
        "pet_generation_jobs",
        sa.Column("generation_mode", sa.String(30), nullable=False, server_default="custom_pet"),
    )
    add_column("pet_generation_jobs", sa.Column("official_theme", sa.String(40), nullable=True))
    add_column(
        "pet_assets",
        sa.Column("generation_mode", sa.String(30), nullable=False, server_default="custom_pet"),
    )
    add_column("pet_assets", sa.Column("official_theme", sa.String(40), nullable=True))
    add_column(
        "pet_assets",
        sa.Column("review_status", sa.String(20), nullable=False, server_default="not_applicable"),
    )
    add_column("pet_assets", sa.Column("reviewed_by", sa.String(36), nullable=True))
    add_column("pet_assets", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    add_column("pet_assets", sa.Column("review_note", sa.Text(), nullable=True))
    add_column("pet_assets", sa.Column("firmware_skin_id", sa.String(40), nullable=True))

    add_index("pet_generation_jobs", "ix_pet_generation_jobs_generation_mode", ["generation_mode"])
    add_index("pet_assets", "ix_pet_assets_generation_mode", ["generation_mode"])
    add_index("pet_assets", "ix_pet_assets_review_status", ["review_status"])
    add_index("pet_assets", "uq_pet_assets_firmware_skin_id", ["firmware_skin_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_pet_assets_firmware_skin_id", table_name="pet_assets")
    op.drop_index("ix_pet_assets_review_status", table_name="pet_assets")
    op.drop_index("ix_pet_assets_generation_mode", table_name="pet_assets")
    op.drop_index("ix_pet_generation_jobs_generation_mode", table_name="pet_generation_jobs")
    for column in (
        "firmware_skin_id", "review_note", "reviewed_at", "reviewed_by", "review_status",
        "official_theme", "generation_mode",
    ):
        op.drop_column("pet_assets", column)
    op.drop_column("pet_generation_jobs", "official_theme")
    op.drop_column("pet_generation_jobs", "generation_mode")

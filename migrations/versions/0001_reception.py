"""Recepcion y escaneo (SPEC-001).

Revision ID: 0001
Revises:
Create Date: 2026-11-01

Implementa `docs/architecture/erd.md`. Los enums son VARCHAR + CHECK para que
la misma migracion funcione en PostgreSQL (staging/produccion) y SQLite
(pruebas locales). Las extensiones e indices propios de PostgreSQL se aplican
solo cuando el dialecto lo permite.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CLIENT_KIND = sa.Enum(
    "regular",
    "external",
    "generic",
    name="client_kind",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
)
RECEPTION_SOURCE = sa.Enum(
    "qr",
    "manual",
    name="reception_source",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
)

NOW = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint("trim(display_name) <> ''", name="chk_users_display_name_not_blank"),
    )

    op.create_table(
        "clients",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("client_kind", CLIENT_KIND, nullable=False, server_default="external"),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.PrimaryKeyConstraint("id", name="pk_clients"),
        sa.CheckConstraint("trim(name) <> ''", name="chk_clients_name_not_blank"),
        sa.CheckConstraint(
            "client_kind <> 'generic' OR external_id IS NULL",
            name="chk_clients_generic_without_external_id",
        ),
        sa.CheckConstraint(
            "external_id IS NULL OR trim(external_id) <> ''",
            name="chk_clients_external_id_not_blank",
        ),
        sa.CheckConstraint(
            "client_kind <> 'external' OR external_id IS NOT NULL",
            name="chk_clients_external_requires_id",
        ),
    )

    op.create_table(
        "packages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tracking_code", sa.String(length=64), nullable=False),
        sa.Column("ml_id", sa.String(length=128), nullable=True),
        sa.Column("client_id", sa.Uuid(), nullable=True),
        sa.Column("recipient_name", sa.String(length=200), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("weight_grams", sa.Integer(), nullable=True),
        sa.Column("length_cm", sa.Numeric(precision=6, scale=1), nullable=True),
        sa.Column("width_cm", sa.Numeric(precision=6, scale=1), nullable=True),
        sa.Column("height_cm", sa.Numeric(precision=6, scale=1), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hash_code", sa.String(length=256), nullable=True),
        sa.Column("security_digit", sa.String(length=16), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="received"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.PrimaryKeyConstraint("id", name="pk_packages"),
        sa.ForeignKeyConstraint(
            ["client_id"],
            ["clients.id"],
            name="fk_packages_client_id_clients",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("tracking_code", name="uq_packages_tracking_code"),
        sa.CheckConstraint("trim(tracking_code) <> ''", name="chk_packages_tracking_code_not_blank"),
        sa.CheckConstraint("status IN ('received')", name="chk_packages_status_supported"),
        sa.CheckConstraint(
            "recipient_name IS NULL OR trim(recipient_name) <> ''",
            name="chk_packages_recipient_name_not_blank",
        ),
        sa.CheckConstraint(
            "address IS NULL OR trim(address) <> ''",
            name="chk_packages_address_not_blank",
        ),
        sa.CheckConstraint(
            "phone IS NULL OR trim(phone) <> ''", name="chk_packages_phone_not_blank"
        ),
        sa.CheckConstraint(
            "weight_grams IS NULL OR weight_grams > 0",
            name="chk_packages_weight_positive",
        ),
        sa.CheckConstraint(
            "length_cm IS NULL OR length_cm > 0", name="chk_packages_length_positive"
        ),
        sa.CheckConstraint(
            "width_cm IS NULL OR width_cm > 0", name="chk_packages_width_positive"
        ),
        sa.CheckConstraint(
            "height_cm IS NULL OR height_cm > 0", name="chk_packages_height_positive"
        ),
    )

    op.create_table(
        "receptions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("source", RECEPTION_SOURCE, nullable=False),
        sa.Column(
            "duplicate_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("previous_reception_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_receptions"),
        sa.ForeignKeyConstraint(
            ["package_id"],
            ["packages.id"],
            name="fk_receptions_package_id_packages",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_receptions_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["previous_reception_id", "package_id"],
            ["receptions.id", "receptions.package_id"],
            name="fk_receptions_previous_reception",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("id", "package_id", name="uq_receptions_id_package"),
        sa.CheckConstraint(
            "(duplicate_confirmed AND previous_reception_id IS NOT NULL) "
            "OR (NOT duplicate_confirmed AND previous_reception_id IS NULL)",
            name="chk_receptions_duplicate_link",
        ),
        sa.CheckConstraint(
            "previous_reception_id IS NULL OR previous_reception_id <> id",
            name="chk_receptions_previous_not_self",
        ),
    )

    op.create_index(
        "uq_clients_external_id",
        "clients",
        ["external_id"],
        unique=True,
        postgresql_where=sa.text("external_id IS NOT NULL"),
        sqlite_where=sa.text("external_id IS NOT NULL"),
    )
    op.create_index(
        "uq_clients_single_generic",
        "clients",
        ["client_kind"],
        unique=True,
        postgresql_where=sa.text("client_kind = 'generic'"),
        sqlite_where=sa.text("client_kind = 'generic'"),
    )
    op.create_index(
        "uq_packages_ml_id",
        "packages",
        ["ml_id"],
        unique=True,
        postgresql_where=sa.text("ml_id IS NOT NULL"),
        sqlite_where=sa.text("ml_id IS NOT NULL"),
    )
    op.create_index("idx_packages_client_id", "packages", ["client_id"])
    op.create_index("idx_packages_created_at", "packages", [sa.text("created_at DESC")])
    op.create_index(
        "uq_receptions_first_per_package",
        "receptions",
        ["package_id"],
        unique=True,
        postgresql_where=sa.text("duplicate_confirmed = false"),
        sqlite_where=sa.text("duplicate_confirmed = false"),
    )
    op.create_index(
        "idx_receptions_package_occurred",
        "receptions",
        ["package_id", sa.text("occurred_at DESC")],
    )
    op.create_index(
        "idx_receptions_user_occurred",
        "receptions",
        ["user_id", sa.text("occurred_at DESC")],
    )
    op.create_index("idx_receptions_occurred_at", "receptions", [sa.text("occurred_at DESC")])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        op.create_index(
            "idx_clients_name_trgm",
            "clients",
            ["name"],
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.drop_index("idx_clients_name_trgm", table_name="clients")

    op.drop_index("idx_receptions_occurred_at", table_name="receptions")
    op.drop_index("idx_receptions_user_occurred", table_name="receptions")
    op.drop_index("idx_receptions_package_occurred", table_name="receptions")
    op.drop_index("uq_receptions_first_per_package", table_name="receptions")
    op.drop_index("idx_packages_created_at", table_name="packages")
    op.drop_index("idx_packages_client_id", table_name="packages")
    op.drop_index("uq_packages_ml_id", table_name="packages")
    op.drop_index("uq_clients_single_generic", table_name="clients")
    op.drop_index("uq_clients_external_id", table_name="clients")

    op.drop_table("receptions")
    op.drop_table("packages")
    op.drop_table("clients")
    op.drop_table("users")

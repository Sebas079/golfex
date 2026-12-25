"""Acceso, roles y sesiones (SPEC-006).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25

Amplia `users` con credenciales/rol/bloqueo y crea `auth_sessions`,
`refresh_tokens` y `security_events` segun `docs/architecture/erd.md`.
La migracion es reversible; en SQLite (pruebas locales) se reconstruye la
tabla `users` porque SQLite no permite agregar columnas generadas STORED ni
eliminar restricciones UNIQUE inline con ALTER TABLE.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("CURRENT_TIMESTAMP")
ROLE_VALUES = "('operador', 'supervisor', 'repartidor', 'admin')"
CHANNEL_VALUES = "('web', 'android')"
ACTION_VALUES = (
    "('login', 'account_lock', 'account_unlock', 'logout', 'session_refresh', "
    "'session_revoke', 'password_change', 'password_reset', 'first_admin_init', "
    "'user_create', 'user_update', 'user_activate', 'user_deactivate', "
    "'permission_denied')"
)


def _upgrade_postgresql() -> None:
    op.drop_constraint("uq_users_username", "users", type_="unique")
    op.add_column(
        "users",
        sa.Column(
            "username_normalized",
            sa.String(length=128),
            sa.Computed("lower(btrim(username))", persisted=True),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "role", sa.String(length=16), nullable=False, server_default="operador"
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "password_hash", sa.Text(), nullable=False, server_default=sa.text("'!'")
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "users",
        sa.Column(
            "failed_attempt_window_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=NOW,
        ),
    )
    op.alter_column("users", "password_hash", server_default=None)
    op.create_unique_constraint(
        "uq_users_username_normalized", "users", ["username_normalized"]
    )
    op.create_check_constraint(
        "chk_users_username_not_blank", "users", "trim(username) <> ''"
    )
    op.create_check_constraint(
        "chk_users_failed_attempts_non_negative", "users", "failed_attempts >= 0"
    )
    op.create_check_constraint("chk_users_user_role", "users", f"role IN {ROLE_VALUES}")


def _upgrade_sqlite() -> None:
    op.create_table(
        "_users_new",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column(
            "username_normalized",
            sa.String(length=128),
            sa.Computed("lower(trim(username))", persisted=True),
            nullable=False,
        ),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column(
            "role", sa.String(length=16), nullable=False, server_default="operador"
        ),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "failed_attempt_window_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("username_normalized", name="uq_users_username_normalized"),
        sa.CheckConstraint("trim(username) <> ''", name="chk_users_username_not_blank"),
        sa.CheckConstraint(
            "trim(display_name) <> ''", name="chk_users_display_name_not_blank"
        ),
        sa.CheckConstraint(
            "failed_attempts >= 0", name="chk_users_failed_attempts_non_negative"
        ),
        sa.CheckConstraint(f"role IN {ROLE_VALUES}", name="chk_users_user_role"),
    )
    op.execute(
        "INSERT INTO _users_new "
        "(id, username, display_name, role, password_hash, must_change_password, "
        " is_active, failed_attempts, created_at, updated_at) "
        "SELECT id, username, display_name, 'operador', '!', 0, "
        " is_active, 0, created_at, created_at FROM users"
    )
    op.drop_table("users")
    op.rename_table("_users_new", "users")


def _create_auth_tables() -> None:
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("csrf_token_hash", sa.LargeBinary(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW
        ),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_auth_sessions"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_auth_sessions_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"channel IN {CHANNEL_VALUES}", name="chk_auth_sessions_auth_channel"
        ),
        sa.CheckConstraint(
            "(channel = 'web' AND csrf_token_hash IS NOT NULL) "
            "OR (channel = 'android' AND csrf_token_hash IS NULL)",
            name="chk_auth_sessions_csrf_channel",
        ),
        sa.CheckConstraint(
            "absolute_expires_at > created_at", name="chk_auth_sessions_absolute_expiry"
        ),
    )
    op.create_index("idx_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index(
        "idx_auth_sessions_absolute_expires_at",
        "auth_sessions",
        ["absolute_expires_at"],
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column(
            "issued_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_tokens"),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["auth_sessions.id"],
            name="fk_refresh_tokens_session_id_auth_sessions",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["replaced_by_id"],
            ["refresh_tokens.id"],
            name="fk_refresh_tokens_replaced_by_id_refresh_tokens",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        sa.CheckConstraint("expires_at > issued_at", name="chk_refresh_tokens_expiry"),
        sa.CheckConstraint(
            "replaced_by_id IS NULL OR replaced_by_id <> id",
            name="chk_refresh_tokens_replaced_not_self",
        ),
    )
    op.create_index(
        "uq_refresh_tokens_current_per_session",
        "refresh_tokens",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text("used_at IS NULL AND revoked_at IS NULL"),
        sqlite_where=sa.text("used_at IS NULL AND revoked_at IS NULL"),
    )
    op.create_index("idx_refresh_tokens_session_id", "refresh_tokens", ["session_id"])

    op.create_table(
        "security_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=NOW,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("result", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_security_events"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_security_events_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"action IN {ACTION_VALUES}", name="chk_security_events_action"
        ),
        sa.CheckConstraint(
            "result IN ('success', 'failure', 'rejected')",
            name="chk_security_events_result",
        ),
    )
    op.create_index(
        "idx_security_events_occurred_at",
        "security_events",
        [sa.text("occurred_at DESC")],
    )
    op.create_index(
        "idx_security_events_user_occurred",
        "security_events",
        ["user_id", sa.text("occurred_at DESC")],
    )

    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute(
            "CREATE OR REPLACE FUNCTION security_events_append_only() "
            "RETURNS trigger AS $$ BEGIN "
            "RAISE EXCEPTION 'security_events is append-only'; "
            "END; $$ LANGUAGE plpgsql"
        )
        op.execute(
            "CREATE TRIGGER trg_security_events_append_only "
            "BEFORE UPDATE OR DELETE ON security_events "
            "FOR EACH ROW EXECUTE FUNCTION security_events_append_only()"
        )
    elif dialect == "sqlite":
        op.execute(
            "CREATE TRIGGER trg_security_events_no_update "
            "BEFORE UPDATE ON security_events BEGIN "
            "SELECT RAISE(ABORT, 'security_events is append-only'); END"
        )
        op.execute(
            "CREATE TRIGGER trg_security_events_no_delete "
            "BEFORE DELETE ON security_events BEGIN "
            "SELECT RAISE(ABORT, 'security_events is append-only'); END"
        )


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        _upgrade_sqlite()
    else:
        _upgrade_postgresql()
    _create_auth_tables()


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_security_events_append_only ON security_events"
        )
        op.execute("DROP FUNCTION IF EXISTS security_events_append_only()")

    op.drop_index("idx_security_events_user_occurred", table_name="security_events")
    op.drop_index("idx_security_events_occurred_at", table_name="security_events")
    op.drop_table("security_events")
    op.drop_index("idx_refresh_tokens_session_id", table_name="refresh_tokens")
    op.drop_index("uq_refresh_tokens_current_per_session", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_index("idx_auth_sessions_absolute_expires_at", table_name="auth_sessions")
    op.drop_index("idx_auth_sessions_user_id", table_name="auth_sessions")
    op.drop_table("auth_sessions")

    if dialect == "sqlite":
        op.create_table(
            "_users_old",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("username", sa.String(length=128), nullable=False),
            sa.Column("display_name", sa.String(length=200), nullable=False),
            sa.Column(
                "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=NOW,
            ),
            sa.PrimaryKeyConstraint("id", name="pk_users"),
            sa.UniqueConstraint("username", name="uq_users_username"),
            sa.CheckConstraint(
                "trim(display_name) <> ''", name="chk_users_display_name_not_blank"
            ),
        )
        op.execute(
            "INSERT INTO _users_old (id, username, display_name, is_active, created_at) "
            "SELECT id, username, display_name, is_active, created_at FROM users"
        )
        op.drop_table("users")
        op.rename_table("_users_old", "users")
        return

    op.drop_constraint("chk_users_user_role", "users", type_="check")
    op.drop_constraint("chk_users_failed_attempts_non_negative", "users", type_="check")
    op.drop_constraint("chk_users_username_not_blank", "users", type_="check")
    op.drop_constraint("uq_users_username_normalized", "users", type_="unique")
    op.drop_column("users", "updated_at")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_attempt_window_started_at")
    op.drop_column("users", "failed_attempts")
    op.drop_column("users", "must_change_password")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "role")
    op.drop_column("users", "username_normalized")
    op.create_unique_constraint("uq_users_username", "users", ["username"])

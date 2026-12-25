"""Modelo de datos de SPEC-001 y SPEC-006, derivado de `docs/architecture/erd.md`.

Sin relaciones ORM: los servicios consultan cada agregado de forma explicita,
lo que evita cargas N+1 accidentales y mantiene el SQL visible y testeable.

Los enums se implementan como VARCHAR + CHECK (`native_enum=False`) para que el
mismo modelo corra en SQLite (tests locales) y PostgreSQL (CI/produccion).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


CLIENT_KIND = Enum(
    "regular",
    "external",
    "generic",
    name="client_kind",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
)

RECEPTION_SOURCE = Enum(
    "qr",
    "manual",
    name="reception_source",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
)

USER_ROLE = Enum(
    "operador",
    "supervisor",
    "repartidor",
    "admin",
    name="user_role",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
)

AUTH_CHANNEL = Enum(
    "web",
    "android",
    name="auth_channel",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
)

SECURITY_EVENT_ACTIONS = (
    "login",
    "account_lock",
    "account_unlock",
    "logout",
    "session_refresh",
    "session_revoke",
    "password_change",
    "password_reset",
    "first_admin_init",
    "user_create",
    "user_update",
    "user_activate",
    "user_deactivate",
    "permission_denied",
)
SECURITY_EVENT_RESULTS = ("success", "failure", "rejected")


class User(Base):
    """Usuario definitivo de SPEC-006 (RF-002..RF-007, RF-029, RF-066)."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    username_normalized: Mapped[str] = mapped_column(
        String(128),
        Computed("lower(trim(username))", persisted=True),
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(
        USER_ROLE, nullable=False, default="operador", server_default="operador"
    )
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    failed_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    failed_attempt_window_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint("username_normalized", name="uq_users_username_normalized"),
        CheckConstraint("trim(username) <> ''", name="username_not_blank"),
        CheckConstraint("trim(display_name) <> ''", name="display_name_not_blank"),
        CheckConstraint("failed_attempts >= 0", name="failed_attempts_non_negative"),
    )


class Client(Base):
    """Cubre RF-003, RF-004, RF-009 y RF-011."""

    __tablename__ = "clients"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_kind: Mapped[str] = mapped_column(
        CLIENT_KIND, nullable=False, default="external", server_default="external"
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint("trim(name) <> ''", name="name_not_blank"),
        CheckConstraint(
            "client_kind <> 'generic' OR external_id IS NULL",
            name="generic_without_external_id",
        ),
        CheckConstraint(
            "external_id IS NULL OR trim(external_id) <> ''",
            name="external_id_not_blank",
        ),
        CheckConstraint(
            "client_kind <> 'external' OR external_id IS NOT NULL",
            name="external_requires_id",
        ),
        Index(
            "uq_clients_external_id",
            "external_id",
            unique=True,
            sqlite_where=text("external_id IS NOT NULL"),
            postgresql_where=text("external_id IS NOT NULL"),
        ),
        Index(
            "uq_clients_single_generic",
            "client_kind",
            unique=True,
            sqlite_where=text("client_kind = 'generic'"),
            postgresql_where=text("client_kind = 'generic'"),
        ),
    )


class Package(Base):
    """Paquete ingresado. Cubre RF-001, RF-002, RF-004, RF-010, RF-011, RF-015."""

    __tablename__ = "packages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tracking_code: Mapped[str] = mapped_column(String(64), nullable=False)
    ml_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("clients.id", ondelete="RESTRICT"), nullable=True
    )
    recipient_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    weight_grams: Mapped[int | None] = mapped_column(Integer, nullable=True)
    length_cm: Mapped[Decimal | None] = mapped_column(Numeric(6, 1), nullable=True)
    width_cm: Mapped[Decimal | None] = mapped_column(Numeric(6, 1), nullable=True)
    height_cm: Mapped[Decimal | None] = mapped_column(Numeric(6, 1), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    hash_code: Mapped[str | None] = mapped_column(String(256), nullable=True)
    security_digit: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="received", server_default="received"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint("tracking_code", name="uq_packages_tracking_code"),
        CheckConstraint("trim(tracking_code) <> ''", name="tracking_code_not_blank"),
        CheckConstraint("status IN ('received')", name="status_supported"),
        CheckConstraint(
            "recipient_name IS NULL OR trim(recipient_name) <> ''",
            name="recipient_name_not_blank",
        ),
        CheckConstraint(
            "address IS NULL OR trim(address) <> ''", name="address_not_blank"
        ),
        CheckConstraint("phone IS NULL OR trim(phone) <> ''", name="phone_not_blank"),
        CheckConstraint(
            "weight_grams IS NULL OR weight_grams > 0", name="weight_positive"
        ),
        CheckConstraint("length_cm IS NULL OR length_cm > 0", name="length_positive"),
        CheckConstraint("width_cm IS NULL OR width_cm > 0", name="width_positive"),
        CheckConstraint("height_cm IS NULL OR height_cm > 0", name="height_positive"),
        Index(
            "uq_packages_ml_id",
            "ml_id",
            unique=True,
            sqlite_where=text("ml_id IS NOT NULL"),
            postgresql_where=text("ml_id IS NOT NULL"),
        ),
        Index("idx_packages_client_id", "client_id"),
        Index("idx_packages_created_at", text("created_at DESC")),
    )


class Reception(Base):
    """Historial append-only de ingresos (RF-005, RF-006, RF-007, RF-013)."""

    __tablename__ = "receptions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    package_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("packages.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    source: Mapped[str] = mapped_column(RECEPTION_SOURCE, nullable=False)
    duplicate_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    previous_reception_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    __table_args__ = (
        UniqueConstraint("id", "package_id", name="uq_receptions_id_package"),
        ForeignKeyConstraint(
            ["previous_reception_id", "package_id"],
            ["receptions.id", "receptions.package_id"],
            name="fk_receptions_previous_reception",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(duplicate_confirmed AND previous_reception_id IS NOT NULL) "
            "OR (NOT duplicate_confirmed AND previous_reception_id IS NULL)",
            name="duplicate_link",
        ),
        CheckConstraint(
            "previous_reception_id IS NULL OR previous_reception_id <> id",
            name="previous_not_self",
        ),
        Index(
            "uq_receptions_first_per_package",
            "package_id",
            unique=True,
            sqlite_where=text("duplicate_confirmed = false"),
            postgresql_where=text("duplicate_confirmed = false"),
        ),
        Index(
            "idx_receptions_package_occurred", "package_id", text("occurred_at DESC")
        ),
        Index("idx_receptions_user_occurred", "user_id", text("occurred_at DESC")),
        Index("idx_receptions_occurred_at", text("occurred_at DESC")),
    )


class AuthSession(Base):
    """Sesion emitida por login web o Android (SPEC-006 §6.1)."""

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    channel: Mapped[str] = mapped_column(AUTH_CHANNEL, nullable=False)
    csrf_token_hash: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    absolute_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "(channel = 'web' AND csrf_token_hash IS NOT NULL) "
            "OR (channel = 'android' AND csrf_token_hash IS NULL)",
            name="csrf_channel",
        ),
        CheckConstraint("absolute_expires_at > created_at", name="absolute_expiry"),
        Index("idx_auth_sessions_user_id", "user_id"),
        Index("idx_auth_sessions_absolute_expires_at", "absolute_expires_at"),
    )


class RefreshToken(Base):
    """Refresh token de un solo uso almacenado solo como hash (RF-003, RF-010..012)."""

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("auth_sessions.id", ondelete="RESTRICT"), nullable=False
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("refresh_tokens.id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        CheckConstraint("expires_at > issued_at", name="expiry"),
        CheckConstraint(
            "replaced_by_id IS NULL OR replaced_by_id <> id",
            name="replaced_not_self",
        ),
        Index(
            "uq_refresh_tokens_current_per_session",
            "session_id",
            unique=True,
            sqlite_where=text("used_at IS NULL AND revoked_at IS NULL"),
            postgresql_where=text("used_at IS NULL AND revoked_at IS NULL"),
        ),
        Index("idx_refresh_tokens_session_id", "session_id"),
    )


class SecurityEvent(Base):
    """Evento de seguridad append-only sin PII ni secretos (RF-066..RF-068)."""

    __tablename__ = "security_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    action: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[str] = mapped_column(Text, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "action IN (" + ", ".join(f"'{a}'" for a in SECURITY_EVENT_ACTIONS) + ")",
            name="action",
        ),
        CheckConstraint(
            "result IN (" + ", ".join(f"'{r}'" for r in SECURITY_EVENT_RESULTS) + ")",
            name="result",
        ),
        Index("idx_security_events_occurred_at", text("occurred_at DESC")),
        Index("idx_security_events_user_occurred", "user_id", text("occurred_at DESC")),
    )

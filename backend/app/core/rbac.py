"""RBAC de SPEC-006 (RF-029..RF-034): cuatro roles y denegacion por defecto."""

from __future__ import annotations

from enum import StrEnum

ROLES = frozenset({"operador", "supervisor", "repartidor", "admin"})


class Capability(StrEnum):
    AUTH_SESSION = "auth.manage_own_session"
    AUTH_PASSWORD = "auth.change_own_password"
    RECEPTION_REGISTER = "reception.register"
    RECEPTION_CONFIRM_DUPLICATE = "reception.confirm_duplicate"
    PACKAGES_READ = "packages.read"
    PACKAGES_ASSOCIATE_CLIENT = "packages.associate_client"
    CLIENTS_SEARCH = "clients.search"
    DEPOSIT_INCIDENTS = "deposit.incidents"
    RECEPTION_HISTORY_READ = "reception.history.read"
    CLASSIFICATION_MANAGE = "classification.manage"
    CLASSIFICATION_READ = "classification.read"
    CATALOG_MANAGE = "catalog.manage"
    MOBILE_FIELD_OPERATE = "mobile.field.operate"
    USERS_MANAGE = "users.manage"
    USERS_RESET_PASSWORD = "users.reset_password"
    PLATFORM_CONFIG = "platform.config"
    # Capacidad reservada para probar denegacion por defecto: no asignada.
    FUTURE_UNASSIGNED = "future.unassigned"


_ALL_ROLES = frozenset({Capability.AUTH_SESSION, Capability.AUTH_PASSWORD})
_DEPOSIT_ROLES = frozenset(
    {
        Capability.RECEPTION_REGISTER,
        Capability.RECEPTION_CONFIRM_DUPLICATE,
        Capability.PACKAGES_READ,
        Capability.PACKAGES_ASSOCIATE_CLIENT,
        Capability.CLIENTS_SEARCH,
        Capability.CLASSIFICATION_MANAGE,
        Capability.CLASSIFICATION_READ,
    }
)
_SUPERVISOR_EXTRA = frozenset(
    {
        Capability.DEPOSIT_INCIDENTS,
        Capability.RECEPTION_HISTORY_READ,
        Capability.CATALOG_MANAGE,
    }
)
_ADMIN_ROLES = frozenset(
    {
        Capability.USERS_MANAGE,
        Capability.USERS_RESET_PASSWORD,
        Capability.PLATFORM_CONFIG,
    }
)

ROLE_CAPABILITIES: dict[str, frozenset[Capability]] = {
    "operador": _ALL_ROLES | _DEPOSIT_ROLES,
    "supervisor": _ALL_ROLES | _DEPOSIT_ROLES | _SUPERVISOR_EXTRA,
    "repartidor": _ALL_ROLES | frozenset({Capability.MOBILE_FIELD_OPERATE}),
    "admin": _ALL_ROLES | _ADMIN_ROLES,
}


def capabilities_for(role: str | None) -> frozenset[Capability]:
    if not role:
        return frozenset()
    return ROLE_CAPABILITIES.get(role, frozenset())


def has_capability(role: str | None, capability: Capability | str) -> bool:
    """Valida la capacidad explicita; rol o capacidad desconocidos se deniegan."""
    try:
        resolved = (
            capability if isinstance(capability, Capability) else Capability(capability)
        )
    except ValueError:
        return False
    return resolved in capabilities_for(role)

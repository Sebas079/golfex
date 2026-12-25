"""Unitarios de la matriz RBAC (SPEC-006 RF-029..RF-034)."""

from __future__ import annotations

import pytest

from app.core.rbac import ROLES, Capability, capabilities_for, has_capability

DEPOSIT_CAPS = {
    Capability.RECEPTION_REGISTER,
    Capability.RECEPTION_CONFIRM_DUPLICATE,
    Capability.PACKAGES_READ,
    Capability.PACKAGES_ASSOCIATE_CLIENT,
    Capability.CLIENTS_SEARCH,
    Capability.CLASSIFICATION_MANAGE,
    Capability.CLASSIFICATION_READ,
}
SUPERVISOR_ONLY = {
    Capability.DEPOSIT_INCIDENTS,
    Capability.RECEPTION_HISTORY_READ,
    Capability.CATALOG_MANAGE,
}
ADMIN_ONLY = {
    Capability.USERS_MANAGE,
    Capability.USERS_RESET_PASSWORD,
    Capability.PLATFORM_CONFIG,
}
AUTH_CAPS = {Capability.AUTH_SESSION, Capability.AUTH_PASSWORD}


def test_mvp_roles_are_exactly_four() -> None:
    assert ROLES == {"operador", "supervisor", "repartidor", "admin"}


def test_operator_matrix() -> None:
    assert capabilities_for("operador") == AUTH_CAPS | DEPOSIT_CAPS
    assert not has_capability("operador", Capability.DEPOSIT_INCIDENTS)
    assert not has_capability("operador", Capability.USERS_MANAGE)
    assert not has_capability("operador", Capability.MOBILE_FIELD_OPERATE)


def test_supervisor_matrix() -> None:
    assert capabilities_for("supervisor") == AUTH_CAPS | DEPOSIT_CAPS | SUPERVISOR_ONLY
    assert not has_capability("supervisor", Capability.USERS_MANAGE)
    assert not has_capability("supervisor", Capability.MOBILE_FIELD_OPERATE)


def test_repartidor_matrix() -> None:
    assert capabilities_for("repartidor") == AUTH_CAPS | {
        Capability.MOBILE_FIELD_OPERATE
    }
    assert not has_capability("repartidor", Capability.PACKAGES_READ)
    assert not has_capability("repartidor", Capability.RECEPTION_REGISTER)


def test_admin_matrix_excludes_deposit_and_mobile() -> None:
    assert capabilities_for("admin") == AUTH_CAPS | ADMIN_ONLY
    for capability in (
        DEPOSIT_CAPS | SUPERVISOR_ONLY | {Capability.MOBILE_FIELD_OPERATE}
    ):
        assert not has_capability("admin", capability)


@pytest.mark.parametrize("role", [None, "", "desconocido", "OPERADOR "])
def test_unknown_or_missing_role_is_denied_by_default(role: str | None) -> None:
    assert capabilities_for(role) == frozenset()
    assert has_capability(role, Capability.PACKAGES_READ) is False


def test_unknown_capability_is_denied_by_default() -> None:
    for role in ROLES:
        assert has_capability(role, "capacidad.inexistente") is False
        assert has_capability(role, Capability.FUTURE_UNASSIGNED) is False

"""Errores de dominio traducidos a RFC 7807 (`application/problem+json`).

Los mensajes nunca incluyen datos del QR ni trazas de stack (NFR de SPEC-001 y
estandares de seguridad 4.1).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class ProblemError(Exception):
    """Error esperado con un codigo estable para el cliente."""

    status: int = 500
    code: str = "internal_error"
    title: str = "Error interno"

    def __init__(
        self,
        detail: str | None = None,
        *,
        extra: Mapping[str, Any] | None = None,
    ) -> None:
        self.detail = detail or self.title
        self.extra: dict[str, Any] = dict(extra or {})
        super().__init__(self.detail)


class InvalidQr(ProblemError):
    status = 422
    code = "invalid_qr"
    title = "Codigo de paquete invalido"


class DuplicateReception(ProblemError):
    status = 409
    code = "duplicate_package"
    title = "El paquete ya fue ingresado"


class DuplicateTrackingCode(ProblemError):
    status = 409
    code = "duplicate_tracking_code"
    title = "Codigo de seguimiento duplicado"


class PackageNotFound(ProblemError):
    status = 404
    code = "package_not_found"
    title = "Paquete no encontrado"


class ClientNotFound(ProblemError):
    status = 404
    code = "client_not_found"
    title = "Cliente no encontrado"


class PackageAlreadyAssociated(ProblemError):
    status = 409
    code = "package_already_associated"
    title = "El paquete ya tiene un cliente asociado"


class Unauthorized(ProblemError):
    status = 401
    code = "unauthorized"
    title = "No autenticado"


class Forbidden(ProblemError):
    status = 403
    code = "forbidden"
    title = "Acceso denegado"


class CsrfInvalid(ProblemError):
    status = 403
    code = "csrf_invalid"
    title = "Token CSRF inválido"

    def __init__(self) -> None:
        super().__init__("La operación requiere un token CSRF válido para la sesión actual.")


class InvalidCredentials(ProblemError):
    status = 401
    code = "invalid_credentials"
    title = "Credenciales inválidas"

    def __init__(self) -> None:
        super().__init__("Usuario o contraseña incorrectos.")


class InvalidRefreshToken(ProblemError):
    status = 401
    code = "refresh_token_invalid"
    title = "Sesión no renovable"

    def __init__(self) -> None:
        super().__init__("La sesión no puede renovarse. Inicie sesión de nuevo.")


class PasswordPolicyViolation(ProblemError):
    status = 422
    code = "password_policy_violation"
    title = "Contraseña débil"

    def __init__(self) -> None:
        super().__init__(
            "La contraseña debe tener entre 12 y 128 caracteres y contener "
            "minúscula, mayúscula, dígito y carácter especial."
        )


class CurrentPasswordInvalid(ProblemError):
    status = 422
    code = "current_password_invalid"
    title = "Contraseña actual incorrecta"

    def __init__(self) -> None:
        super().__init__("La contraseña actual no coincide. No se modificó la contraseña.")


class InvalidUserData(ProblemError):
    """Datos de usuario fuera del contrato (RF-038)."""

    status = 422
    code = "validation_error"
    title = "Error de validacion"

    def __init__(self, detail: str = "El cuerpo de la peticion no es valido.") -> None:
        super().__init__(detail)


class UserNotFound(ProblemError):
    status = 404
    code = "user_not_found"
    title = "Usuario no encontrado"

    def __init__(self) -> None:
        super().__init__("No existe un usuario con el identificador indicado.")


class UsernameConflict(ProblemError):
    status = 409
    code = "username_conflict"
    title = "Nombre de usuario ya registrado"

    def __init__(self) -> None:
        super().__init__("El nombre de usuario ya está en uso.")


class SelfAdminRoleRemovalForbidden(ProblemError):
    status = 409
    code = "self_admin_role_removal_forbidden"
    title = "Operación rechazada"

    def __init__(self) -> None:
        super().__init__("Un administrador no puede quitarse a sí mismo el rol admin.")


class LastAdminProtection(ProblemError):
    status = 409
    code = "last_admin_protection"
    title = "Operación rechazada"

    def __init__(self) -> None:
        super().__init__("El sistema debe conservar al menos un administrador activo.")


class SelfDeactivationForbidden(ProblemError):
    status = 409
    code = "self_deactivation_forbidden"
    title = "Operación rechazada"

    def __init__(self) -> None:
        super().__init__("Un administrador no puede desactivar su propia cuenta.")


class SelfPasswordResetForbidden(ProblemError):
    status = 409
    code = "self_password_reset_forbidden"
    title = "Operación rechazada"

    def __init__(self) -> None:
        super().__init__("Un administrador debe cambiar su contraseña con la contraseña actual.")


class PlatformAuthorizationRequired(ProblemError):
    """T-009: la operación de plataforma exige autorización explícita."""

    status = 403
    code = "platform_authorization_required"
    title = "Autorización de plataforma requerida"

    def __init__(self) -> None:
        super().__init__(
            "La inicialización del primer administrador requiere autorización de plataforma."
        )


class FirstAdminAlreadyExists(ProblemError):
    """T-009: ya existe un administrador activo."""

    status = 409
    code = "first_admin_already_exists"
    title = "Ya existe un administrador activo"

    def __init__(self) -> None:
        super().__init__(
            "La inicialización solo está disponible mientras no exista un administrador activo."
        )


class FirstAdminInitRejected(ProblemError):
    """T-009: datos inválidos o conflicto al inicializar el primer admin."""

    status = 422
    code = "first_admin_init_rejected"
    title = "Inicialización rechazada"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)


class TooManyRequests(ProblemError):
    """T-014: límite de 30 intentos de login por minuto y por IP."""

    status = 429
    code = "rate_limited"
    title = "Demasiados intentos"

    def __init__(self) -> None:
        super().__init__("Se excedió el límite de intentos. Intente nuevamente más tarde.")

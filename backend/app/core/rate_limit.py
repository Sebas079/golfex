"""Límite de tasa de inicio de sesión (SPEC-006 T-014, RF-022/RF-024).

Ventana deslizante de 30 intentos por minuto y por dirección IP. El
almacenamiento es en memoria y por proceso (el despliegue multi-worker debe
moverlo a Redis en el borde, según `PLAN.md`/ERD); cada app FastAPI instancia
su propio limitador para mantener aislamiento entre pruebas.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

LOGIN_RATE_LIMIT = 30
LOGIN_RATE_WINDOW_SECONDS = 60.0


@dataclass(slots=True)
class LoginRateLimiter:
    """Ventana deslizante en proceso, segura para un único event loop."""

    limit: int = LOGIN_RATE_LIMIT
    window_seconds: float = LOGIN_RATE_WINDOW_SECONDS
    clock: Callable[[], float] = field(default=time.monotonic)
    _attempts: dict[str, deque[float]] = field(default_factory=dict)

    def reset(self) -> None:
        self._attempts.clear()

    def try_acquire(self, key: str, *, now: float | None = None) -> bool:
        """Registra un intento y devuelve False si excede el límite vigente."""
        current = self.clock() if now is None else now
        cutoff = current - self.window_seconds
        bucket = self._attempts.get(key)
        if bucket is None:
            bucket = deque()
            self._attempts[key] = bucket
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return False
        bucket.append(current)
        return True

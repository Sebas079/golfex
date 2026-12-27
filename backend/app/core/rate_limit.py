"""Límite de tasa de inicio de sesión (SPEC-006 T-014, RF-022/RF-024).

Ventana deslizante de 30 intentos por minuto y por dirección IP. El
almacenamiento es en memoria y por proceso: el despliegue multi-worker debe
mover el límite compartido al borde (Nginx) y/o a un store compartido (Redis,
según `PLAN.md`/ERD) antes de producción (T-026/T-032). Cada app FastAPI
instancia su propio limitador para mantener aislamiento entre pruebas.

El diccionario está acotado por `max_keys`, purga claves expiradas y aplica
eviction LRU cuando se llena, de modo que IPs rotativas no pueden hacer crecer
la memoria sin cota. La IP real detrás de un proxy solo se deriva de
`X-Forwarded-For` si el peer inmediato está en `GOFLEX_TRUSTED_PROXIES`
(`app.api.deps`); en producción Nginx debe fijar la IP confiable y aplicar
también su propio rate limit.
"""

from __future__ import annotations

import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass, field

LOGIN_RATE_LIMIT = 30
LOGIN_RATE_WINDOW_SECONDS = 60.0
LOGIN_RATE_MAX_KEYS = 10_000
MAX_RATE_LIMIT_KEY_LENGTH = 255


@dataclass(slots=True)
class LoginRateLimiter:
    """Ventana deslizante en proceso, acotada y segura para un único event loop."""

    limit: int = LOGIN_RATE_LIMIT
    window_seconds: float = LOGIN_RATE_WINDOW_SECONDS
    clock: Callable[[], float] = field(default=time.monotonic)
    max_keys: int = LOGIN_RATE_MAX_KEYS
    _attempts: OrderedDict[str, deque[float]] = field(default_factory=OrderedDict)
    _last_prune: float | None = None

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise ValueError("limit debe ser mayor o igual a 1")
        if self.window_seconds <= 0:
            raise ValueError("window_seconds debe ser mayor que 0")
        if self.max_keys < 1:
            raise ValueError("max_keys debe ser mayor o igual a 1")

    @property
    def tracked_keys(self) -> int:
        """Cantidad de claves retenidas en memoria (para diagnóstico/tests)."""
        return len(self._attempts)

    def reset(self) -> None:
        self._attempts.clear()
        self._last_prune = None

    def _prune_expired(self, cutoff: float) -> None:
        expired = [
            key for key, bucket in self._attempts.items() if not bucket or bucket[-1] <= cutoff
        ]
        for key in expired:
            self._attempts.pop(key, None)

    @staticmethod
    def _normalize_key(key: str) -> str:
        normalized = key.strip()[:MAX_RATE_LIMIT_KEY_LENGTH]
        return normalized or "unknown"

    def try_acquire(self, key: str, *, now: float | None = None) -> bool:
        """Registra un intento y devuelve False si excede el límite vigente."""
        current = self.clock() if now is None else now
        cutoff = current - self.window_seconds
        normalized_key = self._normalize_key(key)

        if normalized_key not in self._attempts:
            should_prune = (
                len(self._attempts) >= self.max_keys
                or self._last_prune is None
                or current - self._last_prune >= self.window_seconds
            )
            if should_prune:
                self._prune_expired(cutoff)
                self._last_prune = current
            while len(self._attempts) >= self.max_keys:
                self._attempts.popitem(last=False)
            self._attempts[normalized_key] = deque()
        else:
            self._attempts.move_to_end(normalized_key)

        bucket = self._attempts[normalized_key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return False
        bucket.append(current)
        return True

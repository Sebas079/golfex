# Backend GoFlex — SPEC-001 (recepción y escaneo)

API FastAPI que implementa `docs/specs/SPEC-001-recepcion-y-escaneo/spec.md`
sobre el modelo de `docs/architecture/erd.md` y el contrato
`docs/architecture/openapi.yaml`.

## Requisitos

- Python 3.11+ (probado con 3.13).
- SQLite para desarrollo/pruebas locales; PostgreSQL 16 en CI/staging.

## Instalación

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/macOS
pip install -e ".[dev]"
copy .env.example .env         # completar GOFLEX_JWT_SECRET
```

`GOFLEX_JWT_SECRET` no tiene valor por defecto: sin él la aplicación no arranca
(regla de cero secretos en el repositorio).

## Ejecutar

```bash
uvicorn app.main:create_app --factory --reload
```

- API: `http://127.0.0.1:8000/api/v1`
- OpenAPI: `http://127.0.0.1:8000/api/v1/openapi.json`
- Docs: `http://127.0.0.1:8000/api/v1/docs`

## Pruebas

```bash
pytest                     # unitarias + integración sobre SQLite
ruff check .               # lint
black --check .            # formato
```

La cobertura mínima es 80% y se valida en `pytest` (`--cov-fail-under=80`).

## Migraciones

```bash
# desde la raíz del repositorio
set GOFLEX_DATABASE_URL=postgresql+asyncpg://usuario:clave@localhost:5432/goflex
alembic -c migrations/alembic.ini upgrade head
alembic -c migrations/alembic.ini downgrade -1   # reversible
```

## Decisiones de implementación

| Tema | Decisión | Motivo |
|------|----------|--------|
| Autenticación | Verificación de JWT HS256 (`sub`, `exp`) y usuario activo. Sin login/refresh. | SPEC-006 (acceso y RBAC) sigue en `draft`; RF-013 solo exige identificar al operador. |
| Enums | `VARCHAR + CHECK` (`native_enum=False`). | Mismo modelo en SQLite (tests) y PostgreSQL (CI/producción). |
| Cliente genérico | Se crea de forma perezosa y única (`EXTERNO`). | No requiere seed y cumple RF-011. |
| Duplicado confirmado | Nueva `reception` enlazada a la anterior; se actualizan `hash_code`/`security_digit` si vienen. | RF-006 exige conservar el historial. |
| Concurrencia | Índices únicos parciales + traducción de `IntegrityError` a `409`. | Dos operadores no pueden crear dos ingresos originales. |
| Tests | SQLite local; PostgreSQL 16 con Alembic en CI. | No hay Docker/Postgres en la máquina de desarrollo. |

## Trazabilidad

| Tarea | Implementación |
|-------|----------------|
| T-001 | `app/services/qr.py` |
| T-002, T-005 | `app/services/clients.py` |
| T-003, T-006, T-007, T-008 | `app/services/receptions.py` |
| T-004 | `app/api/v1/receptions.py` (manual), `app/services/clients.py` |
| T-016 | `migrations/versions/0001_reception.py` |

# Frontend Web — SPEC-001 (recepcion y escaneo)

Panel Next.js 14 (App Router, TypeScript `strict`, Tailwind CSS) que consume la
API de GoFlex a traves de un **BFF** (`/api/goflex/...`).

El navegador **nunca** ve el token: el BFF lo agrega del lado servidor desde una
cookie `httpOnly` (`goflex_token`, contrato de SPEC-006) o, solo en desarrollo,
desde `GOFLEX_DEV_TOKEN`.

## Requisitos

- Node.js 20+ (probado con 24).
- Backend de GoFlex en `http://127.0.0.1:8000` con la migracion aplicada.

## Instalacion

```powershell
cd frontend-web
npm install
copy .env.example .env.local
```

Completar `.env.local`:

```dotenv
GOFLEX_API_URL=http://127.0.0.1:8000/api/v1
GOFLEX_DEV_TOKEN=1234
```

Para pruebas locales el backend acepta el token simple `1234` (ver
`GOFLEX_DEV_ACCESS_TOKEN`); el panel solo lo reenvia. Si preferis un JWT real,
generalo abajo. En staging y produccion el token simple se ignora.

## Preparar el backend para probar

Desde la raiz del repositorio:

```powershell
cd backend
$env:GOFLEX_JWT_SECRET = "dev-secret-cambiar-123456"
$env:GOFLEX_DATABASE_URL = "sqlite+aiosqlite:///./goflex.db"
$env:GOFLEX_DEV_ACCESS_TOKEN = "1234"
alembic -c ../migrations/alembic.ini upgrade head
```

Crear el usuario operador (idempotente):

```powershell
@'
import asyncio

from sqlalchemy import select

from app.core.config import Settings
from app.db.models import User
from app.db.session import build_engine, build_session_factory


async def main() -> None:
    settings = Settings()
    engine = build_engine(settings.database_url)
    factory = build_session_factory(engine)
    async with factory() as session:
        user = await session.scalar(
            select(User).where(User.username == "operador")
        )
        if user is None:
            session.add(
                User(
                    username="operador",
                    display_name="Operador Deposito",
                    is_active=True,
                )
            )
            await session.commit()
            print("Usuario 'operador' creado.")
        else:
            print("El usuario 'operador' ya existe.")
    await engine.dispose()


asyncio.run(main())
'@ | .\.venv\Scripts\python.exe -
```

Generar el JWT de desarrollo (opcional, si no usas `1234`):

```powershell
@'
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import Settings

settings = Settings()
token = jwt.encode(
    {"sub": "operador", "exp": datetime.now(timezone.utc) + timedelta(hours=8)},
    settings.jwt_secret,
    algorithm=settings.jwt_algorithm,
)
print(token)
'@ | .\.venv\Scripts\python.exe -
```

> Mientras SPEC-006 (acceso y RBAC) siga en `draft` no existe login. Este token
> es solo para desarrollo y `GOFLEX_DEV_TOKEN` se ignora en produccion.

## Comandos

```powershell
npm run dev            # http://localhost:3000
npm run build          # build de produccion
npm run typecheck      # TypeScript strict
npm run lint           # ESLint (next/core-web-vitals)
npm test               # Vitest
npm run test:coverage  # Vitest + cobertura (umbral 80%)
```

## BFF: rutas permitidas

| Metodo | Ruta | RF |
|--------|------|----|
| POST | `/receptions/scan` | RF-001, RF-005, RF-006, RF-012 |
| POST | `/receptions/manual` | RF-008, RF-010, RF-011 |
| GET | `/clients` | RF-009, RF-011 |
| GET | `/packages` | RF-014 |
| GET | `/packages/{uuid}` | RF-004, RF-006, RF-014 |
| POST | `/packages/{uuid}/associate-client` | RF-004, RF-011 |

Cualquier otra ruta o metodo responde `404 proxy_route_not_allowed` sin tocar
el backend. La lista vive en `lib/api/allowlist.ts` y esta cubierta por tests.

## Estructura

```text
app/
  api/goflex/[...path]/route.ts   BFF: token server-side + lista blanca
  layout.tsx, globals.css         shell y estilos
components/ui/                    primitivas (boton, input, card, alert, dialog)
lib/api/schemas.ts                contrato Zod del OpenAPI
lib/api/client.ts                 cliente tipado del BFF
lib/http/problem.ts               RFC 7807
lib/env.ts, lib/format.ts         configuracion y utilidades
```

## Decisiones

| Tema | Decision | Motivo |
|------|----------|--------|
| Acceso a la API | BFF en route handler | El token no llega al navegador (estandar §6) |
| Token en desarrollo | `GOFLEX_DEV_TOKEN` solo si `NODE_ENV != production` | SPEC-006 sigue en `draft` |
| Contrato | Zod sobre las respuestas | Un cambio del backend falla rapido y visible |
| UI | Primitivas propias al estilo Shadcn | Menos dependencias y control total |

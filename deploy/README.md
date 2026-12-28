# Despliegue — GoFlex Platform (T-025/T-026)

Configuración de borde y entornos para SPEC-006. Los secretos nunca van al
repositorio: solo plantillas `*.env.example` con placeholders.

## Entornos

| Archivo | Uso | Token dev |
|---|---|---|
| `../.env.example` (raíz) | Desarrollo local con `docker-compose.yml` | `1234` (solo `local`/`dev`) |
| `env/staging.env.example` | Staging en VPS | Vacío (obligatorio) |
| `env/production.env.example` | Producción en VPS | Vacío (obligatorio) |

Copiar la plantilla a un archivo ignorado por git (`.env`) y completar los
valores en el host. Generar secretos con
`openssl rand -hex 32` (mínimo 32 bytes para `GOFLEX_JWT_SECRET`).

## Desarrollo local (sin Docker)

```bash
# Terminal 1 — backend
cd backend && .\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload --port 8000
# Terminal 2 — panel web
cd frontend-web && npm run dev   # http://localhost:3000
```

Variables mínimas del backend local: `GOFLEX_ENV=local`,
`GOFLEX_JWT_SECRET=<32+ bytes>`, `GOFLEX_DEV_ACCESS_TOKEN=1234`,
`GOFLEX_CORS_ALLOWED_ORIGINS=http://localhost:3000`.
Primer `admin` (solo CLI, nunca por API pública):

```powershell
$env:GOFLEX_PLATFORM_ADMIN_TOKEN = "<token-de-plataforma>"
backend\.venv\Scripts\python.exe -m app.cli.init_admin --username admin --display-name Admin --password <temporal>
```

## Con Docker (dev)

```bash
cp .env.example .env   # completar POSTGRES_PASSWORD y GOFLEX_JWT_SECRET
docker compose up -d --build
```

## Staging / producción (VPS)

```bash
docker compose --env-file deploy/env/staging.env -f docker-compose.staging.yml up -d --build
```

- Nginx sin root (`nginxinc/nginx-unprivileged`, FS solo lectura), TLS 1.2+
  con certificados Certbot en `GOFLEX_TLS_CERT_DIR` (`fullchain.pem`,
  `privkey.pem`), HSTS y cabeceras en `deploy/nginx/snippets/`.
- Rate limit de login en el borde (`limit_req zone=login_per_ip`) además del
  límite 30/min/IP del backend; query strings con credenciales rechazadas en
  Nginx antes de llegar a la aplicación y fuera de los access logs.
- `GOFLEX_DEV_ACCESS_TOKEN` y `GOFLEX_DEV_TOKEN` vacíos; el backend además
  los ignora fuera de `local`/`dev`.
- `GOFLEX_TRUSTED_PROXIES=172.28.0.10/32` (IP fija del contenedor Nginx):
  solo desde ese proxy se deriva la IP real de `X-Forwarded-For`.

## Migraciones (T-025)

Ver `runbooks/migration-0002-backup-rollback.md`. Resumen: backup previo
obligatorio (`scripts/deploy/backup-pre-migration.sh`, `pg_dumpall` + ZSTD +
SHA-256, retención 7 días local / 30 días S3), luego
`scripts/deploy/migrate.sh`. En staging/producción `--skip-backup` está
bloqueado por el script.

## Pendientes operativos (requieren VPS/PostgreSQL real)

- Validar `0002_spec006_auth.py` contra PostgreSQL real (upgrade/downgrade) y
  el advisory lock de último admin; en local solo se probó SQLite.
- CSP actual es estricta (`script-src 'self'`); Next.js App Router inyecta
  scripts inline de hidratación, por lo que antes de exponer el portal en
  producción hay que adoptar nonce/hashes o ajustar la directiva probándola
  en staging.
- Lockfile Python con hashes: hoy las dependencias se resuelven desde
  `pyproject.toml`; generar el lock al estrenar el pipeline de releases.

# Runbook — Migración 0002 (SPEC-006): backup y rollback (T-025)

Migración: `migrations/versions/0002_spec006_auth.py` (usuarios con
credenciales/rol/bloqueo/cambio obligatorio, `auth_sessions`,
`refresh_tokens`, `security_events`). Es reversible con Alembic, pero el
`downgrade` **elimina** las tablas y columnas de SPEC-006 (pérdida de datos).
El rollback preferido es restaurar el backup previo.

## Antes de migrar (obligatorio)

```bash
# 1) Backup previo (pg_dumpall + ZSTD + SHA-256; S3 opcional)
scripts/deploy/backup-pre-migration.sh \
  --compose-file docker-compose.staging.yml --service postgres \
  --local-dir /var/backups/goflex --s3-uri s3://goflex-backups/staging \
  --label pre-0002

# 2) Migrar (vuelve a exigir backup; --skip-backup bloqueado en staging/prod)
scripts/deploy/migrate.sh --compose-file docker-compose.staging.yml \
  --environment staging --target 0002 --local-dir /var/backups/goflex
```

Verificar el backup: `zstd -t <archivo>.sql.zst` y
`sha256sum -c <archivo>.sql.zst.sha256` en el mismo directorio.

## Rollback preferido: restaurar backup

```bash
# Sobre un PostgreSQL limpio (volumen nuevo). Detener antes backend/frontend.
scripts/deploy/rollback-migration.sh --mode restore \
  --backup /var/backups/goflex/goflex-pre-0002-<timestamp>.sql.zst \
  --compose-file docker-compose.staging.yml --service postgres --confirm
```

Luego recrear servicios y verificar health/login.

## Rollback destructivo: downgrade Alembic

Solo si no hay datos SPEC-006 que conservar. Requiere ambas confirmaciones:

```bash
scripts/deploy/rollback-migration.sh --mode downgrade --target 0001 \
  --compose-file docker-compose.staging.yml \
  --confirm --accept-data-loss
```

## Reglas

- Nunca `docker compose down -v` ni borrar volúmenes sin aprobación humana
  explícita (y, para producción, del `@security-agent` y `@auditor-agent`).
- Retención estándar: backup diario 02:00 UTC, 7 días local / 30 días S3.
- Dry-run disponible en los tres scripts (`--dry-run`) para revisar el plan.
- Validación pendiente: esta migración debe probarse contra PostgreSQL real
  en staging (upgrade + downgrade + restore) antes de producción; en local
  solo se ejecutó sobre SQLite temporal.

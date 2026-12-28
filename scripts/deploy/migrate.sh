#!/usr/bin/env bash
# Migración de base de datos con backup previo obligatorio (T-025).
#
# Flujo: backup (scripts/deploy/backup-pre-migration.sh) → alembic upgrade →
# verificación de revisión actual. En staging/producción no se permite omitir el
# backup. El plan de rollback está en
# deploy/runbooks/migration-0002-backup-rollback.md.
#
# Uso (host, con GOFLEX_DATABASE_URL y Python/Alembic):
#   GOFLEX_DATABASE_URL=postgresql+asyncpg://... \
#     scripts/deploy/migrate.sh --environment staging --target 0002 \
#     --local-dir /var/backups/goflex --s3-uri s3://goflex-backups/staging
#
# Uso (docker compose, migraciones montadas en /app/migrations):
#   scripts/deploy/migrate.sh --compose-file docker-compose.staging.yml \
#     --environment staging --target 0002 --local-dir /var/backups/goflex
#
# Para SQLite local (solo dev) hace copia del archivo .db como backup.
set -euo pipefail
umask 077

TARGET="head"
ENVIRONMENT="${GOFLEX_ENV:-local}"
COMPOSE_FILE=""
BACKUP_LOCAL_DIR="./backups"
S3_URI=""
SKIP_BACKUP=0
DRY_RUN=0
PYTHON_BIN="${PYTHON_BIN:-python3}"
ALEMBIC_INI="${ALEMBIC_INI:-migrations/alembic.ini}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) TARGET="${2:?falta revisión destino}"; shift 2 ;;
    --environment) ENVIRONMENT="${2:?falta entorno}"; shift 2 ;;
    --compose-file) COMPOSE_FILE="${2:?falta ruta}"; shift 2 ;;
    --backup-dir) BACKUP_LOCAL_DIR="${2:?falta directorio}"; shift 2 ;;
    --s3-uri) S3_URI="${2:?falta s3://...}"; shift 2 ;;
    --python) PYTHON_BIN="${2:?falta python}"; shift 2 ;;
    --alembic-ini) ALEMBIC_INI="${2:?falta alembic.ini}"; shift 2 ;;
    --skip-backup) SKIP_BACKUP=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "❌ Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

ENV_LOWER="$(printf '%s' "$ENVIRONMENT" | tr '[:upper:]' '[:lower:]')"
case "$ENV_LOWER" in
  staging|production|prod)
    if (( SKIP_BACKUP == 1 )); then
      echo "❌ En $ENVIRONMENT el backup previo es obligatorio (no usar --skip-backup)." >&2
      exit 1
    fi
    ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_SCRIPT="$SCRIPT_DIR/backup-pre-migration.sh"

is_sqlite=0
DB_URL="${GOFLEX_DATABASE_URL:-}"
if [[ -z "$COMPOSE_FILE" && "$DB_URL" == sqlite* ]]; then
  is_sqlite=1
fi

if (( DRY_RUN == 0 )); then
  if [[ -z "$COMPOSE_FILE" && -z "$DB_URL" ]]; then
    echo "❌ Falta GOFLEX_DATABASE_URL o --compose-file." >&2
    exit 1
  fi

  if [[ -z "$COMPOSE_FILE" ]] && ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "❌ Falta $PYTHON_BIN para ejecutar Alembic." >&2
    exit 1
  fi

  if [[ -z "$COMPOSE_FILE" && ! -f "$ALEMBIC_INI" ]]; then
    echo "❌ No existe $ALEMBIC_INI (ejecutar desde la raíz del repo)." >&2
    exit 1
  fi
fi

if (( DRY_RUN == 1 )); then
  echo "[dry-run] Entorno: $ENVIRONMENT · destino Alembic: $TARGET"
  if (( SKIP_BACKUP == 0 )); then
    if (( is_sqlite == 1 )); then
      echo "[dry-run] Backup: copia del archivo SQLite de GOFLEX_DATABASE_URL"
    else
      echo "[dry-run] Backup: $BACKUP_SCRIPT (dir=$BACKUP_LOCAL_DIR)"
    fi
  else
    echo "[dry-run] Backup OMITIDO (--skip-backup; solo permitido en local/dev)"
  fi
  if [[ -n "$COMPOSE_FILE" ]]; then
    echo "[dry-run] Alembic: docker compose -f $COMPOSE_FILE run --rm backend alembic -c migrations/alembic.ini upgrade $TARGET"
  else
    echo "[dry-run] Alembic: GOFLEX_DATABASE_URL=$DB_URL $PYTHON_BIN -m alembic -c $ALEMBIC_INI upgrade $TARGET"
  fi
  exit 0
fi

if (( SKIP_BACKUP == 0 )); then
  if (( is_sqlite == 1 )); then
    SQLITE_PATH="${DB_URL#sqlite*://}"
    SQLITE_PATH="${SQLITE_PATH#/}"
    SQLITE_PATH="${SQLITE_PATH%%\?*}"
    if [[ -f "$SQLITE_PATH" ]]; then
      mkdir -p "$BACKUP_LOCAL_DIR"
      STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
      cp -p "$SQLITE_PATH" "$BACKUP_LOCAL_DIR/sqlite-$(basename "$SQLITE_PATH")-${STAMP}.bak"
      echo "✅ Backup SQLite: $BACKUP_LOCAL_DIR/sqlite-$(basename "$SQLITE_PATH")-${STAMP}.bak"
    else
      echo "⚠️  SQLite no existe todavía ($SQLITE_PATH); sin backup previo."
    fi
  else
    BACKUP_ARGS=(--local-dir "$BACKUP_LOCAL_DIR" --label "pre-${TARGET}")
    [[ -n "$COMPOSE_FILE" ]] && BACKUP_ARGS+=(--compose-file "$COMPOSE_FILE" --service postgres)
    [[ -n "$S3_URI" ]] && BACKUP_ARGS+=(--s3-uri "$S3_URI")
    "$BACKUP_SCRIPT" "${BACKUP_ARGS[@]}"
  fi
fi

echo "🚀 Aplicando migración Alembic hasta '$TARGET' (entorno=$ENVIRONMENT)..."
if [[ -n "$COMPOSE_FILE" ]]; then
  docker compose -f "$COMPOSE_FILE" run --rm --no-deps backend \
    alembic -c migrations/alembic.ini upgrade "$TARGET"
  docker compose -f "$COMPOSE_FILE" run --rm --no-deps backend \
    alembic -c migrations/alembic.ini current
else
  GOFLEX_DATABASE_URL="$DB_URL" "$PYTHON_BIN" -m alembic -c "$ALEMBIC_INI" upgrade "$TARGET"
  GOFLEX_DATABASE_URL="$DB_URL" "$PYTHON_BIN" -m alembic -c "$ALEMBIC_INI" current
fi
echo "✅ Migración aplicada hasta '$TARGET'."

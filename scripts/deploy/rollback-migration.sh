#!/usr/bin/env bash
# Rollback de la migración 0002 SPEC-006 (T-025).
#
# Dos modos:
#   restore   (recomendado) Restaura el backup previo pg_dumpall+ZSTD en un
#             clúster PostgreSQL limpio. Verifica SHA-256 y zstd -t antes de
#             tocar la base. Requiere --confirm.
#   downgrade Ejecuta `alembic downgrade 0001`. OJO: elimina las tablas
#             auth_sessions/refresh_tokens/security_events y las columnas de
#             credenciales/rol/bloqueo de users (pérdida de datos SPEC-006).
#             Requiere --confirm y --accept-data-loss.
#
# El backup se restaura sobre un PostgreSQL vacío (volumen nuevo o base limpia);
# ver deploy/runbooks/migration-0002-backup-rollback.md. Nunca ejecutar `down -v`
# ni borrar volúmenes sin aprobación del @security-agent, @auditor-agent y humano.
#
# Uso:
#   scripts/deploy/rollback-migration.sh --mode restore --backup /var/backups/goflex/goflex-pre-0002-....sql.zst \
#     --compose-file docker-compose.staging.yml --service postgres --confirm
#   scripts/deploy/rollback-migration.sh --mode downgrade --target 0001 \
#     --compose-file docker-compose.staging.yml --confirm --accept-data-loss
set -euo pipefail
umask 077

MODE="restore"
BACKUP_FILE=""
TARGET="0001"
COMPOSE_FILE=""
SERVICE="postgres"
DATABASE_USER="goflex"
DATABASE_NAME="postgres"
CONFIRM=0
ACCEPT_DATA_LOSS=0
DRY_RUN=0
PYTHON_BIN="${PYTHON_BIN:-python3}"
ALEMBIC_INI="${ALEMBIC_INI:-migrations/alembic.ini}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --mode) MODE="${2:?falta modo restore|downgrade}"; shift 2 ;;
    --backup) BACKUP_FILE="${2:?falta archivo .sql.zst}"; shift 2 ;;
    --target) TARGET="${2:?falta revisión destino}"; shift 2 ;;
    --compose-file) COMPOSE_FILE="${2:?falta ruta}"; shift 2 ;;
    --service) SERVICE="${2:?falta servicio}"; shift 2 ;;
    --db-user) DATABASE_USER="${2:?falta usuario}"; shift 2 ;;
    --db-name) DATABASE_NAME="${2:?falta base}"; shift 2 ;;
    --confirm) CONFIRM=1; shift ;;
    --accept-data-loss) ACCEPT_DATA_LOSS=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "❌ Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

if [[ "$MODE" == "restore" ]]; then
  if [[ -z "$BACKUP_FILE" || ! -f "$BACKUP_FILE" ]]; then
    echo "❌ Modo restore requiere --backup con un archivo existente." >&2
    exit 1
  fi
  for tool in zstd sha256sum; do
    if ! command -v "$tool" >/dev/null 2>&1; then
      echo "❌ Falta la herramienta requerida: $tool" >&2
      exit 1
    fi
  done
  if ! zstd -t -q "$BACKUP_FILE"; then
    echo "❌ El backup no pasó zstd -t; no restaurar." >&2
    exit 1
  fi
  if [[ -f "${BACKUP_FILE}.sha256" ]]; then
    ( cd "$(dirname "$BACKUP_FILE")" && sha256sum -c "$(basename "${BACKUP_FILE}.sha256")" )
  else
    echo "⚠️  No se encontró ${BACKUP_FILE}.sha256; continuando solo con zstd -t."
  fi
  if (( CONFIRM == 0 )); then
    echo "❌ Restaurar reemplaza datos de la base. Agregar --confirm." >&2
    echo "   Recomendado: restaurar sobre un PostgreSQL limpio (volumen nuevo)." >&2
    exit 1
  fi
  if (( DRY_RUN == 1 )); then
    echo "[dry-run] Restaurar $BACKUP_FILE en base '$DATABASE_NAME' (usuario $DATABASE_USER)"
    echo "[dry-run] Detener backend/frontend antes de restaurar y recrear el clúster/volumen."
    exit 0
  fi
  if [[ -n "$COMPOSE_FILE" ]]; then
    if ! command -v docker >/dev/null 2>&1; then
      echo "❌ Falta docker para el modo compose." >&2
      exit 1
    fi
    echo "🛑 Deteniendo servicios de aplicación..."
    docker compose -f "$COMPOSE_FILE" stop backend frontend-web || true
    echo "♻️  Restaurando backup en PostgreSQL (clúster limpio)..."
    zstd -dc "$BACKUP_FILE" | docker compose -f "$COMPOSE_FILE" exec -T "$SERVICE" \
      sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres'
  else
    if ! command -v psql >/dev/null 2>&1; then
      echo "❌ Falta psql (modo host)." >&2
      exit 1
    fi
    echo "♻️  Restaurando backup en PostgreSQL (clúster limpio)..."
    zstd -dc "$BACKUP_FILE" | psql -v ON_ERROR_STOP=1 -U "$DATABASE_USER" -d "$DATABASE_NAME"
  fi
  echo "✅ Restore completado. Reiniciar servicios y verificar login/health."
  exit 0
fi

if [[ "$MODE" != "downgrade" ]]; then
  echo "❌ Modo inválido: $MODE (usar restore o downgrade)." >&2
  exit 2
fi

if (( CONFIRM == 0 || ACCEPT_DATA_LOSS == 0 )); then
  echo "❌ downgrade destructivo: elimina sesiones, refresh tokens, eventos de" >&2
  echo "   seguridad y columnas de credenciales/rol/bloqueo. Requiere --confirm" >&2
  echo "   y --accept-data-loss. Preferir --mode restore si hay datos que conservar." >&2
  exit 1
fi

if (( DRY_RUN == 1 )); then
  echo "[dry-run] Alembic downgrade $TARGET (destructivo, pérdida de datos SPEC-006)"
  exit 0
fi

if [[ -n "$COMPOSE_FILE" ]]; then
  docker compose -f "$COMPOSE_FILE" run --rm --no-deps backend \
    alembic -c migrations/alembic.ini downgrade "$TARGET"
else
  if [[ -z "${GOFLEX_DATABASE_URL:-}" ]]; then
    echo "❌ Falta GOFLEX_DATABASE_URL en modo host." >&2
    exit 1
  fi
  "$PYTHON_BIN" -m alembic -c "$ALEMBIC_INI" downgrade "$TARGET"
fi
echo "⚠️  Downgrade a $TARGET completado (datos SPEC-006 descartados)."

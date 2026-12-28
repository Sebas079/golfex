#!/usr/bin/env bash
# Backup previo a migraciones (T-025, RF-004/RF-039/RF-043/RF-066).
#
# Genera un dump completo con pg_dumpall, lo comprime con ZSTD, valida la
# integridad del archivo, calcula SHA-256 y opcionalmente lo sube a S3.
# Soporta PostgreSQL en host (pg_dumpall + variables PG*) o dentro de un
# servicio de docker compose (--compose-file + --service).
#
# Estándar: PostgreSQL diario 02:00 UTC; retención 7 días local y 30 días S3.
# Este script no incluye credenciales en la línea de comandos.
#
# Uso:
#   scripts/deploy/backup-pre-migration.sh \
#     --compose-file docker-compose.staging.yml --service postgres \
#     --local-dir /var/backups/goflex --s3-uri s3://goflex-backups/staging
#
#   PGHOST=127.0.0.1 PGUSER=goflex PGDATABASE=postgres \
#     scripts/deploy/backup-pre-migration.sh --local-dir ./backups --label pre-0002
set -euo pipefail
umask 077

COMPOSE_FILE=""
SERVICE="postgres"
LOCAL_DIR="./backups"
S3_URI=""
LABEL="pre-migration"
DRY_RUN=0
PRUNE=1

usage() {
  sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --compose-file) COMPOSE_FILE="${2:?falta ruta}"; shift 2 ;;
    --service) SERVICE="${2:?falta servicio}"; shift 2 ;;
    --local-dir) LOCAL_DIR="${2:?falta directorio}"; shift 2 ;;
    --s3-uri) S3_URI="${2:?falta s3://...}"; shift 2 ;;
    --label) LABEL="${2:?falta etiqueta}"; shift 2 ;;
    --no-prune) PRUNE=0; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "❌ Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

for tool in zstd sha256sum; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "❌ Falta la herramienta requerida: $tool" >&2
    exit 1
  fi
done

if [[ -n "$COMPOSE_FILE" ]]; then
  if [[ ! -f "$COMPOSE_FILE" ]]; then
    echo "❌ No existe el compose file: $COMPOSE_FILE" >&2
    exit 1
  fi
  if ! command -v docker >/dev/null 2>&1; then
    echo "❌ Falta docker para el modo compose." >&2
    exit 1
  fi
else
  if ! command -v pg_dumpall >/dev/null 2>&1; then
    echo "❌ Falta pg_dumpall (modo host) o usar --compose-file." >&2
    exit 1
  fi
fi

if [[ -n "$S3_URI" ]] && ! command -v aws >/dev/null 2>&1; then
  echo "❌ Se pidió --s3-uri pero aws CLI no está disponible." >&2
  exit 1
fi

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BASE_NAME="goflex-${LABEL}-${TIMESTAMP}.sql.zst"
mkdir -p "$LOCAL_DIR"
BACKUP_FILE="$LOCAL_DIR/$BASE_NAME"
CHECKSUM_FILE="${BACKUP_FILE}.sha256"
TMP_FILE="${BACKUP_FILE}.tmp"

dump_cmd() {
  if [[ -n "$COMPOSE_FILE" ]]; then
    docker compose -f "$COMPOSE_FILE" exec -T "$SERVICE" \
      sh -c 'pg_dumpall -U "$POSTGRES_USER"'
  else
    pg_dumpall
  fi
}

if (( DRY_RUN == 1 )); then
  echo "[dry-run] Backup PostgreSQL → $BACKUP_FILE"
  if [[ -n "$COMPOSE_FILE" ]]; then
    echo "[dry-run] Origen: docker compose -f $COMPOSE_FILE exec -T $SERVICE pg_dumpall"
  else
    echo "[dry-run] Origen: pg_dumpall (PGHOST=${PGHOST:-local})"
  fi
  echo "[dry-run] Compresión: zstd -T0 -3; verificación zstd -t; SHA-256 en $CHECKSUM_FILE"
  [[ -n "$S3_URI" ]] && echo "[dry-run] Subida S3: $S3_URI/$BASE_NAME"
  (( PRUNE == 1 )) && echo "[dry-run] Limpieza local: goflex-*.sql.zst* con más de 7 días en $LOCAL_DIR"
  exit 0
fi

echo "📦 Backup PostgreSQL (label=${LABEL}) → $BACKUP_FILE"
trap 'rm -f "$TMP_FILE"' EXIT

if ! dump_cmd | zstd -T0 -3 -q -c > "$TMP_FILE"; then
  echo "❌ Falló pg_dumpall/zstd; no continuar con la migración." >&2
  exit 1
fi

if [[ ! -s "$TMP_FILE" ]]; then
  echo "❌ El backup quedó vacío; no continuar con la migración." >&2
  exit 1
fi

if ! zstd -t -q "$TMP_FILE"; then
  echo "❌ El archivo ZSTD no pasó la verificación de integridad." >&2
  exit 1
fi

mv "$TMP_FILE" "$BACKUP_FILE"
trap - EXIT
( cd "$LOCAL_DIR" && sha256sum "$BASE_NAME" > "$(basename "$CHECKSUM_FILE")" )
chmod 600 "$BACKUP_FILE" "$CHECKSUM_FILE"

echo "✅ Backup: $BACKUP_FILE ($(wc -c < "$BACKUP_FILE") bytes)"
echo "✅ SHA-256: $(cat "$CHECKSUM_FILE")"

if [[ -n "$S3_URI" ]]; then
  PREFIX="${S3_URI%/}"
  echo "☁️  Subiendo a $PREFIX/$BASE_NAME"
  aws s3 cp "$BACKUP_FILE" "$PREFIX/$BASE_NAME" --sse AES256 --only-show-errors
  aws s3 cp "$CHECKSUM_FILE" "$PREFIX/${BASE_NAME}.sha256" --sse AES256 --only-show-errors
  echo "✅ Subido a S3 (retención estándar: 30 días)."
fi

if (( PRUNE == 1 )); then
  find "$LOCAL_DIR" -maxdepth 1 -type f \
    \( -name 'goflex-*.sql.zst' -o -name 'goflex-*.sql.zst.sha256' \) \
    -mtime +7 -print -delete
fi

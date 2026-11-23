#!/usr/bin/env bash
# Valida que Memory.md no supere el límite duro de 50 líneas.
set -euo pipefail

FILE="${1:-Memory.md}"
LIMIT=50

if [[ ! -f "$FILE" ]]; then
  echo "❌ No existe $FILE"
  exit 1
fi

LINES=$(awk 'END { print NR }' "$FILE")

if (( LINES > LIMIT )); then
  echo "❌ $FILE tiene $LINES líneas (máximo $LIMIT)."
  echo "   Resumí lo obsoleto o mové el detalle a docs/memory-archive.md."
  exit 1
fi

echo "✅ $FILE: $LINES/$LIMIT líneas."

#!/usr/bin/env bash
# Regenera docs/specs/INDEX.md a partir de los spec.md y task.md.
set -euo pipefail

SPECS_DIR="${1:-docs/specs}"
INDEX="$SPECS_DIR/INDEX.md"
tmp="$(mktemp)"

front_value() {
  local file="$1"
  local key="$2"
  grep -m1 -E "^${key}:" "$file" 2>/dev/null \
    | sed -E "s/^${key}:[[:space:]]*//; s/[[:space:]]*#.*$//; s/^\"(.*)\"$/\1/; s/^'(.*)'$/\1/" \
    || true
}

{
  echo "# INDEX.md — Registro de Especificaciones"
  echo "> Generado por \`scripts/ci/sync-index.sh\`. No editar a mano."
  echo ""
  echo "| Spec | Estado | Tareas | Progreso | Owner |"
  echo "|------|--------|--------|----------|-------|"

  shopt -s nullglob
  for spec_dir in "$SPECS_DIR"/SPEC-*/; do
    spec_dir="${spec_dir%/}"
    spec_file="$spec_dir/spec.md"
    task_file="$spec_dir/task.md"
    spec_name="$(basename "$spec_dir")"

    [[ -f "$spec_file" ]] || continue

    status="$(front_value "$spec_file" status)"
    owner="$(front_value "$spec_file" owner)"
    [[ -n "$status" ]] || status="draft"
    [[ -n "$owner" ]] || owner="—"

    total=0
    done_count=0
    if [[ -f "$task_file" ]]; then
      total=$(grep -cE '^[[:space:]]*- \[[ x]\] T-[0-9]+' "$task_file" || true)
      done_count=$(grep -cE '^[[:space:]]*- \[x\] T-[0-9]+' "$task_file" || true)
    fi

    pct=0
    if (( total > 0 )); then
      pct=$(( done_count * 100 / total ))
    fi

    echo "| $spec_name | $status | ${done_count}/${total} | ${pct}% | $owner |"
  done
} > "$tmp"

mv "$tmp" "$INDEX"
echo "✅ $INDEX actualizado."

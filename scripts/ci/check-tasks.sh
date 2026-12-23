#!/usr/bin/env bash
# Valida la coherencia de cada docs/specs/SPEC-*/task.md.
set -euo pipefail

SPECS_DIR="${1:-docs/specs}"
fail=0

shopt -s nullglob

for task_file in "$SPECS_DIR"/SPEC-*/task.md; do
  spec_dir="$(dirname "$task_file")"
  spec_file="$spec_dir/spec.md"
  spec_name="$(basename "$spec_dir")"

  if [[ ! -f "$spec_file" ]]; then
    echo "❌ $spec_name: falta spec.md junto a task.md"
    fail=1
    continue
  fi

  total=$(grep -cE '^[[:space:]]*- \[[ x]\] T-[0-9]+' "$task_file" || true)
  done_count=$(grep -cE '^[[:space:]]*- \[x\] T-[0-9]+' "$task_file" || true)
  pct=0
  if (( total > 0 )); then
    pct=$(( done_count * 100 / total ))
  fi

  header=$(grep -m1 -E '^> Progreso:' "$task_file" || true)
  if [[ -z "$header" ]]; then
    echo "❌ $spec_name: falta la cabecera '> Progreso: X/Y (Z%)'"
    fail=1
  else
    expected="> Progreso: ${done_count}/${total} (${pct}%)"
    if [[ "$header" != "$expected"* ]]; then
      echo "❌ $spec_name: cabecera desactualizada."
      echo "   Actual:   $header"
      echo "   Esperada: $expected · Actualizado: AAAA-MM-DD"
      fail=1
    fi
  fi

  # Solo el ID que abre cada línea de checklist; las menciones en prosa
  # ("T-009..T-012", "validar T-019") no cuentan como tareas.
  ids=$(sed -nE 's/^[[:space:]]*- \[[ x]\] (T-[0-9]+).*/\1/p' "$task_file" | sort || true)
  dupes=$(echo "$ids" | uniq -d || true)
  if [[ -n "$dupes" ]]; then
    echo "❌ $spec_name: IDs de tarea duplicados: $(echo "$dupes" | tr '\n' ' ')"
    fail=1
  fi

  while IFS= read -r line; do
    if ! grep -qE 'RF-[0-9]+' <<< "$line"; then
      echo "❌ $spec_name: tarea sin RF asociado: $line"
      fail=1
      continue
    fi
    for rf in $(grep -oE 'RF-[0-9]+' <<< "$line"); do
      if ! grep -qE "\b${rf}\b" "$spec_file"; then
        echo "❌ $spec_name: $rf no existe en spec.md"
        fail=1
      fi
    done
  done < <(grep -E '^[[:space:]]*- \[[ x]\] T-[0-9]+' "$task_file" || true)

  echo "✅ $spec_name: ${done_count}/${total} tareas (${pct}%)."
done

if (( fail != 0 )); then
  echo "❌ Validación de task.md fallida."
  exit 1
fi

echo "✅ Todos los task.md son válidos."

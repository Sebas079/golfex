# docs/ — Guía rápida SDD

## Estructura

```
docs/
  MVP.md                     Alcance del MVP y desglose en specs
  memory-archive.md          Histórico de Memory.md (detalle que se resume)
  architecture/
    README.md                ERD y OpenAPI (Lote E)
  specs/
    INDEX.md                 Dashboard de progreso (autogenerado)
    templates/
      spec-template.md       Plantilla de especificación
      task-template.md       Plantilla de checklist de tareas
    SPEC-xxx-nombre/
      spec.md                Requisitos en EARS (RF-xxx)
      task.md                Tareas T-xxx con checkboxes
      assets/                Diagramas y adjuntos
```

## Flujo para crear una spec

1. Copiar `templates/spec-template.md` a `SPEC-xxx-nombre/spec.md` y completar los `RF-xxx` en notación EARS.
2. Cambiar `status` a `in-review` y pedir aprobación explícita al `@auditor-agent` y al Product Owner.
3. Con la spec `approved`, copiar `templates/task-template.md` a `task.md` y desglosar las tareas `T-xxx`.
4. Implementar; cada commit referencia su `T-xxx`.
5. Al cerrar una tarea: marcar `[x]`, agregar fecha y PR, y actualizar la cabecera `Progreso`.
6. Actualizar `Memory.md` (≤ 50 líneas).
7. Ejecutar las validaciones locales antes del commit.

## Comandos (Git Bash en Windows)

```bash
bash scripts/ci/check-memory.sh Memory.md
bash scripts/ci/check-tasks.sh docs/specs
bash scripts/ci/sync-index.sh docs/specs
```

## Activar el hook pre-commit

```bash
git config core.hooksPath .githooks
```

## Reglas

- Sin spec `approved` no se escribe código.
- La spec describe **QUÉ** y **POR QUÉ**; stack, ERD y OpenAPI viven en `docs/architecture/`.
- Todo requisito funcional usa EARS y un ID `RF-xxx`; toda tarea usa `T-xxx` y referencia al menos un `RF`.
- `docs/specs/INDEX.md` no se edita a mano: lo genera `sync-index.sh`.
- `Memory.md` nunca supera 50 líneas; el detalle va a `docs/memory-archive.md`.

# task.md — SPEC-000 Título
> Progreso: 0/0 (0%) · Actualizado: 2026-10-20

Checklist de implementación de la spec. Solo dos estados: `[ ]` pendiente y `[x]` terminada.
Cada tarea referencia al menos un `RF-xxx` de `spec.md` y declara owner y criterio de aceptación.

## Backend
- [ ] T-001 — Descripción de la tarea · RF-001 · @backend-dev-agent · AC: criterio verificable
- [ ] T-002 — Descripción de la tarea · RF-002 · @backend-dev-agent

## Frontend Web
- [ ] T-003 — Descripción de la tarea · RF-001 · @frontend-web-agent

## Mobile Android
- [ ] T-004 — Descripción de la tarea · RF-003 · @mobile-dev-agent

## DevOps
- [ ] T-005 — Descripción de la tarea · RF-004 · @devops-agent

## QA / Auditoría
- [ ] T-006 — Tests de integración · RF-001/RF-002 · @qa-security-agent · ⛔ bloqueada por T-002

## Convenciones
- Una tarea terminada se marca así:
  `- [x] T-001 — ... · RF-001 · @owner · ✅ 2026-10-20 · PR #12`
- Una tarea bloqueada conserva `[ ]` y agrega `⛔ bloqueada por T-xxx`.
- El commit que cierra una tarea la referencia: `feat(warehouse): add bulk inbound (T-001)`.
- La cabecera `Progreso: X/Y (Z%)` la valida `scripts/ci/check-tasks.sh`; no se edita a mano.

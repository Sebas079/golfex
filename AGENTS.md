# AGENTS.md — GoFlex Platform

Punto de entrada para agentes y colaboradores. Define la squad, el flujo SDD
y las lecturas obligatorias antes de tocar el repositorio.

## Lectura obligatoria (en orden)

1. `CONSTITUCION.md` — reglas, estándares y gobernanza.
2. `PLAN.md` — arquitectura, módulos y fases.
3. `docs/engineering-standards.md` — estándares de código, seguridad y DoD.
4. `Memory.md` — decisiones, cambios, errores y pendientes.
5. La spec y el `task.md` de la funcionalidad a implementar.

## Squad de agentes

| Agente | Misión | Alcance de edición | Rama |
|--------|--------|--------------------|------|
| `@architect-agent` | Specs EARS, ERD, OpenAPI y gobernanza | `docs/`, `CONSTITUCION.md`, `PLAN.md`, `AGENTS.md`, `AGENTS_SQUAD.md`, `Memory.md` | `feature/specs` |
| `@backend-dev-agent` | FastAPI, lógica de negocio, ORM, Celery | `backend/`, `migrations/`, `backend/tests/` | `feature/backend` |
| `@frontend-web-agent` | Panel web Next.js, UI/UX y BI | `frontend-web/`, `components/`, `app/` | `feature/frontend` |
| `@mobile-dev-agent` | App Android Kotlin, Room y GPS | `android-app/` | `feature/mobile` |
| `@devops-agent` | VPS, Docker, Nginx, CI/CD y backups | `deploy/`, `docker/`, `.github/workflows/`, `scripts/`, `nginx.conf`, `docker-compose*.yml`, `Dockerfile*` | `feature/devops` |
| `@qa-security-agent` | Tests, SAST/DAST, rendimiento | `tests/`, `e2e/`, `cypress/`, `qa/` | `feature/qa` |
| `@security-agent` | Seguridad de la aplicación: tests de seguridad, SAST/DAST, hardening y aprobación de seguridad para producción | `security/`, `docs/security/`, `docs/audits/security/` | `feature/security` |
| `@auditor-agent` | Gatekeeper de producción (solo lectura) | `docs/audits/` | Aprobación / merge a `main` |

Los archivos de configuración viven en `.opencode/agents/` y los permisos se
aplican con OpenCode. La configuración global está en `opencode.jsonc`.

## Flujo de trabajo

1. **Spec:** el arquitecto redacta o actualiza `docs/specs/SPEC-xxx/spec.md`
   con requisitos EARS (`RF-xxx`) y la deja `in-review`.
2. **Aprobación:** Product Owner + `@auditor-agent` la pasan a `approved`.
3. **Planificación:** se crea `task.md` con tareas `T-xxx` ligadas a `RF-xxx`.
4. **Implementación:** cada agente toma solo sus tareas y su alcance.
5. **Verificación:** lint, tests, cobertura ≥ 80%, OpenAPI/ERD actualizados.
6. **Registro:** `task.md` marcado y `Memory.md` actualizado (≤ 50 líneas).
7. **Seguridad:** `@security-agent` ejecuta pruebas y análisis de seguridad y
   emite veredicto vinculante; con hallazgos CRÍTICO/ALTO el cambio vuelve a
   corrección.
8. **Auditoría:** `@auditor-agent` revisa contra la spec y emite veredicto; no
   autoriza producción sin el veredicto de seguridad favorable.
9. **Merge:** solo con veredicto favorable del auditor y aprobación de
   seguridad del `@security-agent` se integra a `main` y se despliega.

## Reglas innegociables (resumen)

- Sin spec `approved` no hay código.
- Sin `RF-xxx`/`T-xxx` trazables no hay merge.
- Cero secretos en el repositorio.
- Tests verdes y cobertura ≥ 80%.
- Respetar el alcance de edición de cada agente.
- Actualizar `task.md` y `Memory.md` en cada cambio.
- La seguridad es un gate vinculante: `@security-agent` prueba que todo esté
  seguro y da (o rechaza) el OK de seguridad para producción.
- El `@auditor-agent` es el único que autoriza el merge a `main` y el
  despliegue, y no puede autorizar producción sin la aprobación del
  `@security-agent`.

El detalle completo está en `docs/engineering-standards.md`.

## Estado actual

- `SPEC-001` — Recepción y escaneo: **approved**, 15 RF, `task.md` 21/22 (95%); pendiente T-016 (staging).
- `SPEC-006` — Acceso, roles y RBAC: **approved**, 68 RF, `task.md` 0/34 (v1.0.0).
- `SPEC-002` — Clasificación y ubicación: **approved**, 48 RF, `task.md` 0/27 (v1.0.0).
- Equipo: backend 69 tests / 94% cobertura; suite QA `tests/` 75 tests; paridad OpenAPI en CI.
- `docs/specs/INDEX.md` — dashboard de progreso (regenerar con `sync-index`).
- Repositorio Git: `main` con commit base de recuperación, `feature/frontend` (implementación SPEC-001) y `feature/specs` (specs SPEC-002/006).

## Comandos útiles

```bash
bash scripts/ci/check-memory.sh Memory.md
bash scripts/ci/check-tasks.sh docs/specs
bash scripts/ci/sync-index.sh docs/specs
```

## Cómo invocar agentes

- En OpenCode, seleccioná el agente en el menú o mencioná su ID.
- El agente principal (`build`) puede delegar en los subagentes.
- Para una auditoría, invocá explícitamente a `@auditor-agent`.
- Para la aprobación de seguridad previa a producción, invocá explícitamente a
  `@security-agent`.
- Si cambiás `opencode.jsonc` o `.opencode/agents/`, reiniciá OpenCode o abrí
  una sesión nueva para que tome la configuración.

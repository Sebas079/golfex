# task.md — SPEC-001 Recepción y escaneo
> Progreso: 21/22 (95%) · Actualizado: 2026-12-22

Checklist de implementación de SPEC-001. Solo dos estados: `[ ]` pendiente y
`[x]` terminada. Cada tarea referencia al menos un `RF-xxx` de `spec.md`.

## Backend
- [x] T-001 — Parsear el QR y validar `id` y `sender_id`; rechazar códigos inválidos · RF-001/RF-002/RF-012 · @backend-dev-agent · AC: QR válido registra; QR inválido devuelve error descriptivo
- [x] T-002 — Resolver cliente por `sender_id`; si no existe, marcarlo externo y permitir asociación posterior · RF-003/RF-004 · @backend-dev-agent · AC: cliente existente se asocia; inexistente queda externo
- [x] T-003 — Detectar duplicados, solicitar confirmación y conservar historial de ingresos · RF-005/RF-006/RF-007 · @backend-dev-agent · AC: duplicado confirmado crea nuevo ingreso; rechazado no modifica nada
- [x] T-004 — Endpoint de carga manual con búsqueda por nombre/ID y validación de campos obligatorios · RF-008/RF-009/RF-010 · @backend-dev-agent · AC: campos faltantes bloquean el alta; búsqueda devuelve coincidencias
- [x] T-005 — Crear o reutilizar cliente externo por nombre/ID; genérico `EXTERNO` si no hay ID · RF-011 · @backend-dev-agent · AC: cliente externo reutilizable por ID
- [x] T-006 — Registrar usuario, fecha y hora en cada ingreso · RF-013 · @backend-dev-agent · AC: todo ingreso tiene auditoría completa
- [x] T-007 — Almacenar `hash_code` y `security_digit` sin validarlos en recepción · RF-015 · @backend-dev-agent · AC: campos persistidos y disponibles para la entrega
- [x] T-008 — Devolver confirmación con código de paquete y cliente asociado · RF-014 · @backend-dev-agent · AC: la respuesta incluye ambos datos
- [x] T-021 — Normalizar el `field` de errores de validación ante JSON malformado · RF-012 · @backend-dev-agent · AC: `errors[0].field` es `"body"` y no un índice numérico (corrige QA-001) · 2026-12-22 · `validation_handler` + `test_validation_errors.py` (5)
- [x] T-022 — Exponer `/docs` y `/openapi.json` solo en entornos `local`/`dev` · RF-001/RF-014 · @backend-dev-agent · AC: en staging/producción ambas rutas devuelven 404 (corrige QA-002) · 2026-12-22 · `DOCS_ENVS` + `test_docs_env.py` (5)

> Fechas normalizadas a UTC en los schemas (`UtcDatetime`) el 2026-12-05:
> SQLite devuelve `datetime` naive y el navegador lo interpretaba como hora
> local (3 h de desfase). Afecta RF-006 y RF-013.

## Frontend Web
- [x] T-009 — Pantalla web de respaldo: registrar ingresos pegando el contenido del QR, con feedback de éxito, error y código inválido · RF-001/RF-012/RF-014 · @frontend-web-agent · AC: cada resultado muestra mensaje y datos del paquete
- [x] T-010 — Modal de confirmación de duplicado con opciones ingresar/rechazar · RF-005/RF-006/RF-007 · @frontend-web-agent · AC: la decisión del operador se respeta y se muestra el resultado
- [x] T-011 — Formulario de carga manual con búsqueda de cliente y validaciones · RF-008/RF-009/RF-010 · @frontend-web-agent · AC: no se envía con campos obligatorios vacíos
- [x] T-012 — Indicador de cliente externo y asociación manual posterior · RF-011 · @frontend-web-agent · AC: el paquete externo se distingue y permite asociación

> Design system GoFlex aplicado a T-009..T-012 el 2026-12-02
> (`docs/design/DESIGN_SYSTEM.md`): tokens, logo SVG, badges de estado y
> contraste AA.

## Mobile Android
- [x] T-018 — Escanear el QR con la cámara y enviar `id`, `sender_id`, `hash_code` y `security_digit` · RF-001/RF-002/RF-012 · @mobile-dev-agent · AC: QR válido registra; QR inválido muestra el motivo sin escribir · 2026-12-11 · APK debug
- [x] T-019 — Confirmar o rechazar el reingreso de un duplicado desde la app · RF-005/RF-006/RF-007 · @mobile-dev-agent · AC: la decisión se respeta y se muestra el resultado · 2026-12-13 · escaneo real: 409 → confirmar → 200
- [x] T-020 — Mostrar la confirmación con código y cliente, incluido el paquete externo · RF-004/RF-014 · @mobile-dev-agent · AC: el paquete externo se distingue y permite asociación posterior · 2026-12-13 · externo visible en el T612B

> App Android implementada y compilada el 2026-12-07 (`android-app/`): CameraX +
> ML Kit, cliente Retrofit con token cifrado, pantallas de escaneo, duplicado,
> resultado y error, y tests del parser de QR.
> 2026-12-11: T-018 validada en el T612B (Android 14) vía USB reverse; el QR
> `8899001122` se registró con `source=qr` y quedó como paquete externo.
> 2026-12-13: corregido el guard de envío (`canSubmit`) que descartaba en
> silencio la confirmación de duplicado y el reintento; cubierto por
> `ScanSubmitGuardTest`. T-019 validada por Wi-Fi en el T612B: escaneo de
> `8899001133` → 409 con ingreso previo → confirmar → 200 y reingreso
> registrado.
> T-020: el resultado distingue el paquete externo ("Paquete externo, sin
> cliente asociado") en el T612B. Decisión del PO (2026-12-13): la asociación
> posterior de RF-004 se realiza desde la web (T-012, `associate-client`); la
> app solo lo distingue.

## QA / Auditoría
- [x] T-013 — Tests unitarios de parsing, duplicados y cliente externo · RF-001/RF-002/RF-003/RF-005/RF-011 · @qa-security-agent · AC: cobertura ≥ 80% en los módulos afectados · 2026-12-20 · QA `clients.py` 93%, `receptions.py` 90%, `qr.py` 100%
- [x] T-014 — Tests de integración del flujo de escaneo y carga manual · RF-001/RF-008/RF-009/RF-010/RF-014 · @qa-security-agent · AC: flujo completo en verde · 2026-12-20 · `tests/` 71 tests + backend 59
- [x] T-015 — Tests de concurrencia y QR inválido · RF-005/RF-012 · @qa-security-agent · AC: dos escaneos simultáneos no duplican sin confirmación · 2026-12-20 · `tests/test_t015_concurrency.py` (barrera determ.) + `test_rf012_invalid_qr.py` (26)

> QA (2026-12-20): suite negra en `tests/` (75 tests en verde) + backend
> (59 tests, 94.16% global). Matriz RF-001..RF-015, cobertura por módulo,
> hallazgos y evidencia en `qa/spec-001-traceability.md`. Cubiertas las ramas
> de carrera de `app/services/clients.py` (93% con la suite QA; faltan solo
> dos `raise` defensivos). Hallazgos bajos: QA-001 (`field` numérico en JSON
> malformado), QA-002 (docs/OpenAPI expuestos en todo entorno), QA-003
> (concurrencia OK en SQLite; validar en PostgreSQL).
> 2026-12-21: QA-001 y QA-002 se corrigen con T-021 y T-022 (backend).

## DevOps
- [ ] T-016 — Migración de BD para ingresos, duplicados y auditoría · RF-005/RF-013/RF-015 · @devops-agent · AC: migración reversible y aplicada en staging
- [x] T-017 — Validar paridad OpenAPI/spec en CI · RF-001/RF-014 · @devops-agent · AC: el pipeline falla si un endpoint no está en la spec · 2026-12-18 · `check-openapi-parity.py` + job `openapi-parity` (6 ↔ 6)

> T-017 (2026-12-18): `scripts/ci/check-openapi-parity.py` compara las
> operaciones FastAPI contra `docs/architecture/openapi.yaml` (falla por
> endpoint sin documentar o documentado sin implementar) y corre en el job
> `openapi-parity` de `spec-governance.yml`. El contrato tenía 5 descripciones
> que empezaban con backtick sin comillas (YAML no estricto);
> `@architect-agent` las entrecomilló el 2026-12-19 y el script ya no avisa.

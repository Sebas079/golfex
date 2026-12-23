# SPEC-001 — Matriz de trazabilidad y reporte QA

- **Spec:** `docs/specs/SPEC-001-recepcion-y-escaneo/spec.md` (`approved`, v1.0.0)
- **Tareas QA:** T-013, T-014, T-015 (`docs/specs/SPEC-001-recepcion-y-escaneo/task.md`)
- **Rol:** `@qa-security-agent`
- **Fecha:** 2026-12-18 (actualizado 2026-12-20 tras revisión del agente principal)
- **Rama:** `feature/frontend` (sin cambios de rama, sin commit/push)
- **Alcance editado:** `tests/**`, `qa/**` (no se tocó `backend/**`, specs, `task.md` ni `Memory.md`)

## 1. Resumen de ejecución

| Suite | Comando | Resultado |
|-------|---------|-----------|
| Backend (T-013/T-014 base) | `cd E:\goflexApp\backend` → `.\.venv\Scripts\python.exe -m pytest` | **59 passed**, cobertura **94.16%** (umbral 80%) |
| QA negra raíz (nueva) | `cd E:\goflexApp` → `backend\.venv\Scripts\python.exe -m pytest tests -q` | **75 passed** |
| Cobertura solo suite QA | `... -m pytest tests -o addopts="" --cov=app --cov-config=backend/pyproject.toml --cov-report=term -q` | **89%** de `backend/app`; `services/clients.py` **93%** |
| Cobertura combinada (QA + backend) | `COVERAGE_FILE=<tmp>` → QA con `--cov=app` → backend con `--cov-append` | **95.30%** de `backend/app` |
| Lint/format suite QA | `ruff check tests --config backend/pyproject.toml` / `black --check ... tests` | Ruff limpio; Black sin cambios pendientes |

La suite de backend no fue modificada. La suite nueva vive en `tests/` (raíz),
usa `tests/pytest.ini` (`asyncio_mode=auto`, `pythonpath=../backend`) y un
`conftest.py` propio que agrega `backend` a `sys.path` y crea una base SQLite
temporal por test con la app ASGI de `create_app` (mismo patrón que
`backend/tests/conftest.py`, sin importarlo). Sin `sleep`, sin red externa, sin
secretos reales (JWT ficticio solo de test).

## 2. Matriz RF-001..RF-015 → tests

Leyenda: **C** = cubierto y ejecutado en esta pasada; **C-REF** = cubierto por
tests existentes de otro módulo (referenciados, no re-ejecutados en esta
pasada); **P** = cobertura parcial; **H** = hueco.

| RF | Requisito (resumen) | Tests existentes (backend / web / mobile) | Tests QA nuevos (`tests/`) | Estado |
|----|---------------------|-------------------------------------------|----------------------------|--------|
| RF-001 | Escaneo válido registra paquete y muestra código, cliente y fecha/hora | `backend/tests/integration/test_receptions_api.py::test_scan_returns_package_and_client`, `::test_scan_timestamps_are_utc`; `backend/tests/unit/test_duplicates.py::test_first_scan_creates_package_and_audited_reception`; web `frontend-web/components/reception/scan-form.test.tsx` | `test_rf004_rf011_clients.py::test_scan_with_known_sender_associates_regular_client`; `test_rf012_invalid_qr.py::test_rejected_qr_does_not_block_a_later_valid_scan`; `test_rf006_rf013_confirmed_duplicate.py::test_confirmed_duplicate_creates_new_reception_and_keeps_history` | **C** |
| RF-002 | Obtener `id` y `sender_id` del QR | `test_qr.py::test_parse_valid_qr_returns_all_fields`, `::test_parse_qr_without_sender_marks_external_source_data`; `test_receptions_api.py::test_scan_returns_package_and_client`; mobile `QrParserTest.kt` | `test_rf004_rf011_clients.py::test_scan_with_known_sender_associates_regular_client` (asserta `ml_id`/`tracking_code` del QR); `test_rf015_qr_fields_storage.py::test_qr_fields_are_stored_verbatim_without_validation` | **C** |
| RF-003 | Asociar paquete al cliente del `sender_id` | `test_receptions_api.py::test_scan_returns_package_and_client`; `test_duplicates.py::test_scan_associates_known_sender`; `test_clients.py::test_resolve_known_sender` | `test_rf004_rf011_clients.py::test_scan_with_known_sender_associates_regular_client` | **C** |
| RF-004 | `sender_id` desconocido/ausente → externo; asociación manual posterior | `test_receptions_api.py::test_scan_with_unknown_sender_is_external`; `test_duplicates.py::test_scan_with_unknown_sender_leaves_package_unassociated`; `test_clients.py::test_unknown_sender_stays_external`; `test_packages_api.py::test_associate_existing_client`, `::test_associate_external_client_by_id`, `::test_associate_without_external_id_uses_generic`; web `associate-dialog.test.tsx` | `test_rf004_rf011_clients.py::test_scan_with_unknown_sender_is_external_without_client`, `::test_scan_without_sender_is_external`; `test_rf005_rf007_duplicates.py::test_rejecting_duplicate_does_not_modify_existing_record` (cliente regular intacto); `test_t013_client_race_fallbacks.py` (carrera de creación de externo/genérico) | **C** (asociación posterior cubierta por backend existente) |
| RF-005 | Duplicado: advertencia y confirmación explícita | `test_duplicates.py::test_duplicate_warns_without_writing`; `test_receptions_api.py::test_duplicate_requires_confirmation_and_keeps_history`, `::test_duplicate_message_uses_utc_iso_timestamp`; `test_packages_api.py::test_db_rejects_two_original_receptions`, `::test_scan_translates_race_to_duplicate_conflict`, `::test_scan_translates_package_creation_race`; mobile `ScanSubmitGuardTest.kt` | `test_rf005_rf007_duplicates.py` (3 tests); `test_t015_concurrency.py` (4 tests, incluida barrera determinista) | **C** |
| RF-006 | Duplicado confirmado: nuevo ingreso conservando historial | `test_duplicates.py::test_confirmed_duplicate_creates_new_reception_and_keeps_history`; `test_receptions_api.py::test_duplicate_requires_confirmation_and_keeps_history`; `test_packages_api.py::test_package_detail_includes_history`; `test_receptions_api.py::test_scan_timestamps_are_utc` | `test_rf006_rf013_confirmed_duplicate.py::test_confirmed_duplicate_creates_new_reception_and_keeps_history`, `::test_history_keeps_first_reception_unchanged_after_confirmation`, `::test_confirmed_duplicate_timestamps_are_utc_with_z_suffix`; `test_rf005_rf007_duplicates.py::test_warning_identifies_latest_reception_after_history_grows`; `test_rf015_qr_fields_storage.py::test_confirmed_duplicate_updates_stored_qr_fields` | **C** |
| RF-007 | Rechazo del duplicado no modifica el registro existente | `test_duplicates.py::test_duplicate_warns_without_writing` (no crece el historial) | `test_rf005_rf007_duplicates.py::test_rejecting_duplicate_does_not_modify_existing_record` (sin cambios en paquete, `hash_code`, `security_digit`, `client_id`, `updated_at` ni historial; 2 rechazos con datos distintos) | **C** |
| RF-008 | QR ilegible/sin QR → ofrecer carga manual | `test_receptions_api.py` (flujo `/receptions/manual`: `test_manual_creates_and_reuses_external_client`, `::test_manual_without_client_id_uses_generic`, `::test_manual_missing_required_field_is_rejected`, `::test_manual_duplicate_tracking_code_is_conflict`); web `scan-form.test.tsx`, `manual-form.test.tsx` | `test_rf010_manual_validation.py::test_manual_with_only_required_fields_succeeds`, `::test_manual_with_all_optional_fields_persists_them`; `test_rf012_invalid_qr.py::test_rejected_qr_does_not_block_a_later_valid_scan` (un QR inválido no bloquea un escaneo válido posterior) | **C** (oferta en UI cubierta por tests web existentes, no re-ejecutados) |
| RF-009 | Buscar cliente por nombre y por ID en carga manual | `test_clients.py::test_search_clients_by_name_and_external_id`; `test_packages_api.py::test_clients_search_endpoint`; web `client-search.test.tsx` | `test_rf004_rf011_clients.py::test_client_search_by_name_and_external_id` (por nombre, por `external_id`, vacío), `::test_client_search_requires_authentication` | **C** |
| RF-010 | Carga manual: obligatorios y opcionales | `test_receptions_api.py::test_manual_missing_required_field_is_rejected`; `test_clients.py::test_external_client_is_reused_by_external_id`; web `manual-form.test.tsx` | `test_rf010_manual_validation.py` (22 tests: falta de cada campo obligatorio, blancos/oversize, opcionales inválidos, solo obligatorios, todos los opcionales, campo desconocido, auth) | **C** |
| RF-011 | Cliente externo reutilizable por ID; genérico `EXTERNO` sin ID | `test_clients.py::test_external_client_is_reused_by_external_id`, `::test_generic_client_is_singleton`; `test_receptions_api.py::test_manual_creates_and_reuses_external_client`, `::test_manual_without_client_id_uses_generic` | `test_rf004_rf011_clients.py::test_manual_reuses_external_client_by_external_id`, `::test_two_external_ids_create_two_clients`, `::test_manual_without_client_id_uses_generic_externo`, `::test_generic_externo_is_singleton_across_manual_receptions`, `::test_generic_and_external_are_distinct_clients`; `test_t013_client_race_fallbacks.py` (fallback por `IntegrityError` al externo/genérico ya creado) | **C** |
| RF-012 | Código inválido: rechazo con motivo, sin escribir | `test_qr.py` (8 unitarios: `test_blank_id_is_rejected_by_schema`, `test_id_without_alphanumeric_is_invalid_qr`, `test_control_characters_*`, `test_extra_fields_are_rejected`); `test_receptions_api.py::test_invalid_qr_returns_422_without_writing`, `::test_missing_body_field_returns_validation_error`; mobile `QrParserTest.kt`, `ScanSubmitGuardTest.kt` | `test_rf012_invalid_qr.py` (26 tests: id ausente/vacío/blancos/tipos incorrectos, campos con tipo incorrecto, sin alfanuméricos, caracteres de control, JSON roto/array/string/null/vacío, sin escrituras, sin fuga de `hash_code`/`security_digit`, sin traza de stack) | **C** (ver hallazgo QA-001) |
| RF-013 | Registrar fecha, hora y usuario en cada ingreso | `test_duplicates.py::test_first_scan_creates_package_and_audited_reception`; `test_receptions_api.py::test_scan_timestamps_are_utc`; `test_packages_api.py::test_package_detail_includes_history` | `test_rf006_rf013_confirmed_duplicate.py::test_each_reception_records_operator_and_occurred_at`, `::test_confirmed_duplicate_timestamps_are_utc_with_z_suffix`; `test_rf015_qr_fields_storage.py::test_qr_fields_are_stored_verbatim_without_validation`; `test_rf010_manual_validation.py::test_manual_with_only_required_fields_succeeds` | **C** |
| RF-014 | Confirmación visible con código de paquete y cliente asociado | `test_receptions_api.py::test_scan_returns_package_and_client`, `::test_manual_creates_and_reuses_external_client`; web `scan-form.test.tsx`, `package-list.test.tsx`; mobile T-019/T-020 (manual) | `test_rf006_rf013_confirmed_duplicate.py::test_confirmed_duplicate_creates_new_reception_and_keeps_history` (código, cliente, `Location`, `registered_by`); `test_rf010_manual_validation.py::test_manual_with_only_required_fields_succeeds`; `test_rf004_rf011_clients.py::test_scan_with_known_sender_associates_regular_client` | **C** |
| RF-015 | Almacenar `hash_code` y `security_digit` sin validarlos | `test_duplicates.py::test_first_scan_creates_package_and_audited_reception` (unitario, asserta persistidos); `test_packages_api.py` (no expone estos campos en el detalle) | `test_rf015_qr_fields_storage.py` (3 tests: valores arbitrarios se guardan tal cual, campos opcionales, duplicado confirmado actualiza valores conservando historial); `test_rf005_rf007_duplicates.py::test_rejecting_duplicate_does_not_modify_existing_record` | **C** (antes: cobertura parcial solo unitaria) |

**Resultado:** RF-001..RF-015 con al menos un test en verde. No quedan RF sin
cobertura. RF-008/009 tienen su faceta UI en tests web existentes no
re-ejecutados en esta pasada.

### Cobertura por módulo (T-013: "cobertura ≥ 80% en los módulos afectados")

Medida con dos configuraciones: suite QA sola (`tests/`, comando de §1 con
`--cov=app --cov-config=backend/pyproject.toml`) y suite backend sola
(`cd backend && pytest`, config de `backend/pyproject.toml`).

| Módulo afectado | Backend solo | QA solo | Combinada | Líneas faltantes (QA) |
|-----------------|--------------|---------|-----------|------------------------|
| `app/services/clients.py` (RF-004/RF-011/RF-009) | 77% (antes de esta ronda) | **93%** | **93%** | 44, 64 |
| `app/services/receptions.py` (RF-001..RF-008, RF-012..RF-015) | 92% | **90%** | 92% | 60, 85-86, 101-102, 130, 157 |
| `app/services/qr.py` (RF-002/RF-012) | 100% | **100%** | 100% | — |
| `app/schemas/reception.py` | 100% | **100%** | 100% | — |
| `app/schemas/package.py` | 100% | **100%** | 100% | — |
| `app/schemas/client.py` | 100% | **100%** | 100% | — |
| `app/api/v1/receptions.py` | 100% | **100%** | 100% | — |
| `app/api/v1/clients.py` | 100% | **100%** | 100% | — |
| `app/api/v1/packages.py` | 100% | 94% | 100% | 60 (asociación posterior, T-012) |

Notas:
- `services/clients.py` estaba en 77% con la suite backend sola: faltaban las
  ramas `except IntegrityError` de `get_or_create_external_client` (L40-45) y
  `get_or_create_generic_client` (L61-65). Se cubrieron con
  `tests/test_t013_client_race_fallbacks.py` (ver §3) y además `search_clients`
  (L84-86) con la búsqueda de RF-009. Queda en **93%**; las líneas 44 y 64 son
  el `raise` defensivo cuando, tras el `IntegrityError`, la relectura tampoco
  encuentra la fila ganadora (guard inalcanzable en operación normal).
- `services/packages.py` no es módulo de T-013 (flujo de asociación posterior,
  T-012): QA solo 43%, backend 96%, combinada 96%.
- Cobertura global: backend sola 94.16%, QA sola 89%, combinada **95.30%**.
  Todos los módulos afectados quedan ≥ 90% en la cobertura combinada.

### Tareas QA → evidencia

| Tarea | Criterio de aceptación | Evidencia |
|-------|------------------------|-----------|
| T-013 | Unitarios de parsing, duplicados y cliente externo; cobertura ≥ 80% en los módulos afectados | `backend/tests/unit/test_qr.py`, `test_duplicates.py`, `test_clients.py` (18 tests) + cobertura backend **94.16%**; QA: `test_rf012_invalid_qr.py`, `test_rf005_rf007_duplicates.py`, `test_rf004_rf011_clients.py`, `test_rf015_qr_fields_storage.py`, `test_t013_client_race_fallbacks.py`; cobertura por módulo en la tabla anterior (`services/clients.py` **93%**, `services/receptions.py` **90-92%**, `services/qr.py` **100%**) |
| T-014 | Integración del flujo de escaneo y carga manual en verde | `backend/tests/integration/test_receptions_api.py`, `test_packages_api.py` (29 tests) + QA: `test_rf006_rf013_confirmed_duplicate.py`, `test_rf010_manual_validation.py`, `test_rf004_rf011_clients.py::test_manual_*`, `test_rf012_invalid_qr.py::test_rejected_qr_does_not_block_a_later_valid_scan` |
| T-015 | Concurrencia y QR inválido; dos escaneos simultáneos no duplican sin confirmación | `tests/test_t015_concurrency.py` (4 tests; 1 con barrera determinista que fuerza la lectura concurrente) + `tests/test_rf012_invalid_qr.py` (26 tests) |

## 3. Detalle de la suite QA (`tests/`)

- `tests/pytest.ini` — `asyncio_mode=auto`, `pythonpath=../backend`, `testpaths=.`.
- `tests/conftest.py` — `QaContext` (cliente ASGI, settings, factory, operador);
  helpers `counts()`, `receptions_for_tracking()`, `client_factory`; JWT
  ficticio de test; SQLite temporal por test.
- `tests/test_rf012_invalid_qr.py` — 26 tests (RF-012).
- `tests/test_rf005_rf007_duplicates.py` — 3 tests (RF-005/RF-007).
- `tests/test_rf006_rf013_confirmed_duplicate.py` — 5 tests (RF-006/RF-013).
- `tests/test_rf004_rf011_clients.py` — 10 tests (RF-002/RF-003/RF-004/RF-009/RF-011), incluida la búsqueda de clientes.
- `tests/test_rf010_manual_validation.py` — 22 tests (RF-010/RF-014).
- `tests/test_rf015_qr_fields_storage.py` — 3 tests (RF-015).
- `tests/test_t013_client_race_fallbacks.py` — 2 tests (T-013/RF-004/RF-011):
  `test_external_client_insert_race_falls_back_to_existing_client` y
  `test_generic_client_insert_race_falls_back_to_existing_generic`. Simulan la
  lectura obsoleta con un espía de test sobre `ClientRepository.get_by_external_id`
  / `get_generic` (primera lectura devuelve `None` aunque la fila competidora ya
  exista en la base); el insert choca con el índice único parcial, el servicio
  revierte el savepoint y devuelve el cliente ganador. Verifican 201 sin 500,
  sin duplicados (`clients == 1`) y sesión reutilizable.
- `tests/test_t015_concurrency.py` — 4 tests (T-015/RF-005): `asyncio.gather`
  con dos `UnitOfWork`/sesiones independientes a nivel servicio, `asyncio.gather`
  a nivel HTTP (201 + 409), snapshot de invariantes y variante con
  `asyncio.Barrier(2)` que asegura que ambos escaneos leen "paquete
  inexistente" antes de que ninguno escriba (espía solo de test; no altera
  producción).

## 4. Hallazgos de seguridad y calidad

### QA-001 · Severidad Baja · Contrato de error con JSON malformado
- **Qué:** ante un cuerpo JSON malformado, el 422 `validation_error` trae
  `errors[0].field` con un índice numérico (posición del error de parseo, p. ej.
  `"19"`) en lugar de `"body"`.
- **Evidencia:** `tests/test_rf012_invalid_qr.py::test_malformed_body_is_rejected_without_writing`:
  `raw_body="no es json"` → `{'field': '19', 'message': 'JSON decode error'}`);
  mismo patrón con `{` y `{"id": "4212345678",}`.
- **Causa:** `backend/app/main.py::validation_handler` (L131-141) descarta
  `body/query/path/header` de `loc` y une el resto; para errores de parseo JSON
  queda el índice numérico.
- **Impacto:** bajo; el rechazo es 4xx correcto, `detail` es descriptivo
  ("El cuerpo de la peticion no es valido.") y el motivo (`JSON decode error`)
  está presente. Solo la clave `field` es poco descriptiva.
- **Recomendación (aplicada en T-021, 2026-12-22):** mapear a `"body"` cuando
  `loc` contenga componentes no textuales (`test_validation_errors.py`, 5 tests).

### QA-002 · Severidad Baja · Swagger/OpenAPI habilitados en todo entorno
- **Qué:** `create_app` define `docs_url="/api/v1/docs"` y
  `openapi_url="/api/v1/openapi.json"` sin condicionar por `env`
  (`backend/app/main.py` L100-102). En staging/producción queda expuesto el
  contrato completo y la UI interactiva sin autenticación de la app.
- **Evidencia:** inspección de `backend/app/main.py`; el resto de la API sí
  exige Bearer (`test_receptions_api.py::test_scan_requires_authentication`,
  `::test_invalid_token_is_rejected`, `::test_inactive_user_is_forbidden`).
- **Recomendación (aplicada en T-022, 2026-12-22):** habilitar docs solo en
  `local|dev` (`DOCS_ENVS`); en staging/producción ambas rutas dan 404
  (`test_docs_env.py`, 5 tests).

### QA-003 · Informativo · Concurrencia T-015 verificada sin defecto (SQLite)
- **Escenario:** dos escaneos simultáneos del mismo QR nuevo, `asyncio.gather`
  con dos UoW/sesiones independientes; variante con `asyncio.Barrier(2)` que
  garantiza que ambos leen "paquete inexistente" antes de cualquier escritura.
- **Resultado:** en todas las corridas se persistió **1 paquete y 1 ingreso**
  (`duplicate_confirmed=false`); el ganador obtuvo `created` y el perdedor
  `409 duplicate_package` con `requires_confirmation=true` y
  `previous_reception.id` igual al ingreso ganador. No se reprodujo duplicado
  ni 500. Evidencia: los 4 tests de `tests/test_t015_concurrency.py` en verde
  (incluida la variante con barrera) y una sonda temporal con barrera sobre
  QR nuevo que dio `created + duplicate_package` en 5/5 iteraciones.
- **Mecanismo observado:** el perdedor choca con los índices únicos
  (`uq_packages_tracking_code`/`uq_packages_ml_id` y, en el caso de paquete
  preexistente sin ingresos, `uq_receptions_first_per_package`), el savepoint
  se revierte y la relectura (`latest_for_package` / `get_by_tracking_or_ml`)
  ve la fila ya confirmada por el ganador; el servicio traduce el conflicto a
  `DuplicateReception` (409).
- **Riesgo residual:** la relectura tras `IntegrityError` asume aislamiento
  `READ COMMITTED` (PostgreSQL por defecto); bajo `REPEATABLE READ` la
  relectura no vería la fila del ganador y se propagaría el `IntegrityError`
  (500). SQLite local no reproduce el aislamiento de PostgreSQL.
  **Acción sugerida (DevOps/CI, no aplicada):** ejecutar `tests/` contra
  PostgreSQL en el pipeline (T-016/T-017) y fijar/verificar
  `default_transaction_isolation = read committed`.

### QA-004 · Informativo · Cabeceras de seguridad incompletas a nivel app
- **Qué:** la app emite `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: no-referrer` y `X-Correlation-Id`
  (`backend/app/main.py` L110-117; verificado por
  `backend/tests/integration/test_receptions_api.py::test_correlation_id_is_echoed`
  y por los tests QA que assertan `content-type` problem+json y
  `X-Correlation-Id`). No emite `CSP`, `HSTS`, `X-Frame-Options` ni
  `Permissions-Policy`.
- **Contexto:** no existen aún `deploy/` ni `nginx.conf` (T-016/T-017
  pendientes); los estándares (§4.1) esperan esas cabeceras en el borde.
- **Recomendación:** incluirlas en Nginx/TLS de T-016/T-017 y validar con DAST.
  Sin acción en código de producción por parte de QA.

### QA-005 · Informativo · Datos del QR en mensajes de error
- **Qué:** los errores `invalid_qr` y `validation_error` no exponen valores del
  QR (verificado con centinelas `hash_code`/`security_digit` en
  `tests/test_rf012_invalid_qr.py`; tampoco hay stack traces).
- **Observación:** el 409 de duplicado incluye el código de tracking en
  `detail` ("El paquete 4212345678 ya tiene un ingreso registrado…"), requerido
  para la advertencia (RF-005/RF-014) y visible también en la confirmación.
  Confirmar que el NFR "datos del QR no expuestos en mensajes de error" se
  interpreta como no exponer `hash_code`, `security_digit` ni el payload crudo
  (hoy no se exponen).
- **Rate limiting / bloqueo por intentos:** no existe en la app; está previsto
  en Nginx (T-016/T-017). El login con usuario/contraseña y su bloqueo por
  intentos pertenecen a SPEC-006.

### QA-006 · Informativo · Brecha de cobertura en `services/clients.py` cerrada (revisión)
- **Origen:** revisión del agente principal sobre la entrega QA: el AC de T-013
  exige cobertura ≥ 80% en los módulos afectados y
  `app/services/clients.py` estaba en 77% con la suite backend sola (ramas
  `except IntegrityError` de L40-45 y L61-65 sin cubrir). El reporte inicial
  solo citó el 94.16% global sin señalar el módulo.
- **Acción QA (sin tocar `backend/`):** `tests/test_t013_client_race_fallbacks.py`
  (2 tests deterministas con espía de lectura obsoleta) cubre ambas ramas, y
  `tests/test_rf004_rf011_clients.py` suma 2 tests de búsqueda (RF-009) que
  cubren `search_clients` (L84-86).
- **Resultado:** `app/services/clients.py` **93%** con la suite QA y en la
  cobertura combinada; módulos afectados de T-013 todos ≥ 90% (tabla en §2).
  Único resto: L44/L64 (`raise` defensivo si la relectura tras el conflicto
  tampoco encuentra la fila ganadora).
- **Recomendación:** el pipeline CI debe ejecutar ambas suites y combinar
  cobertura (o migrar estos tests a `backend/tests/` cuando el
  `@backend-dev-agent` tenga ventana) para validar el umbral por módulo en un
  solo job.

## 5. Riesgos residuales y pendientes

1. Validar T-015 contra PostgreSQL real en staging (hoy solo SQLite local). El
   test con barrera queda en la suite para repetirlo en CI con PostgreSQL.
2. T-016/T-017 (DevOps): migración en staging, paridad OpenAPI y cabeceras de
   seguridad en Nginx.
3. Tests de frontend web y mobile referenciados en la matriz no fueron
   re-ejecutados en esta pasada (fuera del comando QA ejecutado).
4. No se ejecutó SAST/DAST ni escaneo de dependencias en esta pasada (no hay
   pipeline local configurado en esta rama); se recomienda en CI.
5. La cobertura por módulo de T-013 se verificó con la suite QA (y combinada);
   la suite backend sola sigue midiendo `services/clients.py` en 77% hasta que
   CI combine ambas suites o se integren los tests al backend.

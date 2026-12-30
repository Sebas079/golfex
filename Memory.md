# Memory.md — GoFlex Platform
> Bitácora operativa SDD · Máx. 50 líneas · Lo obsoleto se resume o se elimina
> Actualizado: 2026-12-29 · Fase: 1 · v21

## 1. Decisiones importantes (máx. 10)
- [2026-10-20] SDD estricto: sin spec aprobada no hay código; `Memory.md` obligatorio en cada PR (≤ 50 líneas). Ref: CONSTITUCION §1.
- [2026-10-20] Specs en `docs/specs/SPEC-NNN-nombre/` (`spec.md` + `task.md` + `assets/`) con EARS `RF-xxx`; tareas `T-xxx` con checkboxes y progreso validado por CI, dashboard en `INDEX.md`; ciclo: draft → in-review → approved → in-progress → implemented → superseded.
- [2026-10-20] Docs y specs en español; código, identificadores, commits y OpenAPI en inglés.
- [2026-10-21] SPEC-001 aprobada: recepción online, duplicados con confirmación, externos reutilizables, hash/security_digit solo almacenados.
- [2026-10-21] Squad configurada en `.opencode/agents/` (8 roles) con permisos por ruta; `opencode.jsonc` aplica la política global de seguridad. [2026-12-25] Nuevo `@security-agent`: responsable de seguridad, tests SAST/DAST/OWASP y veredicto vinculante para producción; `@auditor-agent` requiere su OK.
- [2026-10-31] MVP definido: cadena completa hasta PoD, ruteo manual, offline online-first, ML solo lectura y Maps por intents. Ref: `docs/MVP.md`.
- [2026-11-07] Backend local sobre SQLite; PostgreSQL 16 se valida en CI. Auth JWT provisional hasta SPEC-006.
- [2026-11-08] El escaneo de QR se hará desde la app Android; la web queda como respaldo (pegar/cargar). Tareas T-018..T-020.
- [2026-12-02] Identidad GoFlex obligatoria vía `docs/design/DESIGN_SYSTEM.md`: tokens, logo, estados y contraste AA.
- [2026-12-11] Pruebas locales con token simple `1234` (`GOFLEX_DEV_ACCESS_TOKEN`, solo `local/dev`); el login con usuario y contraseña llega en SPEC-006.

## 2. Cambios realizados (máx. 15)
- [2026-10-20] Renombrados documentos canónicos, enmendadas `CONSTITUCION.md` (Memory, DoD, EARS, idioma) y `PLAN.md`, y creados `Memory.md` y `docs/memory-archive.md`.
- [2026-10-20] Creados `docs/specs/INDEX.md`, plantillas y scripts CI (`check-memory`, `check-tasks`, `sync-index`) con sus pruebas; plantilla y skill `spec-generator` alineadas a rutas y convenciones.
- [2026-10-21] Aprobada `SPEC-001` Recepción y escaneo (15 RF) y creado su `task.md` (17 tareas).
- [2026-10-21] Creados `AGENTS.md`, `docs/engineering-standards.md`, `opencode.jsonc` y 7 agentes; alineados `PLAN.md` y `AGENTS_SQUAD.md`.
- [2026-10-31] Creado `docs/MVP.md`: alcance, SPEC-002..007, métricas, piloto y timebox de 8 semanas.
- [2026-11-07] Backend SPEC-001 (T-001..T-008): 45 tests, cobertura 94%, migración 0001 reversible.
- [2026-11-08] Frontend SPEC-001 (T-009..T-012): scaffold Next 14, BFF con token server-side, contrato Zod, escaneo, carga manual, paquetes y 96 tests.
- [2026-12-02] Design system aplicado: logo SVG en `/Brand`, tokens en Tailwind, header con estado activo, badges de estado y copy con acentos.
- [2026-12-05] Backend: fechas normalizadas a UTC en los schemas (`UtcDatetime`), ruff limpio y 47 tests en verde.
- [2026-12-07] App Android MVP (`android-app/`): CameraX + ML Kit, Retrofit, token cifrado y parser testeado; APK debug generado.
- [2026-12-08] Contrato de escaneo validado por LAN (201, 409 con `previous_reception`, 200 confirmado) y 3 QR de prueba fuera del repo; commit `e60a078`.
- [2026-12-11] Backend acepta token de desarrollo (comparación en tiempo constante, se ignora fuera de local/dev): 59 tests y 94% cobertura; web y app usan `1234`.
- [2026-12-11] Escaneo real desde el T612B (Android 14) por USB: paquete externo `8899001122` registrado con `source=qr`; T-018 cerrada.
- [2026-12-20] Android T-019/T-020 en T612B; T-017 paridad OpenAPI + YAML estricto, INDEX; QA 75 tests, `clients.py` 93%. [2026-12-22] T-021/T-022 (QA-001/002): `field="body"` y docs/OpenAPI solo en `local|dev`; backend 69 tests / 94.04%; SPEC-001 21/22.
- [2026-12-23] SPEC-006 (68 RF, 34 tareas) y SPEC-002 (48 RF, 27 tareas) aprobadas (v1.0.0) en `feature/specs` tras auditoría; `INDEX` regenerado; base fusionada con `feature/frontend`. [2026-12-25] ERD/OpenAPI v2.0.0 derivados (33 ops SPEC-006/002 con `x-pending: true`); paridad (T-017) tolera pendientes y avisa si ya están implementadas. SPEC-006 T-001..T-007 (auth, refresh, RBAC, bloqueo, contraseña) implementadas: backend 179 tests/95.34%, QA 75 tests verdes; 6 ops de auth activas en OpenAPI. [2026-12-25] SPEC-006 T-008..T-010 implementadas (gestión de usuarios por `admin`, CLI `app.cli.init_admin` con `GOFLEX_PLATFORM_ADMIN_TOKEN`, reset con temporal y cambio obligatorio): backend 197 tests/95.86% cobertura, ruff/black/paridad OK, QA 75 tests; sin migración (modelo ya cubría SPEC-006); 7 ops de usuarios activas en OpenAPI (19 activas / 20 pendientes). [2026-12-26] SPEC-006 T-011..T-014 implementadas (cookie httpOnly/Secure/Strict y CSRF en todo cambio de estado con cookie; CORS allowlist `GOFLEX_CORS_ALLOWED_ORIGINS` con 403 fuera de allowlist; token dev solo `local`/`dev`, rol efectivo operador sin admin y sin emitir sesiones; eventos de seguridad completos sin datos sensibles incluido refresh rechazado; rate limit login 30/min/IP en memoria por proceso, pendiente Redis para multi-worker): backend 226 tests/96.12%, ruff/black/paridad OK, QA 75 tests; sin migracion. [2026-12-27] Security review backend APROBADO CON OBSERVACIONES (sin CRIT/ALTO); fixes: rate limit acotado+proxy confiable, lock ultimo admin, no-store, JWT 256 bits, 404/405 RFC 7807, redaccion logs, CLI token stdin: backend 270 tests/95.72%. [2026-12-28] SPEC-006 web T-015..T-017 (login httpOnly, refresh/logout, CSRF): frontend 205 tests, typecheck/lint OK. Android T-021..T-024 (login, Keystore, refresh 30d, cambio/must-change, 403): 77 tests + assembleDebug OK. DevOps T-026/T-027 (Nginx TLS/cabeceras, compose, CI con bandit/pip-audit/gitleaks) y scripts backup/migrate/rollback; SPEC-006 23/34. Web T-018..T-020 (cambio obligatorio, admin usuarios, control por rol): frontend 222 tests, typecheck/lint OK; SPEC-006 26/34. [2026-12-29] Prueba local T612B + panel: login Android `operador1` por `adb reverse` OK; login web admin→`/users` y operador→`/scan`; fix `homePathForRole` y `Missing ActionQueueContext` al arrancar Next con casing canónico `E:\GoflexApp\frontend-web`. Pendiente: T-025 contra PostgreSQL real, QA T-028..T-034 y re-verificación de seguridad.

## 3. Errores y aprendizajes (máx. 10)
- [2026-10-20] ❌ No existía `/docs/specs` aunque la Constitución la exigía → ✅ Crear la estructura en Fase 0.
- [2026-10-20] ❌ El primer template mezclaba stack y API dentro de la spec → ✅ La spec es QUÉ/POR QUÉ; lo técnico va aparte.
- [2026-10-20] ❌ Nombres de archivo con sufijo de exportación → ✅ Usar nombres canónicos sin sufijos.
- [2026-10-21] ❌ Los permisos de OpenCode se combinan con la política base y el orden importa → ✅ Denegar por defecto y habilitar solo el alcance de cada rol.
- [2026-11-07] ❌ Coverage perdía líneas tras cada `await` de SQLAlchemy → ✅ `concurrency = ["greenlet", "thread"]`.
- [2026-11-09] ❌ `assembleDebug` falló por lock del file hash cache (daemon de Android Studio) → ✅ `gradlew --stop`, caches calientes y reintentar.
- [2026-12-02] ❌ Next dev fallaba con `Missing ActionQueueContext` por mezclar casing `E:\GoflexApp` / `E:\goflexApp` → ✅ arrancar con la ruta canónica.
- [2026-12-02] ❌ SQLite descarta `tzinfo` y las fechas se mostraban 3 h corridas → ✅ `UtcDatetime` serializa en UTC (`Z`).
- [2026-12-11] ❌ El teléfono estaba con datos móviles y no alcanzaba la LAN (timeout) → ✅ `adb reverse tcp:8000 tcp:8000` por USB; por Wi-Fi el backend debe escuchar en `0.0.0.0` (`--host 127.0.0.1` no es alcanzable).
- [2026-12-13] ❌ `submit()` solo aceptaba estado `Ready`, así que confirmar un duplicado o reintentar un error no hacía nada → ✅ Guard `canSubmit` con test de regresión.

## 4. Riesgos y pendientes (máx. 8)
- El cronograma de 10 semanas es agresivo para 4 módulos + mobile + BI.
- `packages.status` solo admite `received` (la UI lo muestra como `in_warehouse`); SPEC-002 agrega `classified` y los estados de despacho/entrega quedan para SPEC-003/004.
- `next@14.2.15` mantiene una vulnerabilidad conocida; el registro previo de 14.2.35 no se sostuvo tras la recuperación.
- T-016 pendiente (staging: migración 0001 + cabeceras Nginx); revalidar concurrencia (T-015) contra PostgreSQL real.

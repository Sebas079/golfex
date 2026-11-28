# Memory.md — GoFlex Platform
> Bitácora operativa SDD · Máx. 50 líneas · Lo obsoleto se resume o se elimina
> Actualizado: 2026-11-28 · Fase: 1 · v11

## 1. Decisiones importantes (máx. 10)
- [2026-10-20] SDD estricto: sin spec aprobada no hay código; `Memory.md` obligatorio en cada PR (≤ 50 líneas). Ref: CONSTITUCION §1.
- [2026-10-20] Specs en `docs/specs/SPEC-NNN-nombre/` (`spec.md` + `task.md` + `assets/`) con plantilla del skill `spec-generator` y requisitos EARS `RF-xxx`.
- [2026-10-20] La spec describe QUÉ y POR QUÉ; stack, ERD y OpenAPI viven en `docs/architecture/`.
- [2026-10-20] Tareas `T-xxx` con checkboxes y progreso validado por CI; dashboard en `INDEX.md`; ciclo: draft → in-review → approved → in-progress → implemented → superseded.
- [2026-10-20] Docs y specs en español; código, identificadores, commits y OpenAPI en inglés.
- [2026-10-21] SPEC-001 aprobada: recepción online, duplicados con confirmación, externos reutilizables, hash/security_digit solo almacenados.
- [2026-10-21] Squad configurada en `.opencode/agents/` (7 roles) con permisos por ruta; `opencode.jsonc` aplica la política global de seguridad.
- [2026-10-31] MVP definido: cadena completa hasta PoD, ruteo manual, offline online-first, ML solo lectura y Maps por intents. Ref: `docs/MVP.md`.
- [2026-11-07] Backend local sobre SQLite; PostgreSQL 16 se valida en CI. Auth JWT provisional hasta SPEC-006.
- [2026-11-08] El escaneo de QR se hará desde la app Android; la web queda como respaldo (pegar/cargar). Tareas T-018..T-020.

## 2. Cambios realizados (máx. 15)
- [2026-10-21] Aprobada `SPEC-001` Recepción y escaneo (15 RF) y creado su `task.md` (20 tareas).
- [2026-10-21] Creados `AGENTS.md`, `docs/engineering-standards.md`, `opencode.jsonc` y 7 agentes; alineados `PLAN.md` y `AGENTS_SQUAD.md`.
- [2026-10-31] Creado `docs/MVP.md`: alcance, SPEC-002..007, métricas, piloto y timebox de 8 semanas.
- [2026-11-07] Backend SPEC-001 (T-001..T-008): 45 tests, cobertura 94%, migración 0001 reversible.
- [2026-11-08] Frontend SPEC-001: scaffold Next 14, BFF con token server-side, contrato Zod y 47 tests (92% cobertura).
- [2026-11-08] Web de respaldo T-009/T-010: pantalla de escaneo, modal de duplicado y 20 tests nuevos (67 en total).
- [2026-11-08] Carga manual T-011: formulario, búsqueda de clientes y 16 tests nuevos (83 en total).
- [2026-11-08] Paquetes T-012: listado, asociación de externos y 13 tests nuevos (96 en total).
- [2026-11-23] Reconstrucción desde `opencode.db`: 124 archivos al estado del 9/11 e historial Git reiniciado con commit base. Detalle en `RECOVERY.md`.
- [2026-11-28] Drift cerrado: `INDEX.md` regenerado, `AGENTS.md` al día, `MVP.md` approved y `package-lock.json` versionado.

## 3. Errores y aprendizajes (máx. 10)
- [2026-10-20] ❌ No existía `/docs/specs` aunque la Constitución la exigía → ✅ Crear la estructura en Fase 0.
- [2026-10-20] ❌ El primer template mezclaba stack y API dentro de la spec → ✅ La spec es QUÉ/POR QUÉ; lo técnico va aparte.
- [2026-10-20] ❌ Nombres de archivo con sufijo de exportación → ✅ Usar nombres canónicos sin sufijos.
- [2026-10-21] ❌ Los permisos de OpenCode se combinan con la política base y el orden importa → ✅ Denegar por defecto y habilitar solo el alcance de cada rol.
- [2026-11-07] ❌ Coverage perdía líneas tras cada `await` de SQLAlchemy → ✅ `concurrency = ["greenlet", "thread"]`.
- [2026-11-08] ❌ Next 14.2.15 tenía una vulnerabilidad conocida → ✅ Actualizado a 14.2.35.
- [2026-11-09] ❌ `assembleDebug` falló por lock del file hash cache (daemon de Android Studio) → ✅ `gradlew --stop`, caches calientes y reintentar.
- [2026-11-23] ❌ El repo vivía solo en un disco local sin remoto → ✅ Reconstruido desde `opencode.db`; mantener `push` a `origin` tras cada avance.

## 4. Riesgos y pendientes (máx. 8)
- El cronograma de 10 semanas es agresivo para 4 módulos + mobile + BI.
- T-016 pendiente: migración 0001 validada en SQLite local; falta aplicarla en staging.
- Los cambios en `opencode.jsonc` o `.opencode/agents/` requieren `opencode reload` o una sesión nueva.
- Android: proyecto espejo en `C:\Users\sebas\testApp` (AGP 9.5.1, Gradle 9.6.0, Kotlin 2.2.10, JDK 25, compileSdk 37). Falta confirmar `assembleDebug`; luego replicar en `android-app/`.
- Próximo: mobile Android (T-018..T-020), QA (T-013..T-015) y DevOps (T-016/T-017). El frontend SPEC-001 está cerrado.

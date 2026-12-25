# Estándares de Ingeniería — GoFlex Platform

> Documento normativo complementario a `CONSTITUCION.md`. Aplica a todos los
> agentes y desarrolladores. Si hay conflicto, prevalece la Constitución.

## 1. Principios rectores

1. **Spec-Driven Development:** ninguna línea de código de producción o
   infraestructura sin una spec `approved`.
2. **Fuente única de verdad:** `CONSTITUCION.md`, `PLAN.md`, `docs/specs/` y
   `docs/architecture/`. `Memory.md` es la bitácora operativa.
3. **Seguridad por defecto:** mínimo privilegio, validación en fronteras,
   secretos fuera del repositorio y trazabilidad de acciones.
4. **Simplicidad primero:** la solución más simple que cumpla la spec. Sin
   sobreingeniería ni dependencias injustificadas.
5. **Observabilidad:** todo flujo crítico debe poder diagnosticarse con logs,
   métricas y trazabilidad.
6. **Automatización:** lint, tests, cobertura, SAST y validaciones SDD en CI.

## 2. Flujo SDD obligatorio

1. El `@architect-agent` redacta la spec en EARS (`RF-xxx`) y la deja
   `in-review`.
2. El Product Owner y el `@auditor-agent` la aprueban (`approved`).
3. Se genera `task.md` con tareas `T-xxx` trazables a `RF-xxx`.
4. El agente especializado implementa solo las tareas de su alcance.
5. Ejecuta lint, tests y cobertura; actualiza `task.md` y `Memory.md`.
6. El `@security-agent` ejecuta pruebas y análisis de seguridad y emite
   veredicto de seguridad vinculante (APROBADO/RECHAZADO).
7. El `@auditor-agent` audita contra la spec y emite veredicto; no aprueba sin
   el veredicto favorable del `@security-agent`.
8. Solo con veredicto favorable del auditor y aprobación de seguridad se mergea
   a `main` y se despliega.

## 3. Reglas innegociables

1. Sin spec `approved` no se escribe código de producción.
2. Cada `RF-xxx` debe tener al menos una tarea `T-xxx` y un test que lo
   verifique.
3. No se aceptan endpoints, campos ni comportamientos indocumentados.
4. Cero secretos en el repositorio: solo `.env.example` con valores ficticios.
5. Cada agente edita únicamente los directorios de su alcance.
6. Los tests deben pasar y la cobertura debe ser ≥ 80% antes del handoff.
7. `task.md` y `Memory.md` (≤ 50 líneas) se actualizan en cada cambio.
8. Commits convencionales y ramas `feature/<área>-<slug>`.
9. El `@auditor-agent` es el único que autoriza merge a `main` y despliegue, y
   solo con la aprobación de seguridad previa del `@security-agent`.
10. Prohibido deshabilitar tests, lint o hooks (`--no-verify`).
11. Prohibido `force push`, `reset --hard` o `clean -fd` sobre ramas
    compartidas.
12. Prohibido acceder a producción, bases de datos reales o secretos sin
    aprobación explícita.
13. Prohibido `any` en TypeScript y código Python sin tipado.
14. Prohibido registrar PII, tokens, contraseñas o datos de tarjetas en logs.
15. Toda migración debe ser reversible y ejecutarse con backup previo.

## 4. Seguridad

### 4.1 OWASP Top 10

- Validar y normalizar toda entrada en el borde (Pydantic, Zod, validación de
  formularios).
- Escapar salidas; nunca confiar en HTML generado por el usuario.
- Usar consultas parametrizadas u ORM; prohibido concatenar SQL.
- Aplicar control de acceso en cada endpoint y recurso, no solo en la UI.
- Configurar cabeceras de seguridad: CSP, HSTS, `X-Content-Type-Options`,
  `Referrer-Policy`, `Permissions-Policy`.
- Limitar tasa por IP y por usuario; bloquear tras intentos fallidos.
- Registrar eventos de seguridad sin datos sensibles.

### 4.2 Autenticación y autorización

- JWT de acceso de vida corta (≤ 15 min) y refresh rotativo con revocación.
- Cookies `httpOnly`, `Secure` y `SameSite=Lax/Strict` para sesiones web.
- Hash de contraseñas con Argon2id; nunca MD5/SHA1.
- RBAC con denegación por defecto y aislamiento por tenant/cliente.
- Excepción documentada: en `GOFLEX_ENV=local|dev` el backend puede aceptar un
  token simple (`GOFLEX_DEV_ACCESS_TOKEN`) para pruebas de campo; se ignora en
  staging y producción y debe quedar vacío fuera de local.
- Autorización a nivel de objeto: verificar que el recurso pertenece al usuario
  o cliente autenticado.
- CSRF activo en flujos con cookies; CORS con allowlist explícita.

### 4.3 Datos y secretos

- Secretos en variables de entorno o gestor de secretos; nunca en código,
  commits, logs ni imágenes Docker.
- Rotación documentada de claves y tokens.
- Cifrado en tránsito (TLS 1.2+) y en reposo para datos sensibles.
- Minimización de datos: no almacenar lo que no se necesita.
- Backups cifrados y restauración probada.

### 4.4 Dependencias y cadena de suministro

- Lockfiles obligatorios (`poetry.lock`, `package-lock.json`/`pnpm-lock.yaml`,
  `gradle.lockfile`).
- Escaneo de vulnerabilidades (`pip-audit`, `npm audit`, Dependabot) en CI.
- Dependencias pinneadas y justificadas; evitar paquetes sin mantenimiento.
- Imágenes Docker con digest o versión fija; nunca `latest` en producción.

### 4.5 Infraestructura

- Contenedores sin root, sin privilegios y con filesystem de solo lectura
  cuando sea posible.
- Firewall y fail2ban activos; SSH solo con claves.
- Nginx con TLS, HSTS, rate limiting y límites de body.
- Separación de entornos: dev, staging y producción con credenciales distintas.

### 4.6 Aprobación de seguridad para producción (`@security-agent`)

- El `@security-agent` es el responsable de la seguridad del proyecto y su
  veredicto es vinculante para pasar a producción.
- Emite `VEREDICTO DE SEGURIDAD: APROBADO | RECHAZADO` tras ejecutar y verificar
  pruebas de seguridad, SAST/DAST, escaneo de secretos, auditoría de
  dependencias, OWASP Top 10, TLS 1.2+, cabeceras, rate limiting y CORS.
- Cualquier hallazgo CRÍTICO o ALTO bloquea producción hasta su corrección y
  re-verificación; los MEDIOS requieren plan de corrección aprobado.
- El reporte se escribe en `docs/audits/security/SPEC-xxx-<fecha>.md` con
  evidencia reproducible.
- El `@auditor-agent` no puede autorizar merge a `main` ni despliegue sin el
  veredicto favorable del `@security-agent`.

## 5. Backend (Python / FastAPI)

- Python 3.11+, FastAPI, Pydantic v2 y SQLAlchemy 2 async.
- Arquitectura por capas: `routers` → `services` → `repositories` → `models`.
  Los routers no contienen lógica de negocio.
- Tipado estricto en todas las funciones; prohibido `Any` sin justificación.
- Formateo con Black, lint con Ruff, imports ordenados.
- Esquemas Pydantic separados de los modelos ORM.
- Transacciones explícitas; rollback ante error; evitar estados parciales.
- Operaciones POST idempotentes cuando el negocio lo requiera.
- Paginación obligatoria en listados; tamaño máximo definido por endpoint.
- Errores con formato RFC 7807 (`application/problem+json`); sin stack traces
  al cliente.
- No bloquear el event loop: usar clientes async para DB, Redis y HTTP.
- Evitar N+1 con `selectinload`/`joinedload`; índices y `EXPLAIN ANALYZE`.
- PostGIS: índices GiST y consultas optimizadas (p95 < 80 ms).
- Alembic para migraciones reversibles; nunca editar migraciones aplicadas.
- Celery: tareas idempotentes, reintentos con backoff, `acks_late` y dead
  letter queue.
- API versionada (`/api/v1`); OpenAPI generado y validado contra la spec.
- Tests con pytest, pytest-asyncio, httpx y base de datos de prueba.

## 6. Frontend (Next.js / TypeScript)

- Next.js 14 App Router, TypeScript `strict`, Tailwind CSS y Shadcn UI.
- Prohibido `any`; usar `unknown` y narrowing o Zod.
- Server Components por defecto; Client Components solo cuando haya
  interactividad o APIs del navegador.
- Validación con Zod en formularios y en el servidor.
- Estados obligatorios en cada pantalla: carga, error, vacío y éxito.
- Accesibilidad WCAG 2.1 AA: teclado, foco, `aria`, contraste y textos
  alternativos.
- Diseño responsive y consistente con los tokens del sistema.
- Sin secretos en el cliente; solo variables `NEXT_PUBLIC_*` para datos
  públicos.
- Autenticación con cookies `httpOnly`; no guardar tokens en `localStorage`.
- Sanitizar HTML; prohibido `dangerouslySetInnerHTML` sin sanitización.
- Code splitting, `next/image`, lazy loading y presupuesto de bundle.
- Tests con Vitest + Testing Library y E2E con Playwright.

## 7. Mobile (Kotlin / Android)

- Kotlin idiomático, MVVM, Jetpack Compose, Coroutines/Flow e inyección de
  dependencias (Hilt).
- Room como fuente de verdad local; offline-first con cola de sincronización.
- Sincronización idempotente y resolución de conflictos documentada.
- Estado inmutable y `UiState` con `sealed interface`.
- Sin trabajo bloqueante en el hilo principal; dispatchers explícitos.
- Retrofit + OkHttp con timeouts, reintentos y manejo de errores.
- WorkManager para sincronización en segundo plano.
- Seguridad: Keystore/EncryptedSharedPreferences, sin secretos en el APK,
  certificate pinning cuando aplique, R8 y permisos mínimos.
- Ubicación en segundo plano con foreground service y bajo consumo.
- PoD: firma, foto WebP comprimida, hash y GPS validados.
- Tests con JUnit, MockK, Turbine y Compose UI; cobertura ≥ 80%.

## 8. DevOps (Docker / Nginx / VPS)

- Dockerfiles multi-stage, usuario no root, imágenes pinneadas y healthchecks.
- `docker compose` para dev/staging; secretos fuera del compose.
- Nginx como reverse proxy con TLS, HSTS, rate limiting y compresión.
- CI/CD con etapas: lint → tests → cobertura → SAST → build → staging →
  aprobación manual → producción.
- Backups: PostgreSQL diario 02:00 UTC con `pg_dumpall` + ZSTD a S3
  (7 días local, 30 días S3); Redis RDB cada 6 h; `logrotate` con límite de
  5 GB.
- Monitorización con Netdata/Prometheus + Grafana; alertas de CPU > 85% por
  5 min y RAM > 90%.
- Migraciones con backup previo y plan de rollback.
- Documentar recuperación ante desastres y probarla periódicamente.

## 9. Testing y calidad

- Pirámide de tests: unitarios rápidos, integración con DB/Redis reales en
  contenedores y E2E para flujos críticos.
- Cobertura mínima 80% en backend, frontend y mobile.
- Tests deterministas, aislados, sin `sleep` ni dependencia de red en unitarios.
- Datos de prueba con factories y limpieza posterior.
- Contract tests para OpenAPI y pruebas de autorización por rol.
- Pruebas de carga con Locust (500 vehículos enviando GPS cada 10 s).
- SAST/DAST, escaneo de secretos y auditoría de dependencias en CI.

## 10. Git, ramas y Pull Requests

- Ramas: `main` (producción), `staging` (integración) y
  `feature/<área>-<slug>`.
- Commits convencionales: `feat(warehouse): add inbound scan (T-001)`.
- Un PR debe referenciar `SPEC-xxx`, `RF-xxx` y `T-xxx`.
- PRs pequeños y revisables; sin cambios no relacionados.
- Prohibido pushear directo a `main` o `staging`.
- El `@auditor-agent` aprueba el merge; sin su firma y la aprobación de
  seguridad previa del `@security-agent` no hay despliegue.

## 11. Observabilidad y rendimiento

- Logs estructurados en JSON con `correlation_id`; redactar datos sensibles.
- Métricas RED (rate, errors, duration) y USE (utilization, saturation,
  errors).
- Umbrales: API p95 < 300 ms, consultas PostGIS p95 < 80 ms, RAM del stack en
  reposo < 3.5 GB.
- Alertas por 5xx, latencia, CPU, RAM y disco.
- Trazas opcionales para flujos críticos.

## 12. Definición de Terminado (DoD)

- Spec `approved` y enlazada.
- Código implementado y trazable a `RF-xxx`/`T-xxx`.
- Tests unitarios e integración en verde; cobertura ≥ 80%.
- OpenAPI y ERD actualizados si cambian contratos o datos.
- `task.md` con la tarea marcada `[x]`, fecha y PR.
- `Memory.md` actualizado dentro de las 50 líneas.
- Revisión de seguridad sin hallazgos CRÍTICOS ni ALTOS abiertos.
- Veredicto de seguridad favorable del `@security-agent`.
- Aprobación del `@auditor-agent`.

## 13. Conducta prohibida

- Hardcodear credenciales, tokens o contraseñas.
- Deshabilitar tests, lint o hooks para "avanzar más rápido".
- Modificar la spec para que coincida con el código en lugar de corregir el
  código.
- Editar directorios fuera del alcance del rol.
- Ejecutar comandos destructivos o acceder a producción sin aprobación.
- Introducir dependencias sin justificación y sin pasar por auditoría.
- Copiar código sin verificar licencia.
- Registrar PII o secretos en logs.

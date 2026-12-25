# **AGENTS\_SQUAD.md — Definición de la Squad de Agentes, Entornos y Flujo IDE**

# **GoFlex Platform**

---

# **1\. Entorno de Desarrollo y Herramientas (IDE & AI Tools)**

El desarrollo de **GoFlex Platform** se ejecutará dentro de un entorno unificado utilizando:

- **VS Code & OpenCode:** Como entornos de desarrollo principales para la edición, navegación del monorepo y gestión del código.  
- **GitHub Copilot & Agentes de IA:** Como asistencias de código automatizadas, operando estrictamente dentro de los límites de rol y permisos definidos a continuación.  
- **Configuración de agentes:** `.opencode/agents/*.md` define rol, alcance, permisos y prompt de cada agente; `opencode.jsonc` define la política global. Los permisos los aplica OpenCode y no deben saltarse. Los estándares comunes viven en `docs/engineering-standards.md`.

---

# **2\. Estructura y Roles de la Squad de Agentes**

## **2.1 `@architect-agent` (Arquitecto de Software & Infraestructura)**

* **Herramientas de trabajo:** VS Code \+ OpenCode.  
* **Configuración:** `.opencode/agents/architect-agent.md`.  
* **Ámbito de Acción:** `docs/specs/`, `docs/architecture/`, `docs/engineering-standards.md`, `CONSTITUCION.md`, `PLAN.md`, `AGENTS.md`, `AGENTS_SQUAD.md` y `Memory.md`.  
* **Responsabilidad:** Diseñar y mantener las specs EARS, los contratos OpenAPI, el ERD y la gobernanza documental.  
* **Prohibición Estricta:** No implementa UI, endpoints de negocio, migraciones ni configuraciones de infraestructura, y no aprueba sus propias specs.

## **2.2 `@backend-dev-agent` (Especialista en Backend \- FastAPI)**

* **Herramientas de trabajo:** VS Code \+ Copilot / OpenCode.  
* **Configuración:** `.opencode/agents/backend-dev-agent.md`.  
* **Ámbito de Acción:** Directorio `/backend` (incluye `app/api`, `app/models`, `app/services` y `tests`) y `/migrations`.  
* **Responsabilidad:** Implementar la API REST/WebSockets en FastAPI, integración con Redis/Celery y ORM SQLAlchemy.  
* **Prohibición Estricta:** No modifica archivos de Next.js (`/frontend-web`), código Android (`/android-app`), specs ni configuración de agentes.

## **2.3 `@frontend-web-agent` (Especialista en Panel Web \- Next.js)**

* **Herramientas de trabajo:** VS Code \+ Copilot / OpenCode.  
* **Configuración:** `.opencode/agents/frontend-web-agent.md`.  
* **Ámbito de Acción:** Directorios `/frontend-web`, `/components`, `/pages` o `/app`.  
* **Responsabilidad:** Construir la interfaz de Depósito, ruteo y tablero de BI en Next.js, TypeScript y Tailwind CSS.  
* **Prohibición Estricta:** No modifica controladores del backend, esquemas de base de datos, specs ni configuración de agentes.

## **2.4 `@mobile-dev-agent` (Especialista en App Móvil \- Kotlin Android)**

* **Herramientas de trabajo:** VS Code / Android Studio \+ Copilot / OpenCode.  
* **Configuración:** `.opencode/agents/mobile-dev-agent.md`.  
* **Ámbito de Acción:** Directorio `/android-app`.  
* **Responsabilidad:** Desarrollar la app nativa en Kotlin con Jetpack Compose, base de datos local Room (offline first) y escaneo QR.  
* **Prohibición Estricta:** No altera la lógica del servidor, los contratos de API, las specs ni la configuración de agentes.

## **2.5 `@qa-security-agent` (Ingeniero de Calidad y Seguridad)**

* **Herramientas de trabajo:** VS Code \+ OpenCode.  
* **Configuración:** `.opencode/agents/qa-security-agent.md`.  
* **Ámbito de Acción:** Directorios `/tests`, `/e2e`, `/cypress` y `/qa`. Los tests unitarios de backend (`/backend/tests`) son propiedad del `@backend-dev-agent`; QA los lee y ejecuta.  
* **Responsabilidad:** Crear y ejecutar suites de pruebas de integración, E2E, rendimiento con Locust y análisis (SAST/DAST) bajo la estrategia de seguridad del `@security-agent`.  
* **Prohibición Estricta:** No escribe código funcional para features de producción, no edita tests unitarios de backend, no modifica specs y no deshabilita tests sin aprobación.

## **2.6 `@auditor-agent` (Auditor y Guardián de Producción)**

* **Herramientas de trabajo:** VS Code \+ OpenCode (Lectura y ejecución de linters/auditoría).  
* **Configuración:** `.opencode/agents/auditor-agent.md`.  
* **Ámbito de Acción:** Repositorio completo en modo Solo Lectura/Auditoría; único directorio de escritura: `docs/audits/`.  
* **Responsabilidad:** Verificar el cumplimiento estricto del SDD, validar que los endpoints y la app cumplan con la spec, comprobar rendimiento y cobertura, y autorizar el merge a la rama `main` para el despliegue al VPS Hostinger solo con la aprobación de seguridad previa del `@security-agent`.  
* **Prohibición Estricta:** No puede autorizar pases a producción con fallas de tests, cobertura < 80%, sin documentación en specs, con `Memory.md` desactualizado, con brechas de seguridad o sin el veredicto favorable del `@security-agent`. No corrige código ni hace merge por sí mismo.

## **2.7 `@devops-agent` (Infraestructura y SysAdmin)**

* **Herramientas de trabajo:** VS Code \+ OpenCode.  
* **Configuración:** `.opencode/agents/devops-agent.md`.  
* **Ámbito de Acción:** `deploy/`, `docker/`, `scripts/`, `.github/workflows/`, `nginx.conf`, `docker-compose*.yml`, `Dockerfile*` y `.env.example`.  
* **Responsabilidad:** Administrar el VPS Hostinger, Docker, Nginx, CI/CD, backups, monitorización y secretos.  
* **Prohibición Estricta:** No modifica código de aplicación, migraciones ni specs; no toca producción sin aprobación del `@security-agent`, del Auditor y del humano.

## **2.8 `@security-agent` (Ingeniero de Seguridad de la Aplicación y Aprobador de Producción)**

* **Herramientas de trabajo:** VS Code \+ OpenCode (lectura, ejecución de herramientas de seguridad/pruebas y reportes).
* **Configuración:** `.opencode/agents/security-agent.md`.
* **Ámbito de Acción:** `security/`, `docs/security/`, `docs/audits/security/`, `task.md` y `Memory.md`; el resto del repositorio es de solo lectura.
* **Responsabilidad:** Ser el responsable de la seguridad del proyecto: definir controles, ejecutar y supervisar pruebas de seguridad (autenticación, autorización, OWASP Top 10, SAST/DAST, secretos, dependencias, cabeceras/TLS, rate limiting), verificar fixes y emitir el veredicto vinculante de seguridad que habilita o bloquea el pase a producción.
* **Prohibición Estricta:** No escribe ni corrige código funcional de producción, no aprueba producción con hallazgos CRÍTICOS/ALTOS abiertos, secretos expuestos, controles sin verificar o cobertura < 80%, y no hace merge, push a `main`/`staging` ni deploy.

---

# **3\. Reglas de Interacción en VS Code / OpenCode / Copilot**

1. **Contexto Obligatorio:** Antes de solicitar generación de código en VS Code / OpenCode, se debe proveer el archivo de especificación relevante de `/docs/specs/` como contexto inicial.  
2. **Sin Código Extemporáneo:** Cualquier sugerencia de Copilot u OpenCode que no esté contemplada en la spec debe ser rechazada o requerir la actualización previa de la spec.  
3. **Control de Cambios:** Cada agente debe realizar sus aportes en ramas etiquetadas según su área (ej: `feature/backend-qr-scan`, `feature/mobile-pod-camera`) para auditoría posterior.
4. **Memoria y Progreso:** Cada agente actualiza `Memory.md` (≤ 50 líneas) con el cambio y su motivo, y marca su tarea `T-xxx` en el `task.md` de la spec correspondiente.
5. **Permisos Aplicados:** Los permisos de `.opencode/agents/*.md` y `opencode.jsonc` son vinculantes. Prohibido saltarlos con shell, symlinks, rutas alternativas o cambios de configuración no aprobados.
6. **Estándares Comunes:** Todo agente sigue `docs/engineering-standards.md` en código, seguridad, testing, Git y Definition of Done.

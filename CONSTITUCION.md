# **CONSTITUCION.md — Reglas, Estándares y Gobernanza de Desarrollo**

# **GoFlex Platform**

---

# **1\. Propósito y Alcance**

La presente **Constitución del Proyecto** establece el marco normativo, ético y técnico inquebrantable para el desarrollo, pruebas, auditoría y despliegue de **GoFlex Platform**. Todos los miembros de la Squad de Agentes y los desarrolladores humanos deben acatar estrictamente estas reglas bajo el principio rector de **Spec-Driven Development (SDD)**: *"Ninguna línea de código de producción o infraestructura puede ser escrita sin una especificación formal aprobada previamente en el repositorio"*.

---

# **2\. Principios Fundamentales de Desarrollo**

1. **Single Source of Truth (SSOT):**  
     
   - Los documentos de especificación (`PLAN.md`, `CONSTITUCION.md`, y los archivos de la carpeta `/docs/specs/`) son la única fuente de verdad.  
   - Cualquier cambio en la arquitectura, contratos de API (OpenAPI) o modelos de base de datos requiere primero la actualización de la especificación y su aprobación.

   

2. **Aislamiento y Multi-Tenancy por VPS:**  
     
   - Cada cliente corporativo (B2B) opera de manera independiente en su propio VPS dedicado de Hostinger (2 vCPU, 8 GB RAM, 100 GB NVMe). Está prohibido compartir bases de datos o infraestructura entre clientes B2B para garantizar la confidencialidad y el rendimiento.

   

3. **Cero Tolerancia a Secretos Expuestos:**  
     
   - Está terminantemente prohibido hardcodear credenciales, claves de API, tokens JWT o contraseñas de bases de datos en el código fuente. Todo secreto debe gestionarse mediante variables de entorno (`.env`) validadas por Pydantic o librerías equivalentes.

4. **Memoria Operativa (`Memory.md`):**  
     
   - Toda intervención debe registrar en `Memory.md` (raíz del repo) los cambios realizados y su motivo, los errores a no repetir y las decisiones importantes.  
   - El archivo tiene un límite duro de **50 líneas**. Al superarlo, se resume lo obsoleto o se traslada el detalle a `docs/memory-archive.md`.  
   - Su actualización es obligatoria en cada Pull Request y su verificación forma parte del checklist del Auditor.

---

# **3\. Estándares de Calidad de Código y Versionado**

## **3.1 Convenciones de Código**

* **Backend (Python / FastAPI):** Uso estricto de tipado estático (`typing`), validación de esquemas con Pydantic v2, formateo con `Black`, linter con `Flake8` o `Ruff`, y convenciones PEP 8\.  
* **Frontend Web (Next.js / TypeScript):** Tipado estricto en TypeScript (prohibido el uso indiscriminado de `any`), componentes modulares con Tailwind CSS y Shadcn UI.  
* **Mobile App (Kotlin / Android):** Arquitectura MVVM, uso de Kotlin Coroutines y Flow, inyección de dependencias y componentes nativos con Jetpack Compose.

## **3.2 Control de Versiones y Git Flow**

* **Ramas Principales:**  
  * `main`: Rama protegida que contiene código estable listo para producción (requiere aprobación explícita del Auditor).  
  * `staging`: Rama de integración continua y pruebas en el VPS de ensayo.  
  * `feature/*`: Ramas de trabajo para cada tarea o módulo específico (creadas por los agentes según su matriz de permisos).  
* **Commits Semánticos:** Todo mensaje de commit debe seguir el estándar conventional commits (ej: `feat(deposit): add QR bulk scanning endpoint`, `fix(routing): resolve VRP cluster timeout`).

## **3.3 Trazabilidad y Especificaciones**

* **Estructura de spec:** Cada especificación vive en `docs/specs/SPEC-xxx-nombre/` con `spec.md` (requisitos), `task.md` (checklist de implementación) y `assets/` (diagramas y adjuntos).  
* **Contenido de la spec:** Describe **QUÉ** y **POR QUÉ**. Stack, arquitectura, ERD, OpenAPI y firmas de funciones se documentan en `docs/architecture/`, no en la spec.  
* **Identificadores:** Cada requisito funcional se redacta en notación EARS y lleva un ID único `RF-xxx`; cada tarea de implementación un ID `T-xxx` vinculado a uno o más `RF`.  
* **Ciclo de vida:** `draft` → `in-review` → `approved` → `in-progress` → `implemented` → `superseded`. Solo una spec `approved` habilita la escritura de código.  
* **Progreso:** `task.md` usa checkboxes (`[ ]` pendiente / `[x]` terminada) y una cabecera `Progreso: X/Y (Z%)` validada por CI. El dashboard global es `docs/specs/INDEX.md`, generado automáticamente.  
* **Idioma:** Documentación y specs en español; código, identificadores, mensajes de commit y contratos OpenAPI en inglés.  
* **Orden de artefactos:** spec funcional → ERD → `openapi.yaml` → código. Los contratos técnicos se derivan de la spec aprobada, nunca al revés.

---

# **4\. Proceso de Auditoría y Gatekeeping (El Rol del Auditor)**

El agente **`@auditor-agent`** es el guardián final del ciclo de vida del software. Ningún código puede ser fusionado (`merge`) a `main` ni desplegado en producción sin cumplir rigurosamente el siguiente proceso:

> **Gate de seguridad (`@security-agent`):** el `@security-agent` es el responsable de la seguridad del proyecto. Ejecuta y supervisa las pruebas y análisis de seguridad (OWASP Top 10, SAST/DAST, secretos, dependencias, cabeceras/TLS, rate limiting, authn/authz) y emite el veredicto vinculante `VEREDICTO DE SEGURIDAD: APROBADO | RECHAZADO`. El `@auditor-agent` no puede emitir la firma de release ni habilitar producción sin un veredicto de seguridad favorable; cualquier hallazgo CRÍTICO o ALTO bloquea el pase a producción hasta su corrección y re-verificación.

1. **Revisión de Especificación:** Validación de que el código implementado corresponde exactamente a lo estipulado en las specs.  
2. **Pruebas Automatizadas:** Verificación de una cobertura mínima de tests unitarios e de integración del 80%.  
3. **Análisis de Seguridad y Rendimiento:** Confirmación de que el consumo de recursos en el VPS no supera los límites estipulados y que no existen vulnerabilidades OWASP Top 10\.  
4. **Firma Digital de Release:** Emisión del reporte de aprobación por parte del Auditor para habilitar el despliegue automático.
5. **Verificación de Seguridad:** El `@security-agent` confirma que los controles, pruebas y análisis de seguridad están en verde y que no hay hallazgos CRÍTICOS ni ALTOS abiertos, y emite el veredicto de seguridad favorable.  
6. **Memoria y Progreso:** Verificación de que `Memory.md` está actualizado, no supera 50 líneas y que cada `task.md` refleja el estado real de las tareas y coincide con `INDEX.md`.
7. **Trazabilidad:** Cada cambio referencia su `RF-xxx` y `T-xxx`. No se aceptan endpoints, tareas ni comportamiento sin spec aprobada.  

## **4.1 Definición de Terminado (DoD)**

Una tarea se considera terminada solo si cumple **todos** estos criterios:

- Spec `approved` y enlazada a la implementación.  
- Código marcado con su `T-xxx` y trazable a `RF-xxx`.  
- Tests unitarios e integración con cobertura ≥ 80%.  
- `openapi.yaml` y ERD actualizados si el cambio altera contratos o datos.  
- `task.md` con la tarea marcada `[x]`, fecha y PR.  
- `Memory.md` actualizado dentro de las 50 líneas.  
- Veredicto de seguridad favorable del `@security-agent` (sin hallazgos CRÍTICOS ni ALTOS abiertos).  
- Aprobación del `@auditor-agent`.

---

# **5\. Modificaciones a la Constitución**

Esta Constitución es un documento vivo pero de alta fricción para su modificación. Cualquier enmienda a estas reglas requiere consenso técnico y la actualización formal de este archivo en el repositorio.

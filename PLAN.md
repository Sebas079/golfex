# **PLAN.md — Arquitectura, Gobernanza y Plan de Ejecución**

# **GoFlex Platform: Enterprise Logistics Ecosystem**

---

# **1\. Resumen Ejecutivo y Visión del Producto**

**GoFlex Platform** es una solución integral de logística de última milla proyectada para operar bajo un modelo dual: un panel de gestión SaaS B2B en entorno web y una aplicación móvil nativa B2C distribuida mediante Google Play Store.

# **1.1 Visión del Producto**

Transformar la logística urbana e interurbana optimizando la cadena de custodia de paquetes desde el ingreso a depósito hasta la entrega exitosa en puerta. La plataforma automatiza la clasificación, consolidación, ruteo dinámico y asignación de carga para flotas de distribuidores independientes o contratados, garantizando trazabilidad en tiempo real y costo operacional mínimo.

# **1.2 Unidades de Producto**

* **B2B SaaS Web Console (Next.js):** Panel de administración, control de inventario en hub/depósito, motor de ruteo, gestión de tarifas, facturación y Business Intelligence (BI).  
* **B2C / B2B Mobile App (Kotlin Native):** Aplicación de campo para repartidores y distribuidores, enfocada en la recepción de paquetes, escaneo offline/online, navegación optimizada por GPS, captura de prueba de entrega (PoD) digital y liquidación de jornadas.

---

# **2\. Definición Técnica e Infraestructura**

La infraestructura base se sustenta sobre un servidor virtual privado (VPS) KVM de Hostinger, optimizado para alta concurrencia mediante containerización en Docker, almacenamiento distribuido en caché y proxy inverso.

# **2.1 Especificaciones de Hardware (VPS Hostinger)**

| Recurso | Especificación Técnica | Asignación y Propósito |
| :---- | :---- | :---- |
| **vCPU** | 2 Cores KVM | Procesamiento de APIs y tareas asíncronas |
| **RAM** | 8 GB ECC | PostgreSQL (2.5GB), Redis/Celery (1.5GB), FastAPI (2GB), System/Buffer (2GB) |
| **Almacenamiento** | 100 GB NVMe | SWAP (4GB), DB Data (60GB), Logs/OS (16GB), Static Assets (20GB) |
| **Ancho de Banda** | 8 TB / mes | Transferencia de telemetría GPS, WebSockets e imágenes comprimidas |

# **2.2 Stack Tecnológico**

                          \[ Client Layer \]

        \+--------------------------------------------------+

        | Next.js Web App            Kotlin Android Native |

        \+--------------------------------------------------+

                                 |

                            HTTPS / WSS

                                 |

                          \[ NGINX Proxy \]

                                 |

        \+------------------------+-------------------------+

        |                                                  |

\[ FastAPI Backend \]                                \[ Celery Workers \]

  \* REST API / WebSockets                            \* Route Optimization

  \* JWT Auth / RBAC                                  \* Webhooks & Push

  \* ORM (SQLAlchemy v2)                              \* GeoJSON Processing

        |                                                  |

        \+------------------------+-------------------------+

                                 |

                   \+-------------+-------------+

                   |                           |

         \[ PostgreSQL 16 \+ PostGIS \]     \[ Redis Cache / Broker \]

           \* Relational Store              \* Celery Broker / Results

           \* Geospatial Queries            \* Session & Rate Limiting

* **Backend Framework:** FastAPI (Python 3.11+) con Pydantic v2 y SQLAlchemy v2 Async.  
* **Base de Datos Relacional:** PostgreSQL 16 con extensión PostGIS para optimización de consultas geoespaciales.  
* **Cache & Message Broker:** Redis 7 (In-Memory Data Structure Store).  
* **Cola de Tareas Asíncronas:** Celery para optimización de rutas, envío de notificaciones push (FCM) y procesamiento masivo de Manifiestos.  
* **Frontend Web:** Next.js 14 (App Router, TypeScript, Tailwind CSS, Shadcn UI).  
* **Mobile App:** Android Nativo en Kotlin (Jetpack Compose, Room DB para caché offline, Retrofit, Coroutines/Flow, Google Maps SDK).

---

# **3\. Estructura de Módulos Operativos**

                    \[ MÓDULO 1: DEPÓSITO \]

          Ingreso, Clasificación, Ubicación, Despacho

                               |

                               v

               \[ MÓDULO 2: RUTEO Y ASIGNACIÓN \]

          Clustering Geoespacial, TSP/VRP, Handshake

                               |

                               v

             \[ MÓDULO 3: DISTRIBUIDOR (MOBILE) \]

          Manifiesto, Navegación, PoD Offline/Online

                               |

                               v

            \[ MÓDULO 4: ADMIN, BI Y LIQUIDACIONES \]

          Kpis, Trazabilidad, Tarifas, Métrica de Servicio

# **3.1 Módulo 1: Depósito y Recepción (Warehouse Management)**

* **Ingreso Masivo (Inbound):** Escaneo e ingesta mediante lector Barcode/QR. Generación e impresión de etiquetas con formato ZPL/PDF.  
* **Sorthing & Binning:** Clasificación por código postal, zona logística o peso/volumen. Asignación de paquetes a "Racks" o "Cajas Muestra" dentro del hub.  
* **Control de Inventario y Merma:** Detección de paquetes faltantes, dañados o retenidos en aduana/seguridad interna.  
* **Despacho (Outbound):** Consolidación de "Bolsines" o "Pallets" autorizados para entrega al repartidor.

# **3.2 Módulo 2: Ruteo y Asignación (Route & Dispatching Engine)**

* **Clustering Geoespacial:** Algoritmo de agrupación de direcciones utilizando PostGIS (`ST_ClusterDBSCAN`) basado en densidad vehicular y ventanas horarias.  
* **Optimización VRP (Vehicle Routing Problem):** Resolución del problema del viajante con capacidades limitadas utilizando biblioteca OR-Tools/OSRM en tareas asíncronas vía Celery.  
* **Asignación de Carga:** Asignación automática o manual de hojas de ruta (Manifiestos) a repartidores según vehículo (Moto, Auto, Van) y scoring de cumplimiento.  
* **Handshake de Custodia:** Confirmación de traspaso de paquetes mediante escaneo QR cruzado entre Encargado de Depósito y Distribuidor.

# **3.3 Módulo 3: App Distribuidor (Mobile Native)**

* **Gestión de Jornada:** Modos En Espera, En Ruta, Pausa y Fin de Jornada.  
* **Navegación Asistida:** Integración con Google Maps / Waze mediante intents con cálculo dinámico de la siguiente parada eficiente.  
* **Modo Offline First:** Sincronización bidireccional usando Room DB. Guardado local de datos geolocalizados en zonas sin cobertura celular.  
* **Prueba de Entrega (PoD):** Captura de firma digital, fotografía comprimida (WebP) almacenada localmente y validada vía hash, código de verificación de cliente y coordenadas GPS al momento del impacto.

# **3.4 Módulo 4: Admin, BI y Liquidaciones (Core & Analytics)**

* **Torre de Control (Live Tracking):** Mapa interactivo en tiempo real con posiciones de repartidores y estado de cumplimiento del SLA por paquete.  
* **Motor de Tarifación y Facturación:** Configuración de esquemas de pago por paquete entregado, kilometraje recorrido, zona de dificultad o bonificaciones por SLA.  
* **Módulo BI:** Dashboard con métricas clave (First-Time Delivery Rate, On-Time Delivery, Costo por Paquete, Tiempo Promedio de Parada).

---

# **4\. Gobernanza SDD (Spec-Driven Development) y Fases**

El proyecto sigue una estricta metodología SDD. Ninguna línea de código de producción o infraestructura puede ser escrita sin una especificación formal aprobada en el repositorio.

# **4.1 Principios de Gobernanza**

1. **Single Source of Truth:** Los archivos Markdown en `/docs/specs` definen contratos de API, esquemas de BD, interfaces de interfaz de usuario y reglas de negocio.  
2. **Verificación Pre-Commit:** Los scripts de CI/CD validan la paridad entre esquemas OpenAPI/Pydantic y las especificaciones.  
3. **Inmutabilidad de Core Specs:** Modificaciones a los módulos requieren revisión de arquitectura y actualización de diagramas Mermaid.  
4. **Memoria Operativa:** `Memory.md` (raíz) registra cambios, motivos, errores y decisiones; límite duro de 50 líneas con histórico en `docs/memory-archive.md`.  
5. **Trazabilidad:** Los requisitos en notación EARS `RF-xxx` y las tareas `T-xxx` enlazan spec, código y tests; el progreso vive en `task.md` con checkboxes y se refleja en `INDEX.md`.  
6. **Orden de Artefactos:** spec funcional → ERD → `openapi.yaml` → código. Los contratos técnicos se derivan de la spec aprobada.

# **4.2 Fases de Desarrollo**

Fase 0: Specs & Base  \---\>  Fase 1: Core Systems  \---\>  Fase 2: Mobile & Routing  \---\>  Fase 3: BI & Hardening

  (Semana 1-2)                 (Semana 3-5)                (Semana 6-8)                (Semana 9-10)

> El alcance del MVP y su desglose en specs se definen en `docs/MVP.md`. Las
> fases de esta sección describen el producto completo; el MVP es un subconjunto
> acotado a la cadena de custodia hasta la prueba de entrega.

## **Fase 0: Arquitectura y Configuración Base (Semanas 1-2)**

* Higiene documental: nombres canónicos, estructura `docs/specs`, `docs/architecture` y `docs/specs/templates`.  
* Gobernanza: `Memory.md`, histórico `docs/memory-archive.md`, plantillas de spec/task y validaciones de CI (`check-memory`, `check-tasks`, `sync-index`).  
* Especificaciones funcionales del Módulo 1 (Inbound, Sorting/Binning, Inventario, Outbound) con su `task.md`.  
* Especificaciones técnicas derivadas: ERD y `openapi.yaml`.  
* Aprovisionamiento de VPS Hostinger: Ubuntu Server, Docker Compose, SSL/Certbot, Nginx, PostgreSQL/Redis.  
* Creación del repositorio monorepo con pipelines de GitHub Actions.

## **Fase 1: Core Backend y Portal Web Depósito (Semanas 3-5)**

* Desarrollo del sistema de Autenticación JWT y RBAC en FastAPI.  
* Implementación de CRUDs de Paquetes, Clientes, Hubs y Usuarios.  
* Construcción de interfaz de Depósito en Next.js (Ingreso, Clasificación, Salida).

## **Fase 2: App Mobile Kotlin y Engine de Ruteo (Semanas 6-8)**

* Desarrollo de App Android nativa: Arquitectura MVVM, Room DB, Retrofit, Jetpack Compose.  
* Implementación del motor de ruteo Celery \+ PostGIS / OR-Tools.  
* Pruebas de sincronización offline/online y captura de PoD.

## **Fase 3: BI, Liquidaciones, Auditoría y Go-Live (Semanas 9-10)**

* Desarrollo de dashboards en Next.js con Chart.js / Tremor.  
* Módulo de cálculo de tarifas y liquidaciones para repartidores.  
* Ejecución de pruebas de carga con Locust (simulación de 500 vehícuos enviando GPS cada 10s).  
* Auditoría de Seguridad y Calidad Final por el agente de Control (QA/Sec Ops).

---

# **5\. Matriz de Permisos y Límites de la Squad de Agentes**

El desarrollo de GoFlex Platform es ejecutado por un equipo de agentes especializados impulsados por IA, operando bajo roles delimitados y estrictas políticas de acceso.

# **5.1 Roles de la Squad de Agentes**

1. **`@architect-agent` (Lead Architect):** Diseña especificaciones EARS, ERD, contratos OpenAPI y la gobernanza documental. No implementa código.  
2. **`@backend-dev-agent` (FastAPI Specialist):** Implementa APIs, lógica de negocio, ORM, migraciones y tests de backend.  
3. **`@frontend-web-agent` (Next.js Specialist):** Desarrolla el panel web, UI/UX, gráficos de BI y consumo de APIs REST/WSS.  
4. **`@mobile-dev-agent` (Kotlin Android Developer):** Desarrolla la app Android nativa, Room offline, GPS y prueba de entrega.  
5. **`@devops-agent` (Infrastructure & SysAdmin):** Administra el VPS de Hostinger, Docker, Nginx, CI/CD, backups y monitorización.  
6. **`@qa-security-agent` (QA & Performance):** Escribe y ejecuta tests unitarios, de integración, E2E, SAST/DAST y pruebas de rendimiento bajo la estrategia de seguridad del `@security-agent`.  
7. **`@security-agent` (Application Security & Release Approver):** Responsable de la seguridad del proyecto: pruebas de seguridad, SAST/DAST, hardening OWASP y veredicto vinculante de seguridad para producción.  
8. **`@auditor-agent` (Auditor & Gatekeeper):** Verifica el cumplimiento SDD, rendimiento y cobertura, y autoriza el merge a `main` y el despliegue solo con el veredicto favorable del `@security-agent`.

# **5.2 Matriz de Permisos de Archivos y Entornos**

| Agente | Directorios Permitidos | Entorno Ejecución | Capacidad Git |
| :---- | :---- | :---- | :---- |
| **`@architect-agent`** | `/docs/specs`, `/docs`, gobernanza raíz | Local / Dev | Push a `feature/specs` |
| **`@backend-dev-agent`** | `/backend`, `/migrations`, `/backend/tests` | Container Dev | Push a `feature/backend` |
| **`@frontend-web-agent`** | `/frontend-web`, `/components`, `/app` | Container Dev | Push a `feature/frontend` |
| **`@mobile-dev-agent`** | `/android-app` | Local Android SDK | Push a `feature/mobile` |
| **`@devops-agent`** | `/deploy`, `/docker`, `.github/workflows`, `/scripts`, `nginx.conf` | VPS SSH / Staging | Push a `feature/devops` |
| **`@qa-security-agent`** | `/tests`, `/e2e`, `/cypress`, `/qa` | Container Dev / Staging | Push a `feature/qa` |
| **`@security-agent`** | `/security`, `/docs/security`, `/docs/audits/security` (+ solo lectura del repo) | Local / Staging (sin prod) | Push a `feature/security` |
| **`@auditor-agent`** | Todo el repositorio (solo lectura) + `/docs/audits` | VPS Staging / Prod | Approval / Merge a `main` |

> La configuración operativa de permisos vive en `.opencode/agents/*.md` y `opencode.jsonc`. Esta matriz es el resumen de gobernanza; los estándares comunes están en `docs/engineering-standards.md`.

# **5.3 Protocolo de Seguridad, Auditoría y Control Final (`@security-agent` + `@auditor-agent`)**

El agente **`@security-agent`** es el responsable de la seguridad del proyecto y actúa como **gate de seguridad vinculante**: ejecuta y verifica pruebas de seguridad, SAST/DAST, OWASP Top 10, secretos, dependencias, TLS, cabeceras y rate limiting, y emite `VEREDICTO DE SEGURIDAD: APROBADO | RECHAZADO` en `docs/audits/security/`. Cualquier hallazgo CRÍTICO o ALTO bloquea producción.

El agente **`@auditor-agent`** actúa como el guardián estricto del SDD antes del paso a producción (*Gatekeeper*). Ningún cambio se despliega en la rama `main` ni en el entorno de producción del VPS sin el veredicto favorable del `@security-agent` y la firma digital y reporte de aprobación del `@auditor-agent`.\[ Agentes de Dev \] \---\> Pull Request \---\> \[ @security-agent \] \---\> Pass \---\> \[ @auditor-agent \] \---\> Pass \---\> Merge a Main / Deploy VPS

                                                 |

                                               Fail

                                                 v

                                        Rechazo con Log de Errores

## **Checklist Obligatorio de Auditoría Pre-Producción**

1. **Verificación SDD:** El código implementado se ajusta al 100% con los documentos de especificación. Sin endpoints indocumentados. Cada cambio referencia su `RF-xxx` y `T-xxx`.  
2. **Análisis de Seguridad (SAST):** Ausencia de credenciales expuestas en código (`.env` verificado), protección contra SQL Injection (SQLAlchemy parametrizado), XSS y CSRF activados en FastAPI/Next.js.  
3. **Uso Eficiente de Recursos en VPS (Hostinger):**  
   * Uso de memoria RAM total del stack en reposo \$\< 3.5 \\text{ GB}\$.  
   * Consultas a base de datos optimizadas con índices PostGIS (tiempo de respuesta \$\< 80\\text{ms}\$ en percentile 95).  
   * Estrategia de rotación de logs activa para evitar saturación de los 100 GB NVMe.  
4. **Resiliencia Mobile:** La app Android procesa transacciones sin conexión a internet y sincroniza sin duplicar registros al recuperar señal.  
5. **Cobertura de Tests:** Mínimo 80% de cobertura en tests unitarios e integración en Backend (`pytest`) y Frontend/Mobile.
6. **Memoria y Progreso:** `Memory.md` actualizado y ≤ 50 líneas; `task.md` coherente con el código y con `docs/specs/INDEX.md`.
7. **Gobernanza de Agentes:** Se respetaron los permisos de `.opencode/agents/*.md` y `opencode.jsonc`; no se modificó la configuración sin aprobación.
8. **Aprobación de Seguridad:** Existe `VEREDICTO DE SEGURIDAD: APROBADO` del `@security-agent` con evidencia, sin hallazgos CRÍTICOS ni ALTOS abiertos y con el reporte en `docs/audits/security/`.

---

# **6\. Mantenimiento y Respaldos**

# **6.1 Política de Backups (VPS NVMe & External Storage)**

* **Base de Datos PostgreSQL:** Snapshot diario automatizado a las 02:00 UTC vía `pg_dumpall`, comprimido con ZSTD y subido a almacenamiento S3 externo. Retención de 7 días locales en NVMe y 30 días en S3.  
* **Volúmenes Redis:** Persistencia RDB procesada cada 6 horas.  
* **Archivos de Log:** Rotación semanal mediante `logrotate` limitando el tamaño máximo acumulado a 5 GB.

# **6.2 Monitorización y Alertamiento**

* Uso de **Netdata / Prometheus \+ Grafana** ligero instalado en contenedor para alertas de uso de vCPU (\>85% durante 5 min) y RAM (\>90%).  
* Notificaciones críticas enviadas vía Webhook a canal privado de Discord / Slack de la Squad de Agentes.


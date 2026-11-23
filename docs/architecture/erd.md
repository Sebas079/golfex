---
title: ERD — GoFlex Platform (Recepción y escaneo)
status: published
version: 1.0.0
owner: "@architect-agent"
derived_from: ["SPEC-001"]
created: 2026-10-31
updated: 2026-10-31
---

# ERD — Modelo de datos de recepción

> Artefacto derivado de `docs/specs/SPEC-001-recepcion-y-escaneo/spec.md`
> (aprobada, v1.0.0). Modela **solo** lo que SPEC-001 exige. Todo lo demás queda
> en la sección [Diferido](#9-diferido).

- **Motor:** PostgreSQL 16 (PostGIS disponible en el clúster, ver §6).
- **Alcance:** entidades mínimas `users`, `clients`, `packages`, `receptions`.
- **Convenciones:** identificadores y nombres de columnas en inglés; comentarios
  y documentación en español. Fechas en `timestamptz` (UTC en servidor).

## 1. Diagrama entidad-relación

```mermaid
erDiagram
    USER ||--o{ RECEPTION : "registra"
    CLIENT |o--o{ PACKAGE : "es titular de"
    PACKAGE ||--o{ RECEPTION : "tiene ingresos"
    RECEPTION |o--o| RECEPTION : "duplicado de"

    USER {
        uuid id PK
        text username "único"
        text display_name
        boolean is_active
        timestamptz created_at
    }

    CLIENT {
        uuid id PK
        text client_kind "regular | external | generic"
        text name
        text external_id "sender_id de Mercado Libre; único cuando no es nulo"
        timestamptz created_at
        timestamptz updated_at
    }

    PACKAGE {
        uuid id PK
        text tracking_code "único"
        text ml_id "id del QR; único cuando no es nulo"
        uuid client_id FK "nulo = paquete externo sin asociar"
        text recipient_name
        text address
        text phone
        integer weight_grams
        numeric length_cm
        numeric width_cm
        numeric height_cm
        text description
        text hash_code "almacenado, no validado (RF-015)"
        text security_digit "almacenado, no validado (RF-015)"
        text status "received"
        timestamptz created_at
        timestamptz updated_at
    }

    RECEPTION {
        uuid id PK
        uuid package_id FK
        uuid user_id FK
        timestamptz occurred_at "RF-013"
        timestamptz created_at
        text source "qr | manual"
        boolean duplicate_confirmed "RF-005/RF-006"
        uuid previous_reception_id FK "ingreso anterior (RF-006)"
    }
```

### 1.1 Por qué no hay `PackageEvent`

El historial que exige SPEC-001 es el **historial de ingresos** (RF-006), y se
modela con `receptions`, que es *append-only* y se auto-referencia con
`previous_reception_id`. Un log genérico de eventos de estado (`PackageEvent`)
no aporta nada a esta spec: el único estado definido es `received`, y los
cambios de estado posteriores (clasificación, despacho, entrega) pertenecen a
SPEC-002/SPEC-003/SPEC-004. Crearlo ahora obligaría a inventar tipos de evento,
payload y reglas de retención no especificadas. Se evaluará en la spec que
introduzca la cadena de custodia (SPEC-003).

## 2. `users`

Mínimo técnico para satisfacer RF-013 (quién realizó el ingreso). SPEC-001 no
define autenticación, credenciales ni roles: eso es SPEC-006. Las columnas
marcadas como *provisional* no son contrato definitivo y SPEC-006 las ampliará
(hash de contraseña, roles, estado de bloqueo, refresh tokens).

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `username` | `text` | NO | `uq_users_username` (UNIQUE) | — | Identificador de login. Provisional (SPEC-006). |
| `display_name` | `text` | NO | `CHECK (btrim(display_name) <> '')` | — | Nombre visible en la auditoría del ingreso. |
| `is_active` | `boolean` | NO | | `true` | Provisional (SPEC-006). |
| `created_at` | `timestamptz` | NO | | `now()` | |

## 3. `clients`

Cubre RF-003 (asociación por `sender_id`), RF-004 (paquete externo) y RF-011
(cliente externo reutilizable por ID o genérico `EXTERNO`).

`client_kind` distingue los tres casos que la spec nombra:

| Valor | Significado | `external_id` | Regla |
|-------|-------------|---------------|-------|
| `regular` | Cliente dado de alta en el sistema (p. ej. Mercado Libre). | Obligatorio en la práctica | Se resuelve por `sender_id` (RF-003). |
| `external` | Cliente externo creado durante una carga manual o por asociación posterior; **reutilizable** por su ID (RF-011). | Obligatorio | Único por `external_id`. |
| `generic` | Cliente genérico `EXTERNO`, usado cuando la carga manual no provee ID (RF-011). | Debe ser `NULL` | Existe como máximo una fila. |

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `client_kind` | `client_kind` (enum) | NO | `CHECK` implícito del enum | `'external'` | Enum: `regular`, `external`, `generic`. |
| `name` | `text` | NO | `CHECK (btrim(name) <> '')` | — | Nombre del cliente (RF-009, RF-011). |
| `external_id` | `text` | SÍ | `uq_clients_external_id` (UNIQUE parcial) | `NULL` | `sender_id` de Mercado Libre o ID ingresado a mano. |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | |

Constraints adicionales:

- `uq_clients_external_id`: `UNIQUE (external_id) WHERE external_id IS NOT NULL`
  — garantiza que el cliente externo sea reutilizable y no se duplique
  (RF-011). Unicidad parcial porque `NULL` se repite (cliente genérico).
- `uq_clients_single_generic`: `UNIQUE (client_kind) WHERE client_kind = 'generic'`
  — fuerza la existencia de una única fila `EXTERNO`.
- `chk_clients_generic_without_external_id`:
  `CHECK (client_kind <> 'generic' OR external_id IS NULL)`.
- `chk_clients_external_id_not_blank`:
  `CHECK (external_id IS NULL OR btrim(external_id) <> '')`.
- `chk_clients_external_requires_id`:
  `CHECK (client_kind <> 'external' OR external_id IS NOT NULL)` — un cliente
  externo creado por RF-011 siempre tiene ID; sin ID se usa el genérico.

## 4. `packages`

Cubre RF-001, RF-002, RF-004, RF-010, RF-011, RF-015 y el estado del paquete.

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | Identificador interno. |
| `tracking_code` | `text` | NO | `uq_packages_tracking_code` (UNIQUE) | — | Código que se muestra al operador (RF-001, RF-010, RF-014). |
| `ml_id` | `text` | SÍ | `uq_packages_ml_id` (UNIQUE parcial) | `NULL` | `id` del QR de Mercado Libre (RF-002). `NULL` en paquetes cargados a mano. |
| `client_id` | `uuid` | SÍ | FK → `clients(id)` `ON DELETE RESTRICT` | `NULL` | `NULL` = paquete externo sin asociar (RF-004). |
| `recipient_name` | `text` | SÍ | `CHECK (recipient_name IS NULL OR btrim(recipient_name) <> '')` | `NULL` | Obligatorio en carga manual (RF-010); el QR no lo provee. |
| `address` | `text` | SÍ | idem | `NULL` | Obligatorio en carga manual (RF-010). |
| `phone` | `text` | SÍ | idem | `NULL` | Obligatorio en carga manual (RF-010). Sin índice ni búsqueda. |
| `weight_grams` | `integer` | SÍ | `CHECK (weight_grams IS NULL OR weight_grams > 0)` | `NULL` | Opcional (RF-010). Entero en gramos. |
| `length_cm` | `numeric(6,1)` | SÍ | `CHECK (> 0)` | `NULL` | Opcional (RF-010). |
| `width_cm` | `numeric(6,1)` | SÍ | `CHECK (> 0)` | `NULL` | Opcional (RF-010). |
| `height_cm` | `numeric(6,1)` | SÍ | `CHECK (> 0)` | `NULL` | Opcional (RF-010). |
| `description` | `text` | SÍ | — | `NULL` | Opcional (RF-010). |
| `hash_code` | `text` | SÍ | — | `NULL` | RF-015: se almacena, no se valida en recepción. |
| `security_digit` | `text` | SÍ | — | `NULL` | RF-015: se almacena, no se valida. `text` para conservar ceros a la izquierda. |
| `status` | `text` | NO | `CHECK (status IN ('received'))` | `'received'` | Ver §4.1. |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | |

Constraints adicionales:

- `chk_packages_tracking_code_not_blank`:
  `CHECK (btrim(tracking_code) <> '')`.
- `uq_packages_ml_id`: `UNIQUE (ml_id) WHERE ml_id IS NOT NULL` — un envío de
  Mercado Libre corresponde a un único paquete; los paquetes manuales no tienen
  `ml_id`.

### 4.1 Sobre `status`

SPEC-001 solo define el hecho de que el paquete **ingresó**: valor único
`received`. Se implementa como `text` + `CHECK` (no como enum nativo) porque
SPEC-002/003/004 ampliarán el conjunto de estados y `ALTER TYPE ... ADD VALUE`
no es transaccional en PostgreSQL 16, mientras que recrear un `CHECK` sí lo es.
El valor inicial de un paquete manual también es `received` (RF-008/RF-010).

### 4.2 Código de seguimiento en paquetes con QR

**Decisión:** en una recepción por QR, `tracking_code` toma el valor del `id`
del QR y se copia además en `ml_id`. Motivo: RF-001/RF-014 exigen mostrar "el
código del paquete" y el QR solo aporta `id`; mantener dos códigos distintos
para el mismo paquete obligaría al operador a elegir cuál mostrar. Ambos campos
tienen unicidad parcial/global, de modo que el escaneo repetido del mismo QR se
detecta por cualquiera de los dos caminos. En paquetes manuales `ml_id` queda
`NULL` y `tracking_code` es el código ingresado (RF-010).

### 4.3 Unidades de peso y medidas

**Decisión:** `weight_grams` en gramos (entero) y `length_cm`/`width_cm`/
`height_cm` en centímetros con un decimal. SPEC-001 no fija unidades; se eligen
unidades canónicas para evitar ambigüedad y errores de redondeo de `float`. La
conversión y el etiquetado de unidades son responsabilidad de la capa de API/UI.

## 5. `receptions`

Cubre RF-005, RF-006, RF-007, RF-013 y RF-014. Es la tabla de auditoría del
ingreso y es **append-only**.

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `package_id` | `uuid` | NO | FK → `packages(id)` `ON DELETE RESTRICT` | — | |
| `user_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Quién registró el ingreso (RF-013). |
| `occurred_at` | `timestamptz` | NO | `idx_receptions_occurred_at` | `now()` | Fecha y hora del ingreso (RF-013). Generada en servidor, nunca por el cliente. |
| `created_at` | `timestamptz` | NO | | `now()` | Momento de persistencia; permite detectar latencia o reintentos. |
| `source` | `reception_source` (enum) | NO | Enum `qr` \| `manual` | — | Origen del ingreso (RF-001 vs RF-008/RF-010). |
| `duplicate_confirmed` | `boolean` | NO | `chk_receptions_duplicate_link` | `false` | `true` = el operador confirmó el reingreso (RF-005/RF-006). |
| `previous_reception_id` | `uuid` | SÍ | FK compuesta → `receptions(id, package_id)` `ON DELETE RESTRICT` | `NULL` | Ingreso anterior que se conserva (RF-006). |

Constraints adicionales:

- `uq_receptions_first_per_package`:
  `UNIQUE (package_id) WHERE duplicate_confirmed = false` — **un único ingreso
  "original" por paquete**. Es además el mecanismo de concurrencia: si dos
  operadores escanean el mismo paquete a la vez, ambos ven "no existe", ambos
  intentan insertar y PostgreSQL rechaza el segundo con violación de unicidad;
  el servicio lo traduce a `409` con la advertencia de duplicado (RF-005, caso
  límite de dos operadores simultáneos). No se usa `SELECT ... FOR UPDATE`
  sobre `packages` porque la condición de carrera es sobre `receptions`.
- `chk_receptions_duplicate_link`:
  `CHECK ((duplicate_confirmed AND previous_reception_id IS NOT NULL) OR (NOT duplicate_confirmed AND previous_reception_id IS NULL))`
  — un ingreso confirmado como duplicado siempre apunta al anterior (RF-006), y
  el original nunca apunta a nadie.
- `uq_receptions_id_package`: `UNIQUE (id, package_id)` — soporta la FK
  compuesta y garantiza que `previous_reception_id` pertenezca **al mismo
  paquete**, evitando cadenas cruzadas entre paquetes.
- `chk_receptions_previous_not_self`: `CHECK (previous_reception_id <> id)`.

### 5.1 Historial de duplicados (RF-006)

Cada confirmación de duplicado inserta una fila nueva con
`duplicate_confirmed = true` y `previous_reception_id` apuntando al ingreso
vigente anterior. El ingreso anterior **no se modifica ni se borra**: el
historial completo del paquete es `SELECT ... FROM receptions WHERE package_id = $1 ORDER BY occurred_at, created_at`.
Un rechazo (RF-007) no inserta ni modifica nada.

## 6. Índices y constraints

### 6.1 Índices

| Índice | Tabla | Definición | Propósito |
|--------|-------|------------|-----------|
| `uq_users_username` | `users` | `UNIQUE (username)` | Login (provisional, SPEC-006). |
| `uq_clients_external_id` | `clients` | `UNIQUE (external_id) WHERE external_id IS NOT NULL` | Resolver cliente por `sender_id` (RF-003) y reutilizar externos (RF-011). |
| `uq_clients_single_generic` | `clients` | `UNIQUE (client_kind) WHERE client_kind = 'generic'` | Un único `EXTERNO`. |
| `idx_clients_name_trgm` | `clients` | `GIN (name gin_trgm_ops)` | Búsqueda por nombre (RF-009) con `ILIKE '%texto%'` sin *seq scan*. Requiere extensión `pg_trgm`. |
| `uq_packages_tracking_code` | `packages` | `UNIQUE (tracking_code)` | Detección de duplicados por código (RF-005) y consulta `GET /packages?tracking_code=`. |
| `uq_packages_ml_id` | `packages` | `UNIQUE (ml_id) WHERE ml_id IS NOT NULL` | Duplicados por `id` de QR (RF-005). |
| `idx_packages_client_id` | `packages` | `BTREE (client_id)` | Paquetes por cliente (RF-003/RF-009, listados y BI). |
| `idx_packages_created_at` | `packages` | `BTREE (created_at DESC)` | Orden por defecto de listados. |
| `idx_receptions_package_occurred` | `receptions` | `BTREE (package_id, occurred_at DESC)` | Historial de ingresos de un paquete (RF-006/RF-014). |
| `idx_receptions_user_occurred` | `receptions` | `BTREE (user_id, occurred_at DESC)` | Auditoría por operador (RF-013, H4). |
| `idx_receptions_occurred_at` | `receptions` | `BTREE (occurred_at DESC)` | Auditoría por rango de fechas (RF-013). |

Notas:

- La búsqueda por **ID de cliente** no necesita índice propio: `external_id` ya
  tiene índice único y `id` es la PK.
- `phone`, `address`, `hash_code` y `security_digit` no se indexan: SPEC-001 no
  define búsquedas por esos campos.

### 6.2 Extensiones

| Extensión | Necesaria en SPEC-001 | Uso |
|-----------|----------------------|-----|
| `pgcrypto` | Sí | `gen_random_uuid()` (alternativa nativa disponible en PG 16). |
| `pg_trgm` | Sí (búsqueda por nombre) | Índice GIN para `ILIKE` de RF-009. |
| `postgis` | **No** | Habilitada a nivel de clúster según `PLAN.md` §2.2, pero SPEC-001 no crea ni consulta datos espaciales. |

### 6.3 PostGIS: qué lo requiere y qué no

SPEC-001 **no usa geolocalización**: el QR de Mercado Libre no trae coordenadas
y la ubicación física del paquete (zona/rack) está explícitamente fuera de
alcance. Por lo tanto:

- No se crean columnas `geography`/`geometry`.
- No se crean índices GiST.
- No hay consultas `ST_*` en este módulo.
- El umbral de p95 < 80 ms para consultas PostGIS no aplica a esta spec; aplica
  el p95 ≤ 2 s del escaneo.

Las columnas espaciales se incorporarán en la spec que defina ruteo y
geolocalización (SPEC-003/SPEC-004), con su propio ERD.

## 7. Integridad y auditoría (RF-013)

1. **Append-only:** `receptions` no admite `UPDATE` ni `DELETE` desde el rol de
   aplicación. Se implementa con `REVOKE UPDATE, DELETE ON receptions FROM app_role`
   y, como defensa en profundidad, un trigger `BEFORE UPDATE OR DELETE` que lanza
   excepción. Cualquier corrección se hace por un nuevo ingreso (RF-006).
2. **Atribución obligatoria:** `user_id` es `NOT NULL` y proviene del token JWT,
   nunca del cuerpo de la petición. Sin usuario autenticado no hay ingreso.
3. **Tiempo de servidor:** `occurred_at` y `created_at` se generan en la base o
   en el servidor con reloj único; el cliente no puede fijarlos.
4. **Decisión de duplicado auditada:** `duplicate_confirmed` +
   `previous_reception_id` + `user_id` + `occurred_at` reconstruyen quién
   confirmó qué y cuándo. Un rechazo (RF-007) no deja rastro en la base: solo
   queda el `correlation_id` del `409` en los logs.
5. **Borrados:** todas las FK usan `ON DELETE RESTRICT`. No se puede borrar un
   cliente, un usuario o un paquete con historia de ingresos; preserva RF-006 y
   la trazabilidad exigida por el auditor.
6. **Datos sensibles:** `hash_code` y `security_digit` no se registran en logs ni
   en mensajes de error (NFR de SPEC-001) y no se devuelven en las respuestas de
   lectura de este contrato (ver `openapi.yaml`, §Diferido).
7. **Minimización:** `phone` y `address` se almacenan porque RF-010 los exige
   para la carga manual; no se indexan ni se exponen en listados.

## 8. Trazabilidad RF → modelo

| RF | Elemento del modelo |
|----|---------------------|
| RF-001 | `packages.tracking_code` + `receptions` (fila con `source = 'qr'`, `occurred_at`) |
| RF-002 | `packages.ml_id` (QR `id`) y `clients.external_id` (QR `sender_id`) |
| RF-003 | `packages.client_id` resuelto por `clients.external_id` |
| RF-004 | `packages.client_id = NULL` + `POST /packages/{id}/associate-client` |
| RF-005 | `uq_packages_tracking_code`, `uq_packages_ml_id`, `uq_receptions_first_per_package` |
| RF-006 | `receptions.duplicate_confirmed` + `previous_reception_id` (append-only) |
| RF-007 | Ausencia de fila: el rechazo no ejecuta `INSERT` ni `UPDATE` |
| RF-008 | `receptions.source = 'manual'` |
| RF-009 | `clients.name` + `idx_clients_name_trgm`; `clients.external_id` |
| RF-010 | `tracking_code`, `recipient_name`, `address`, `phone` NOT NULL en la capa de API; `weight_grams`, `*_cm`, `description` opcionales |
| RF-011 | `clients.client_kind = 'external'` (único por `external_id`) y `'generic'` (`EXTERNO`) |
| RF-012 | Rechazo en la capa de API (`422`); no se crea `package` ni `reception` |
| RF-013 | `receptions.user_id`, `occurred_at`, `created_at` + §7 |
| RF-014 | Respuesta de `POST /receptions/*` con `tracking_code` y cliente |
| RF-015 | `packages.hash_code`, `packages.security_digit` |

## 9. Diferido

No se modela aquí porque SPEC-001 no lo define:

- **Autenticación, credenciales y RBAC** (`users` es mínimo provisional):
  SPEC-006.
- **Zona, rack y ubicación física del paquete:** fuera de alcance explícito de
  SPEC-001; SPEC-002.
- **Estados posteriores a `received` y cadena de custodia / `PackageEvent`:**
  SPEC-002/SPEC-003.
- **Datos del destinatario en paquetes con QR:** el QR no los provee y SPEC-001
  no los exige; quedan `NULL` hasta que otra spec los defina.
- **Validación de `security_digit` en la entrega (PoD):** fuera de alcance de
  SPEC-001; SPEC-004.
- **Multi-tenant / multi-hub:** diferido a post-MVP (`docs/MVP.md` §4).
- **Log de intentos de duplicado rechazados:** si el negocio exige persistirlos,
  requiere una spec nueva.
- **Datos de clientes de Mercado Libre** (razón social, contacto, tarifas):
  SPEC-007 o el alta de clientes, que SPEC-001 deja fuera de alcance.

## Historial de cambios

| Versión | Fecha | Autor | Cambio |
|---------|-------|-------|--------|
| 1.0.0 | 2026-10-31 | @architect-agent | Publicación inicial derivada de SPEC-001 (aprobada v1.0.0) |

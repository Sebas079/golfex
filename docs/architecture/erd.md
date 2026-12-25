---
title: ERD — GoFlex Platform (Recepción, acceso y clasificación)
status: published
version: 2.0.0
owner: "@architect-agent"
derived_from: ["SPEC-001", "SPEC-006", "SPEC-002"]
created: 2026-10-31
updated: 2026-12-25
---

# ERD — Modelo de datos de recepción, acceso y clasificación

> Artefacto derivado de `docs/specs/SPEC-001-recepcion-y-escaneo/spec.md`,
> `docs/specs/SPEC-006-acceso-y-roles/spec.md` y
> `docs/specs/SPEC-002-clasificacion-y-ubicacion/spec.md` (todas aprobadas,
> v1.0.0). Modela **solo** lo que esas specs exigen. Todo lo demás queda en la
> sección [Diferido](#13-diferido).

- **Motor:** PostgreSQL 16 (PostGIS disponible en el clúster, ver §10.3).
- **Alcance:** `users`, `clients`, `packages`, `receptions` (SPEC-001);
  `auth_sessions`, `refresh_tokens`, `security_events` (SPEC-006); `zones`,
  `racks`, `postal_code_rules`, `classification_history` y la ampliación de
  `packages` (SPEC-002).
- **Convenciones:** identificadores y nombres de columnas en inglés; comentarios
  y documentación en español. Fechas en `timestamptz` (UTC en servidor). Los
  tipos enum de PostgreSQL son la referencia del modelo; la implementación
  puede materializarlos como `VARCHAR` + `CHECK` (como en la migración 0001)
  sin cambiar el contrato.

## 1. Diagrama entidad-relación

```mermaid
erDiagram
    USER ||--o{ RECEPTION : "registra"
    USER ||--o{ AUTH_SESSION : "inicia"
    USER ||--o{ SECURITY_EVENT : "protagoniza (si existe)"
    USER ||--o{ CLASSIFICATION_HISTORY : "clasifica o reubica"
    USER ||--o{ ZONE : "crea o modifica"
    USER ||--o{ RACK : "crea o modifica"
    USER ||--o{ POSTAL_CODE_RULE : "crea o modifica"
    CLIENT |o--o{ PACKAGE : "es titular de"
    PACKAGE ||--o{ RECEPTION : "tiene ingresos"
    RECEPTION |o--o| RECEPTION : "duplicado de"
    AUTH_SESSION ||--o{ REFRESH_TOKEN : "emite"
    REFRESH_TOKEN |o--o| REFRESH_TOKEN : "rota a"
    ZONE ||--o{ RACK : "contiene"
    ZONE ||--o{ POSTAL_CODE_RULE : "agrupa rango de CP"
    PACKAGE ||--o{ CLASSIFICATION_HISTORY : "historial de ubicación"
    PACKAGE }o--o| ZONE : "zona vigente"
    PACKAGE }o--o| RACK : "rack vigente"

    USER {
        uuid id PK
        text username "único normalizado"
        text username_normalized "lower(btrim(username)) único"
        text display_name
        user_role role "operador | supervisor | repartidor | admin"
        text password_hash "Argon2id; nunca se expone"
        boolean must_change_password
        boolean is_active
        integer failed_attempts
        timestamptz failed_attempt_window_started_at
        timestamptz locked_until
        timestamptz created_at
        timestamptz updated_at
    }

    AUTH_SESSION {
        uuid id PK
        uuid user_id FK
        auth_channel channel "web | android"
        bytea csrf_token_hash "solo canal web"
        timestamptz created_at
        timestamptz absolute_expires_at "7d web / 30d android"
        timestamptz revoked_at
    }

    REFRESH_TOKEN {
        uuid id PK
        uuid session_id FK
        bytea token_hash "único; no reversible"
        timestamptz issued_at
        timestamptz expires_at
        timestamptz used_at
        timestamptz revoked_at
        uuid replaced_by_id FK
    }

    SECURITY_EVENT {
        uuid id PK
        timestamptz occurred_at
        uuid user_id FK "nulo si no hay usuario interno"
        text action
        text result "success | failure | rejected"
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
        text postal_code "4 dígitos; nulo hasta clasificar"
        uuid current_zone_id FK "ubicación vigente"
        uuid current_rack_id FK "ubicación vigente"
        text status "received | classified"
        integer version "concurrencia optimista"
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

    ZONE {
        uuid id PK
        text name
        boolean is_active
        uuid created_by_id FK
        uuid updated_by_id FK
        timestamptz created_at
        timestamptz updated_at
    }

    RACK {
        uuid id PK
        uuid zone_id FK
        text code
        boolean is_active
        uuid created_by_id FK
        uuid updated_by_id FK
        timestamptz created_at
        timestamptz updated_at
    }

    POSTAL_CODE_RULE {
        uuid id PK
        uuid zone_id FK
        text postal_code_from "4 dígitos; inclusive"
        text postal_code_to "4 dígitos; inclusive"
        boolean is_active
        uuid created_by_id FK
        uuid updated_by_id FK
        timestamptz created_at
        timestamptz updated_at
    }

    CLASSIFICATION_HISTORY {
        uuid id PK
        uuid package_id FK
        uuid user_id FK
        timestamptz occurred_at "reloj del servidor"
        timestamptz created_at
        text postal_code_previous
        text postal_code_new
        uuid zone_previous_id FK
        uuid zone_new_id FK
        uuid rack_previous_id FK
        uuid rack_new_id FK
        uuid suggested_zone_id FK
        boolean is_override
        text reason
        uuid previous_history_id FK
    }
```

### 1.1 Por qué no hay `PackageEvent`

El historial que exige SPEC-001 es el **historial de ingresos** (RF-006), y se
modela con `receptions`, que es *append-only* y se auto-referencia con
`previous_reception_id`. SPEC-002 exige además un historial propio de
clasificación/ubicación, que se modela con `classification_history` (§9), también
*append-only* y separado de `receptions` tal como la spec decide. Sigue sin
existir un log genérico de eventos de estado (`PackageEvent`): los cambios de
estado de despacho, custodia y entrega pertenecen a SPEC-003/SPEC-004, y
crearlos ahora obligaría a inventar tipos de evento, payload y reglas de
retención no especificadas. Los eventos de seguridad (`security_events`, §7)
son de otro dominio (SPEC-006) y no son eventos de paquete.

## 2. `users`

Cubre RF-013 de SPEC-001 (quién realizó el ingreso) y la ampliación definitiva
de SPEC-006: credenciales, rol, bloqueo por intentos fallidos, cambio
obligatorio de contraseña y conservación sin borrado físico. Las columnas
marcadas antes como *provisional* quedan fijadas por SPEC-006.

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | Identificador interno usado en sesiones, historial y eventos. |
| `username` | `text` | NO | `chk_users_username_not_blank` | — | Identificador de login tal como se ingresó (RF-007). |
| `username_normalized` | `text` | NO | `uq_users_username_normalized` (UNIQUE) | generado: `lower(btrim(username))` | Columna generada (`GENERATED ALWAYS AS ... STORED`). Unicidad y comparación sin distinguir mayúsculas ni espacios exteriores (RF-007, RF-037). |
| `display_name` | `text` | NO | `chk_users_display_name_not_blank` | — | Nombre visible en la auditoría del ingreso y de la interfaz (RF-038, RF-039). |
| `role` | `user_role` (enum) | NO | Enum `operador` \| `supervisor` \| `repartidor` \| `admin` | — | Exactamente un rol MVP (RF-029). Ningún otro valor es válido (RF-038). |
| `password_hash` | `text` | NO | — | — | Hash Argon2id (RF-004). Nunca se expone en API, logs ni eventos (RF-039, RF-068). |
| `must_change_password` | `boolean` | NO | | `false` | `true` tras restablecimiento por `admin`; restringe capacidades hasta completar el cambio (RF-049, RF-051, RF-052). |
| `is_active` | `boolean` | NO | | `true` | Alta como activa (RF-036); desactivar impide login y revoca sesiones (RF-041); reactivar habilita login (RF-042). |
| `failed_attempts` | `integer` | NO | `chk_users_failed_attempts_non_negative` | `0` | Intentos fallidos consecutivos dentro de la ventana vigente (RF-022, RF-026, RF-027). |
| `failed_attempt_window_started_at` | `timestamptz` | SÍ | — | `NULL` | Inicio de la ventana móvil de 15 minutos del conteo actual (RF-022, RF-025). `NULL` si no hay intentos contabilizados. |
| `locked_until` | `timestamptz` | SÍ | — | `NULL` | Fin del bloqueo temporal de 15 minutos (RF-023, RF-024). Bloqueado si `locked_until > now()`. |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | Actualizado en cada cambio de nombre, rol, contraseña, estado o bloqueo. |

Constraints adicionales:

- `uq_users_username_normalized`:
  `UNIQUE (username_normalized)` — reemplaza el `UNIQUE (username)` provisional
  de SPEC-001. Impide altas duplicadas variando mayúsculas o con espacios
  exteriores (RF-007, RF-037) y es la base de la búsqueda de login.
- `chk_users_username_not_blank`: `CHECK (btrim(username) <> '')`.
- `chk_users_display_name_not_blank`: `CHECK (btrim(display_name) <> '')`
  (RF-038).
- `chk_users_failed_attempts_non_negative`: `CHECK (failed_attempts >= 0)`.
- El enum `user_role` restringe el rol a los cuatro valores MVP (RF-029).

Decisiones técnicas:

- **Bloqueo atómico (RF-022..RF-028):** el conteo y el bloqueo se ejecutan en
  una única transacción con la fila del usuario bloqueada (`SELECT ... FOR
  UPDATE` o `UPDATE` condicional). Si el último intento alcanza 5, se fija
  `locked_until = now() + interval '15 minutes'` en la misma operación, de modo
  que intentos concurrentes no superan el umbral sin bloquear (RF-028). Un login
  exitoso, la expiración del bloqueo o el desbloqueo por `admin` reinician
  `failed_attempts = 0`, `failed_attempt_window_started_at = NULL` y
  `locked_until = NULL` (RF-025, RF-026, RF-027).
- **Ventana de 15 minutos (RF-022):** si no hay ventana abierta o la ventana ya
  superó los 15 minutos, el siguiente fallo abre una ventana nueva con conteo 1.
  Mientras la cuenta esté bloqueada (`locked_until > now()`) el intento se
  rechaza con el mensaje genérico de credenciales inválidas (RF-024).
- **Límite de tasa por IP:** los 30 intentos por minuto por dirección IP son
  telemetría efímera de borde y viven en Redis (según `PLAN.md` §2.2), no en el
  modelo relacional.
- **Sin borrado físico (RF-043):** los usuarios desactivados se conservan y las
  FK desde `receptions`, `classification_history`, `security_events`,
  `zones`, `racks`, `postal_code_rules`, `auth_sessions` usan
  `ON DELETE RESTRICT`.
- **Rol efectivo en cada petición (RF-033, RF-034):** la autorización lee
  `role` desde la fila del usuario en cada petición; un cambio de rol aplica en
  la siguiente petición del usuario.
- **Primer `admin` (RF-047, RF-048):** se crea con los mismos campos mediante la
  operación de plataforma fuera de la API pública; no existe una tabla ni un
  endpoint público de inicialización.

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

Cubre SPEC-001 (RF-001, RF-002, RF-004, RF-010, RF-011, RF-015 y el estado del
paquete) y la ampliación de SPEC-002: código postal de destino, estado
`classified`, ubicación vigente y versión para concurrencia optimista.

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | Identificador interno. |
| `tracking_code` | `text` | NO | `uq_packages_tracking_code` (UNIQUE) | — | Código que se muestra al operador (SPEC-001 RF-001, RF-010, RF-014). |
| `ml_id` | `text` | SÍ | `uq_packages_ml_id` (UNIQUE parcial) | `NULL` | `id` del QR de Mercado Libre (SPEC-001 RF-002). `NULL` en paquetes cargados a mano. |
| `client_id` | `uuid` | SÍ | FK → `clients(id)` `ON DELETE RESTRICT` | `NULL` | `NULL` = paquete externo sin asociar (SPEC-001 RF-004). |
| `recipient_name` | `text` | SÍ | `CHECK (recipient_name IS NULL OR btrim(recipient_name) <> '')` | `NULL` | Obligatorio en carga manual (SPEC-001 RF-010); el QR no lo provee. |
| `address` | `text` | SÍ | idem | `NULL` | Obligatorio en carga manual (SPEC-001 RF-010). |
| `phone` | `text` | SÍ | idem | `NULL` | Obligatorio en carga manual (SPEC-001 RF-010). Sin índice ni búsqueda. |
| `weight_grams` | `integer` | SÍ | `CHECK (weight_grams IS NULL OR weight_grams > 0)` | `NULL` | Opcional (SPEC-001 RF-010). Entero en gramos. |
| `length_cm` | `numeric(6,1)` | SÍ | `CHECK (> 0)` | `NULL` | Opcional (SPEC-001 RF-010). |
| `width_cm` | `numeric(6,1)` | SÍ | `CHECK (> 0)` | `NULL` | Opcional (SPEC-001 RF-010). |
| `height_cm` | `numeric(6,1)` | SÍ | `CHECK (> 0)` | `NULL` | Opcional (SPEC-001 RF-010). |
| `description` | `text` | SÍ | — | `NULL` | Opcional (SPEC-001 RF-010). |
| `hash_code` | `text` | SÍ | — | `NULL` | SPEC-001 RF-015: se almacena, no se valida en recepción. |
| `security_digit` | `text` | SÍ | — | `NULL` | SPEC-001 RF-015: se almacena, no se valida. `text` para conservar ceros a la izquierda. |
| `postal_code` | `text` | SÍ | `chk_packages_postal_code_format` | `NULL` | Código postal de destino de 4 dígitos numéricos; `NULL` hasta clasificar. Se guarda como `text` para conservar ceros a la izquierda (SPEC-002 RF-008, RF-009, RF-010, RF-022, RF-048). |
| `current_zone_id` | `uuid` | SÍ | FK → `zones(id)` `ON DELETE RESTRICT` | `NULL` | Zona de la ubicación vigente; `NULL` en `received` (SPEC-002 RF-017, RF-026). |
| `current_rack_id` | `uuid` | SÍ | FK compuesta → `racks(id, zone_id)` `ON DELETE RESTRICT` | `NULL` | Rack de la ubicación vigente; pertenece a `current_zone_id` (SPEC-002 RF-015, RF-016, RF-017, RF-026). |
| `status` | `text` | NO | `chk_packages_status_supported` | `'received'` | Ver §4.1. Valores: `received`, `classified`. |
| `version` | `integer` | NO | `chk_packages_version_non_negative` | `0` | Versión optimista; se incrementa en cada clasificación, reubicación o corrección de CP aplicada (SPEC-002 RF-031, RF-032). |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | |

Constraints adicionales:

- `chk_packages_tracking_code_not_blank`:
  `CHECK (btrim(tracking_code) <> '')`.
- `uq_packages_ml_id`: `UNIQUE (ml_id) WHERE ml_id IS NOT NULL` — un envío de
  Mercado Libre corresponde a un único paquete; los paquetes manuales no tienen
  `ml_id`.
- `chk_packages_postal_code_format`:
  `CHECK (postal_code IS NULL OR postal_code ~ '^[0-9]{4}$')` — 4 dígitos
  numéricos exactos, conservando ceros a la izquierda (SPEC-002 RF-009).
- `chk_packages_status_supported`:
  `CHECK (status IN ('received', 'classified'))` — SPEC-002 RF-017, RF-020,
  RF-021.
- `chk_packages_location_consistency`:
  `CHECK ((status = 'received' AND current_zone_id IS NULL AND current_rack_id IS NULL) OR (status = 'classified' AND current_zone_id IS NOT NULL AND current_rack_id IS NOT NULL AND postal_code IS NOT NULL))`
  — un paquete `classified` siempre tiene CP y ubicación vigente; uno `received`
  no tiene ubicación asignada.
- `fk_packages_current_rack_zone`: FK compuesta
  `(current_rack_id, current_zone_id) REFERENCES racks(id, zone_id) ON DELETE RESTRICT`
  — garantiza que el rack vigente pertenezca a la zona vigente (SPEC-002
  RF-015/RF-016). Requiere `uq_racks_id_zone`.
- `chk_packages_version_non_negative`: `CHECK (version >= 0)`.

### 4.1 Sobre `status`

SPEC-001 solo define el hecho de que el paquete **ingresó**: valor `received`.
SPEC-002 agrega `classified` para el paquete con ubicación vigente. Se mantiene
`text` + `CHECK` (no enum nativo) porque SPEC-003/SPEC-004 ampliarán el conjunto
de estados y `ALTER TYPE ... ADD VALUE` no es transaccional en PostgreSQL 16,
mientras que recrear un `CHECK` sí lo es. La primera clasificación transiciona
`received` → `classified`; la reubicación y la corrección de código postal
mantienen `classified` (SPEC-002). Cualquier otro estado futuro se rechaza en
esta spec.

### 4.2 Código de seguimiento en paquetes con QR

**Decisión:** en una recepción por QR, `tracking_code` toma el valor del `id`
del QR y se copia además en `ml_id`. Motivo: RF-001/RF-014 de SPEC-001 exigen
mostrar "el código del paquete" y el QR solo aporta `id`; mantener dos códigos
distintos para el mismo paquete obligaría al operador a elegir cuál mostrar.
Ambos campos tienen unicidad parcial/global, de modo que el escaneo repetido del
mismo QR se detecta por cualquiera de los dos caminos. En paquetes manuales
`ml_id` queda `NULL` y `tracking_code` es el código ingresado (RF-010).

### 4.3 Unidades de peso y medidas

**Decisión:** `weight_grams` en gramos (entero) y `length_cm`/`width_cm`/
`height_cm` en centímetros con un decimal. SPEC-001 no fija unidades; se eligen
unidades canónicas para evitar ambigüedad y errores de redondeo de `float`. La
conversión y el etiquetado de unidades son responsabilidad de la capa de API/UI.

### 4.4 Código postal y ubicación vigente (SPEC-002)

- **Código postal:** `text` de 4 dígitos para conservar ceros a la izquierda
  (`"0123"` ≠ `123`). Permanece `NULL` en paquetes `received` de SPEC-001; se
  asocia al paquete durante la primera clasificación, la reubicación o la
  corrección de código postal (SPEC-002 RF-008 a RF-010, RF-022, RF-048).
- **Ubicación vigente:** `current_zone_id` + `current_rack_id` son la
  desnormalización de la última fila de `classification_history` (SPEC-002
  RF-026). La fuente de verdad completa es el historial; ambos campos se
  actualizan en la misma transacción que inserta el registro del historial y
  permiten consultar la ubicación sin recorrer el historial. La FK compuesta
  garantiza que el rack pertenezca a la zona.
- **Coherencia con el historial:** la consulta de ubicación vigente y el último
  registro del historial deben coincidir; el servicio y los tests de
  integración lo verifican. No se permite una ubicación vigente "parcial"
  (solo zona o solo rack) por `chk_packages_location_consistency`.

### 4.5 Concurrencia optimista (SPEC-002 RF-031, RF-032)

`packages.version` es el mecanismo de control de concurrencia para clasificar,
reubicar y corregir el código postal. El cliente recibe `version` al identificar
o consultar el paquete y envía `expected_version` al confirmar la operación. El
servicio actualiza el paquete con una condición atómica:

```sql
UPDATE packages
   SET status = ..., postal_code = ..., current_zone_id = ...,
       current_rack_id = ..., version = version + 1, updated_at = now()
 WHERE id = :package_id
   AND version = :expected_version
   AND status = :expected_status
RETURNING version;
```

Si la actualización no devuelve fila, la operación se rechaza con conflicto
(`409`) sin escribir el historial ni modificar nada. Dos operadores simultáneos
no pueden aplicar ambos cambios: la primera transacción incrementa la versión y
la segunda falla la condición. El registro en `classification_history` se
inserta en la misma transacción (atomicidad, SPEC-002 NFR-005 y RF-032). El
reenvío idéntico (mismo CP, zona y rack vigentes) no incrementa la versión ni
inserta historial (SPEC-002 RF-019). El detalle de la cadena de historial está
en §9.1.

## 5. `receptions`

Cubre RF-005, RF-006, RF-007, RF-013 y RF-014 de SPEC-001. Es la tabla de
auditoría del ingreso y es **append-only**.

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

## 6. Sesiones y refresh tokens (SPEC-006)

SPEC-006 define sesiones revocables con access token JWT de vida corta y
refresh token de un solo uso. El access JWT **no se persiste**: se valida por
firma y expiración (≤ 15 minutos, RF-002) y además se comprueba que su sesión
(`sid`) siga vigente (`auth_sessions.revoked_at IS NULL`,
`absolute_expires_at > now()`) y que la cuenta esté activa (RF-015, RF-016). El
rol se lee de `users` en cada petición (RF-034). Los refresh tokens se guardan
solo como hash no reversible (NFR de almacenamiento de secretos).

### 6.1 `auth_sessions`

Cada inicio de sesión crea una sesión. El canal lo determina el servidor según
el punto de acceso de autenticación y no se acepta un canal declarado por el
cliente (RF-014).

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | Identificador de sesión; viaja como `sid` en el access JWT. |
| `user_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT`, `idx_auth_sessions_user_id` | — | Usuario autenticado. |
| `channel` | `auth_channel` (enum) | NO | Enum `web` \| `android` | — | Determina vigencia absoluta (7 días web / 30 días Android) y si aplica CSRF (RF-013, RF-014, RF-055). |
| `csrf_token_hash` | `bytea` | SÍ | `chk_auth_sessions_csrf_channel` | `NULL` | Hash del token CSRF de la sesión web (RF-056). `NULL` en sesiones Android. |
| `created_at` | `timestamptz` | NO | | `now()` | Momento de la autenticación inicial; inicio de la vigencia absoluta (RF-013). |
| `absolute_expires_at` | `timestamptz` | NO | `chk_auth_sessions_absolute_expiry` | `created_at` + 7 días (web) o 30 días (android) | Vigencia absoluta; **no se extiende** con la rotación de refresh tokens (RF-013). |
| `revoked_at` | `timestamptz` | SÍ | — | `NULL` | Revocación por logout, cambio de contraseña, desactivación, restablecimiento, reutilización de refresh o revocación expresa (RF-008, RF-012, RF-021, RF-041, RF-049). |

Constraints adicionales:

- `chk_auth_sessions_csrf_channel`:
  `CHECK ((channel = 'web' AND csrf_token_hash IS NOT NULL) OR (channel = 'android' AND csrf_token_hash IS NULL))`
  — las sesiones web tienen token CSRF; las Android usan Bearer y no.
- `chk_auth_sessions_absolute_expiry`: `CHECK (absolute_expires_at > created_at)`.

Decisiones técnicas:

- **Access token y revocación (RF-008, RF-015, RF-016):** el JWT lleva `sub`
  (usuario), `sid` (sesión), rol informativo y expiración. La validez efectiva
  se resuelve contra `auth_sessions` y `users`: una sesión revocada o vencida en
  su vigencia absoluta invalida el access token vigente aunque su `exp` no haya
  llegado.
- **Vigencia absoluta (RF-013):** se calcula al crear la sesión según el canal
  (7 días para `web`, 30 días para `android`) y ninguna rotación la modifica.
- **CSRF (RF-056, RF-057):** en sesiones `web`, el token CSRF se devuelve al
  login/renovación y se valida contra `csrf_token_hash` en toda operación que
  modifique estado iniciada con cookie; la ausencia o discordancia se rechaza
  sin escribir. En Android no aplica CSRF (Bearer).
- **Fail closed (NFR):** si no se puede leer `users` o `auth_sessions`, la
  petición se deniega en lugar de conceder acceso.

### 6.2 `refresh_tokens`

Cada refresh token emitido es una fila propia. La rotación marca el presentado
como usado e inserta uno nuevo en la misma transacción; conservar los usados
permite detectar reutilización y revocar la sesión (RF-010, RF-012).

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `session_id` | `uuid` | NO | FK → `auth_sessions(id)` `ON DELETE RESTRICT`, `idx_refresh_tokens_session_id` | — | Sesión a la que pertenece el token. |
| `token_hash` | `bytea` | NO | `uq_refresh_tokens_token_hash` (UNIQUE) | — | Hash no reversible del token (p. ej. SHA-256 de un token aleatorio de alta entropía). El token en claro nunca se almacena (NFR de secretos; RF-011). |
| `issued_at` | `timestamptz` | NO | | `now()` | |
| `expires_at` | `timestamptz` | NO | `chk_refresh_tokens_expiry` | — | Expiración del token; no puede superar `auth_sessions.absolute_expires_at` (RF-011, RF-013). |
| `used_at` | `timestamptz` | SÍ | — | `NULL` | Momento en que se rotó el token. `NOT NULL` = ya utilizado: su reutilización revoca la sesión (RF-010, RF-012). |
| `revoked_at` | `timestamptz` | SÍ | — | `NULL` | Revocación individual o por revocación de la sesión (logout, cambio de contraseña, desactivación, reset, reutilización) (RF-008, RF-011, RF-012). |
| `replaced_by_id` | `uuid` | SÍ | FK → `refresh_tokens(id)` `ON DELETE RESTRICT` | `NULL` | Token que reemplazó al presentado en la rotación (RF-010). |

Constraints adicionales:

- `uq_refresh_tokens_token_hash`: `UNIQUE (token_hash)` — un hash identifica a
  lo sumo un token; un token desconocido no encuentra fila (RF-011).
- `uq_refresh_tokens_current_per_session`:
  `UNIQUE (session_id) WHERE used_at IS NULL AND revoked_at IS NULL` — existe
  como máximo un refresh token vigente por sesión. La rotación marca el anterior
  como usado e inserta el nuevo en la misma transacción; dos renovaciones
  concurrentes con el mismo token no pueden crear dos tokens vigentes.
- `chk_refresh_tokens_expiry`: `CHECK (expires_at > issued_at)`.
- `chk_refresh_tokens_replaced_not_self`:
  `CHECK (replaced_by_id IS NULL OR replaced_by_id <> id)`.

Algoritmo de rotación y reutilización (RF-010, RF-011, RF-012):

1. Se busca el token por `token_hash` dentro de una transacción.
2. Si no existe, está revocado, expiró o su sesión está revocada/vencida →
   `401` sin cambios (RF-011).
3. Se marca el token presentado con `UPDATE ... SET used_at = now() WHERE id =
   :id AND used_at IS NULL AND revoked_at IS NULL` de forma atómica. Si la fila
   ya tenía `used_at`, es reutilización: se revoca la sesión
   (`auth_sessions.revoked_at`) y todos sus tokens (`refresh_tokens.revoked_at`)
   y se rechaza la renovación (RF-012). Si dos renovaciones concurrentes usan el
   mismo token, solo una actualiza; la otra detecta `used_at` y se trata como
   reutilización.
4. Se inserta el nuevo refresh token con `replaced_by_id` apuntando al anterior,
   `expires_at` acotado por la vigencia absoluta de la sesión, y se emite un
   nuevo access JWT con el mismo `sid` y `sub` (RF-010). La rotación no cambia
   `auth_sessions.created_at` ni `absolute_expires_at` (RF-013).

### 6.3 Revocación de sesiones

- **Logout (RF-008):** revoca la sesión actual (`revoked_at`), marca sus refresh
  tokens como revocados y el portal web limpia las cookies de sesión. El access
  JWT vigente se rechaza en la siguiente petición por la comprobación de sesión
  (RF-016). En Android la app borra los tokens almacenados en el dispositivo
  (RF-009).
- **Cambio de contraseña (RF-021), desactivación (RF-041) y restablecimiento
  por `admin` (RF-049):** revocan **todas** las sesiones activas del usuario y
  sus refresh tokens; el usuario debe iniciar sesión de nuevo.
- **Reutilización de refresh (RF-012):** revoca la sesión del token reutilizado
  y sus refresh tokens.

## 7. `security_events` (SPEC-006)

Registro append-only de eventos de seguridad exigido por RF-066 a RF-068. La
consulta y visualización de estos eventos pertenece a SPEC-005; aquí solo se
modela el registro. No se almacenan contraseñas, hashes, tokens, cookies,
nombres de usuario ni nombres visibles (RF-068).

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `occurred_at` | `timestamptz` | NO | `idx_security_events_occurred_at` | `now()` | Fecha y hora UTC generada en el servidor (RF-067). |
| `user_id` | `uuid` | SÍ | FK → `users(id)` `ON DELETE RESTRICT`, `idx_security_events_user_occurred` | `NULL` | Identificador interno del usuario cuando existe (RF-067). `NULL` en fallos de login sin usuario conocido (el username no se guarda, RF-068). |
| `action` | `text` | NO | `chk_security_events_action` | — | Acción registrada (ver lista abajo). |
| `result` | `text` | NO | `chk_security_events_result` | — | Resultado: `success` \| `failure` \| `rejected` (RF-067). |

Valores de `action` (`chk_security_events_action`) y su correspondencia con
RF-066:

| Acción | Evento |
|--------|--------|
| `login` | Inicio de sesión exitoso o fallido (`result = success`/`failure`). |
| `account_lock` / `account_unlock` | Bloqueo por intentos fallidos y desbloqueo por expiración o `admin`. |
| `logout` | Cierre de sesión. |
| `session_refresh` | Renovación de sesión (exitosa o rechazada). |
| `session_revoke` | Revocación de sesión (logout, cambio de contraseña, desactivación, reset, reutilización). |
| `password_change` | Cambio de contraseña propia. |
| `password_reset` | Restablecimiento de contraseña por `admin`, incluidos los rechazados (`result = rejected`). |
| `first_admin_init` | Inicialización del primer `admin`, exitosa o rechazada. |
| `user_create` / `user_update` / `user_activate` / `user_deactivate` | Altas, ediciones, activaciones y desactivaciones de usuario por `admin`. |
| `permission_denied` | Rechazo por permisos. |

Constraints adicionales:

- `chk_security_events_result`:
  `CHECK (result IN ('success', 'failure', 'rejected'))`.
- `chk_security_events_action`:
  `CHECK (action IN ('login', 'account_lock', 'account_unlock', 'logout', 'session_refresh', 'session_revoke', 'password_change', 'password_reset', 'first_admin_init', 'user_create', 'user_update', 'user_activate', 'user_deactivate', 'permission_denied'))`.
- No existe columna de username, display_name, contraseña, hash de contraseña,
  token ni cookie; la omisión es deliberada (RF-068).
- Append-only: sin `UPDATE` ni `DELETE` para el rol de aplicación (§11).

Decisiones técnicas:

- `action` y `result` se modelan como `text` + `CHECK` (no enum nativo) para que
  futuras specs puedan agregar acciones/resultados en una migración
  transaccional.
- Un evento con `user_id` nulo corresponde a acciones donde no hay usuario
  interno identificable (p. ej., login fallido de un username inexistente). No se
  guarda el username para no exponer datos personales (RF-067, RF-068).
- El rechazo por permisos registra el `user_id` del autenticado y no modifica
  datos (RF-032, RF-066).

## 8. Catálogo del depósito (SPEC-002): zonas, racks y reglas de CP

Modela el catálogo mínimo exigido por RF-033 a RF-047. Su ciclo de vida es solo
desactivación y reactivación; no hay borrado físico (SPEC-002, Fuera de
alcance). Cada alta, edición, desactivación o reactivación queda atribuida al
usuario autenticado (`created_by_id`/`updated_by_id`) y a fecha/hora del
servidor (`created_at`/`updated_at`), conforme a RF-025 y NFR-004. La
administración (escritura) es exclusiva del rol `supervisor` (RF-033 a RF-045;
matriz de SPEC-006).

### 8.1 `zones`

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `name` | `text` | NO | `chk_zones_name_not_blank`, `uq_zones_name_normalized` | — | Nombre de la zona logística (RF-033). |
| `is_active` | `boolean` | NO | | `true` | Desactivar/activar (RF-033, RF-041). Una zona inactiva no ofrece sus racks ni reglas (RF-046). |
| `created_by_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario que creó la zona (RF-025). |
| `updated_by_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario del último cambio de nombre o estado (RF-025). |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | |

Constraints adicionales:

- `chk_zones_name_not_blank`: `CHECK (btrim(name) <> '')`.
- `uq_zones_name_normalized`: `UNIQUE (lower(btrim(name)))` — **decisión
  técnica** de integridad: evita zonas con nombres equivalentes que harían
  ambigua la selección y la sugerencia; el alta/edición duplicada se rechaza
  con `409`. No agrega un requisito funcional nuevo.

### 8.2 `racks`

Un rack pertenece a una única zona; una zona puede tener varios racks. Un rack
puede alojar varios paquetes: no hay control de capacidad ni ocupación
exclusiva (SPEC-002, decisiones aprobadas).

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `zone_id` | `uuid` | NO | FK → `zones(id)` `ON DELETE RESTRICT`, `idx_racks_zone_id` | — | Zona a la que pertenece (RF-034). |
| `code` | `text` | NO | `chk_racks_code_not_blank` | — | Código o nombre visible del rack (p. ej. `A-01`). |
| `is_active` | `boolean` | NO | | `true` | Desactivar/activar (RF-034, RF-042). Sigue su propio estado aunque la zona esté inactiva (RF-046). |
| `created_by_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario que creó el rack (RF-025). |
| `updated_by_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario del último cambio de código o estado (RF-025). |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | |

Constraints adicionales:

- `uq_racks_id_zone`: `UNIQUE (id, zone_id)` — soporta las FK compuestas que
  garantizan que un rack usado en una ubicación pertenezca a la zona elegida
  (§4, §9).
- `uq_racks_zone_code`: `UNIQUE (zone_id, lower(btrim(code)))` — **decisión
  técnica** de integridad: un código de rack no se repite dentro de la misma
  zona; el alta/edición duplicada se rechaza con `409`.
- `chk_racks_code_not_blank`: `CHECK (btrim(code) <> '')`.

Reglas de estado:

- Un rack inactivo, o activo cuya zona está inactiva, no puede asignarse en
  clasificaciones ni reubicaciones (RF-037, RF-046). La comprobación es de
  servicio porque la zona puede desactivarse después de creado el rack y el
  rack conserva su propio estado.
- Reactivar un rack requiere que su zona esté activa (RF-042, RF-043); se valida
  en el servicio, no con un `CHECK` (la zona puede cambiar de estado sin tocar
  la fila del rack).

### 8.3 `postal_code_rules`

Asocia un rango inclusivo de códigos postales con una zona (RF-035). Solo
sugiere la zona; el operador siempre confirma o elige otra (§9).

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK | `gen_random_uuid()` | |
| `zone_id` | `uuid` | NO | FK → `zones(id)` `ON DELETE RESTRICT`, `idx_postal_code_rules_zone_id` | — | Zona sugerida por la regla (RF-035). |
| `postal_code_from` | `text` | NO | `chk_postal_code_rules_from_format` | — | CP inicial inclusivo, 4 dígitos (conserva ceros). |
| `postal_code_to` | `text` | NO | `chk_postal_code_rules_to_format` | — | CP final inclusivo, 4 dígitos. |
| `is_active` | `boolean` | NO | | `true` | Desactivar/reactivar (RF-035, RF-044). Una zona inactiva deja de ofrecer sus reglas activas (RF-046). |
| `created_by_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario que definió la regla (RF-025). |
| `updated_by_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario del último cambio de rango, zona o estado (RF-025). |
| `created_at` | `timestamptz` | NO | | `now()` | |
| `updated_at` | `timestamptz` | NO | | `now()` | |

Constraints adicionales:

- `chk_postal_code_rules_from_format`:
  `CHECK (postal_code_from ~ '^[0-9]{4}$')`.
- `chk_postal_code_rules_to_format`:
  `CHECK (postal_code_to ~ '^[0-9]{4}$')`.
- `chk_postal_code_rules_range_order`:
  `CHECK (postal_code_from <= postal_code_to)` — al ser ambos `text` de 4
  dígitos, la comparación lexicográfica equivale a la numérica (RF-036).
- `excl_postal_code_rules_active_range`: restricción de exclusión
  `EXCLUDE USING gist (int4range(postal_code_from::integer, postal_code_to::integer, '[]') WITH &&) WHERE (is_active)`
  — impide que dos reglas activas se solapen (RF-036, RF-045) y cubre la
  concurrencia entre dos altas/ediciones/reactivaciones simultáneas. PostgreSQL
  incluye soporte GiST nativo para rangos `int4range`; no requiere extensión
  adicional. El servicio valida además rango invertido y solapamiento antes de
  escribir para devolver un `409` con motivo legible.

Decisiones técnicas:

- **Sugerencia única:** al no poder solaparse reglas activas, un CP tiene como
  máximo una regla activa que lo incluye. La sugerencia solo es válida si la
  zona de esa regla también está activa (RF-011, RF-012).
- **Ciclo de vida:** la desactivación de una zona no modifica el estado de sus
  racks ni reglas; el servicio deja de ofrecerlos porque exige zona activa
  (RF-046). Reactivar la zona vuelve a ofrecer sus racks y reglas que sigan
  activos (RF-047). Reactivar una regla valida el solapamiento mediante la
  restricción de exclusión (RF-045).
- **Auditoría de catálogo:** cada fila guarda quién y cuándo la creó y quién y
  cuándo la modificó por última vez. SPEC-002 exige atribución de cada cambio
  (RF-025, NFR-004), no un historial versionado completo del catálogo; si el
  negocio requiere ese historial, corresponde a una spec nueva.

## 9. `classification_history` (SPEC-002)

Historial inmutable de clasificaciones, reubicaciones y correcciones de código
postal exigido por RF-023 a RF-027 y RF-048. Es append-only y está separado de
`receptions` (decisión aprobada de SPEC-002). Cada registro guarda el usuario
atribuido desde la sesión (RF-025), la marca de tiempo del servidor (RF-024), el
CP anterior/nuevo, la zona y rack anteriores/nuevos, la zona sugerida, la marca
de override y el motivo opcional.

| Campo | Tipo PostgreSQL | Nulo | Clave / Restricción | Default | Notas |
|-------|-----------------|------|---------------------|---------|-------|
| `id` | `uuid` | NO | PK, `uq_classification_history_id_package` | `gen_random_uuid()` | |
| `package_id` | `uuid` | NO | FK → `packages(id)` `ON DELETE RESTRICT` | — | Paquete clasificado, reubicado o corregido. |
| `user_id` | `uuid` | NO | FK → `users(id)` `ON DELETE RESTRICT` | — | Usuario autenticado que realizó la operación (RF-025). |
| `occurred_at` | `timestamptz` | NO | `idx_classification_history_package_occurred` | `now()` | Fecha y hora del registro con reloj del servidor (RF-024). El cliente no puede fijarla. |
| `created_at` | `timestamptz` | NO | | `now()` | Momento de persistencia (desempate de orden y detección de reintentos). |
| `postal_code_previous` | `text` | SÍ | `chk_classification_history_postal_previous_format` | `NULL` | CP vigente antes del cambio; `NULL` en la primera clasificación (RF-023). |
| `postal_code_new` | `text` | NO | `chk_classification_history_postal_new_format` | — | CP resultante, 4 dígitos (RF-010, RF-023, RF-048). |
| `zone_previous_id` | `uuid` | SÍ | FK → `zones(id)` `ON DELETE RESTRICT` | `NULL` | Zona anterior; `NULL` en la primera clasificación (RF-023). |
| `zone_new_id` | `uuid` | NO | FK → `zones(id)` `ON DELETE RESTRICT` | — | Zona resultante (RF-013, RF-017, RF-020, RF-023). |
| `rack_previous_id` | `uuid` | SÍ | FK compuesta → `racks(id, zone_id)` `ON DELETE RESTRICT` | `NULL` | Rack anterior; `NULL` en la primera clasificación (RF-023). |
| `rack_new_id` | `uuid` | NO | FK compuesta → `racks(id, zone_id)` `ON DELETE RESTRICT` | — | Rack resultante, perteneciente a `zone_new_id` (RF-015, RF-016, RF-023). |
| `suggested_zone_id` | `uuid` | SÍ | FK → `zones(id)` `ON DELETE RESTRICT` | `NULL` | Zona sugerida por la regla de CP activa y zona activa en el momento de la operación; `NULL` si no hubo sugerencia (RF-012, RF-014, RF-040). |
| `is_override` | `boolean` | NO | `chk_classification_history_override` | `false` | Representa la marca `override` de SPEC-002: `true` solo si había zona sugerida y la zona elegida difiere; `false` si no había sugerencia o se confirmó la sugerida (RF-014, RF-040). |
| `reason` | `text` | SÍ | `chk_classification_history_reason_not_blank` | `NULL` | Motivo opcional del override o de la selección manual sin sugerencia (RF-014, RF-023, RF-040). |
| `previous_history_id` | `uuid` | SÍ | FK compuesta → `classification_history(id, package_id)` `ON DELETE RESTRICT` | `NULL` | Registro anterior del mismo paquete en la cadena append-only; `NULL` en la primera clasificación (RF-023, RF-027). |

Constraints adicionales:

- `uq_classification_history_id_package`: `UNIQUE (id, package_id)` — soporta la
  FK compuesta de `previous_history_id` y garantiza que el registro anterior
  pertenezca al mismo paquete.
- `fk_classification_history_previous`: FK compuesta
  `(previous_history_id, package_id) REFERENCES classification_history(id, package_id) ON DELETE RESTRICT`.
- `uq_classification_history_first_per_package`:
  `UNIQUE (package_id) WHERE previous_history_id IS NULL` — existe como máximo
  un registro inicial (primera clasificación) por paquete.
- `uq_classification_history_previous_unique`:
  `UNIQUE (previous_history_id) WHERE previous_history_id IS NOT NULL` — la
  cadena es lineal: un registro no puede ser el anterior de dos registros.
- `chk_classification_history_previous_not_self`:
  `CHECK (previous_history_id IS NULL OR previous_history_id <> id)`.
- `chk_classification_history_postal_previous_format`:
  `CHECK (postal_code_previous IS NULL OR postal_code_previous ~ '^[0-9]{4}$')`.
- `chk_classification_history_postal_new_format`:
  `CHECK (postal_code_new ~ '^[0-9]{4}$')`.
- `chk_classification_history_previous_pair`:
  `CHECK ((zone_previous_id IS NULL) = (rack_previous_id IS NULL))` — no existe
  zona anterior sin rack anterior ni viceversa.
- `fk_classification_history_new_rack_zone`: FK compuesta
  `(rack_new_id, zone_new_id) REFERENCES racks(id, zone_id) ON DELETE RESTRICT`
  — el rack nuevo debe pertenecer a la zona nueva.
- `fk_classification_history_previous_rack_zone`: FK compuesta
  `(rack_previous_id, zone_previous_id) REFERENCES racks(id, zone_id) ON DELETE RESTRICT`
  — coherencia del par anterior (con `MATCH SIMPLE`, si ambos son `NULL` no se
  valida).
- `chk_classification_history_override`:
  `CHECK (is_override = (suggested_zone_id IS NOT NULL AND zone_new_id IS DISTINCT FROM suggested_zone_id))`
  — `is_override` es `true` exactamente cuando hubo sugerencia y la zona elegida
  difiere de ella; si no hubo sugerencia (`suggested_zone_id IS NULL`) es
  `false` (RF-014, RF-040).
- `chk_classification_history_reason_not_blank`:
  `CHECK (reason IS NULL OR btrim(reason) <> '')`.

### 9.1 Append-only, orden y cadena

- **Inmutabilidad (RF-027):** `classification_history` no admite `UPDATE` ni
  `DELETE` desde el rol de aplicación; se aplica `REVOKE UPDATE, DELETE` y un
  trigger `BEFORE UPDATE OR DELETE` que lanza excepción, igual que `receptions`
  (§11).
- **Cadena lineal:** la primera clasificación tiene `previous_history_id = NULL`
  y cada operación posterior referencia el registro vigente anterior del mismo
  paquete. Las restricciones de unicidad parcial impiden dos inicios o dos
  ramas para un mismo paquete.
- **Ubicación vigente:** `packages.current_zone_id`, `packages.current_rack_id`
  y `packages.postal_code` reflejan el último registro; la consulta del
  historial se ordena cronológicamente de más antiguo a más reciente con
  `ORDER BY occurred_at ASC, created_at ASC, id ASC` (RF-026, RF-028).
- **Reenvío idéntico (RF-019):** si el paquete está `classified` y CP, zona y
  rack solicitados coinciden exactamente con los vigentes, no se inserta fila y
  se informa que la ubicación ya está vigente. Si cambia el CP aunque zona y
  rack no cambien, se inserta una fila nueva con CP anterior/nuevo (RF-048).
- **Concurrencia (RF-031, RF-032):** se apoya en `packages.version` (§4.5). La
  actualización condicional del paquete y la inserción del historial ocurren en
  la misma transacción; si la versión no coincide o el estado cambió, no se
  escribe nada y se responde conflicto.
- **Rechazos:** las operaciones rechazadas (rack inválido, CP inválido,
  conflicto, permisos) no insertan registros en el historial; solo queda su
  `correlation_id` en los logs (SPEC-002 NFR-004).

## 10. Índices y constraints

### 10.1 Índices

| Índice | Tabla | Definición | Propósito |
|--------|-------|------------|-----------|
| `uq_users_username_normalized` | `users` | `UNIQUE (username_normalized)` | Login y unicidad sin mayúsculas/espacios exteriores (SPEC-006 RF-007, RF-037). |
| `idx_auth_sessions_user_id` | `auth_sessions` | `BTREE (user_id)` | Revocar todas las sesiones de un usuario (RF-021, RF-041, RF-049). |
| `idx_auth_sessions_absolute_expires_at` | `auth_sessions` | `BTREE (absolute_expires_at)` | Limpieza/consulta de sesiones vencidas (RF-013). |
| `uq_refresh_tokens_token_hash` | `refresh_tokens` | `UNIQUE (token_hash)` | Resolver refresh token por hash (RF-010, RF-011). |
| `uq_refresh_tokens_current_per_session` | `refresh_tokens` | `UNIQUE (session_id) WHERE used_at IS NULL AND revoked_at IS NULL` | Un único refresh token vigente por sesión; rotación concurrente segura (RF-010). |
| `idx_refresh_tokens_session_id` | `refresh_tokens` | `BTREE (session_id)` | Listar/revocar tokens de una sesión (RF-008, RF-012). |
| `idx_security_events_occurred_at` | `security_events` | `BTREE (occurred_at DESC)` | Eventos por rango de fechas (RF-066, futuro SPEC-005). |
| `idx_security_events_user_occurred` | `security_events` | `BTREE (user_id, occurred_at DESC)` | Eventos por usuario (RF-066, RF-067). |
| `uq_zones_name_normalized` | `zones` | `UNIQUE (lower(btrim(name)))` | Nombres de zona no ambiguos (decisión técnica). |
| `uq_racks_id_zone` | `racks` | `UNIQUE (id, zone_id)` | Soporte de FK compuestas de ubicación (§4, §9). |
| `uq_racks_zone_code` | `racks` | `UNIQUE (zone_id, lower(btrim(code)))` | Código de rack único por zona (decisión técnica). |
| `idx_racks_zone_id` | `racks` | `BTREE (zone_id)` | Listar racks de una zona (RF-034, RF-037). |
| `idx_postal_code_rules_zone_id` | `postal_code_rules` | `BTREE (zone_id)` | Listar reglas de una zona (RF-035). |
| `excl_postal_code_rules_active_range` | `postal_code_rules` | `EXCLUDE USING gist (int4range(postal_code_from::integer, postal_code_to::integer, '[]') WITH &&) WHERE (is_active)` | No solapamiento de reglas activas (RF-036, RF-045); indexa rangos activos para sugerencia. |
| `uq_classification_history_id_package` | `classification_history` | `UNIQUE (id, package_id)` | Soporte de FK compuesta de cadena (§9). |
| `uq_classification_history_first_per_package` | `classification_history` | `UNIQUE (package_id) WHERE previous_history_id IS NULL` | Un único registro inicial por paquete. |
| `uq_classification_history_previous_unique` | `classification_history` | `UNIQUE (previous_history_id) WHERE previous_history_id IS NOT NULL` | Cadena lineal sin ramas. |
| `idx_classification_history_package_occurred` | `classification_history` | `BTREE (package_id, occurred_at DESC, created_at DESC, id DESC)` | Historial y último registro de un paquete (RF-026, RF-028). |
| `idx_classification_history_user_occurred` | `classification_history` | `BTREE (user_id, occurred_at DESC)` | Auditoría por operador (RF-023, RF-025). |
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
- `packages.postal_code` no se indexa: SPEC-002 busca por QR/código de
  seguimiento (`tracking_code`/`ml_id` ya indexados), no por CP.
- `users` no indexa rol ni estado: el volumen MVP es pequeño y el acceso es por
  PK o `username_normalized`.

### 10.2 Extensiones

| Extensión | Necesaria | Uso |
|-----------|-----------|-----|
| `pgcrypto` | Sí | `gen_random_uuid()` (alternativa nativa disponible en PG 16). |
| `pg_trgm` | Sí (búsqueda por nombre) | Índice GIN para `ILIKE` de SPEC-001 RF-009. |
| `postgis` | **No** | Habilitada a nivel de clúster según `PLAN.md` §2.2, pero SPEC-001, SPEC-006 y SPEC-002 no crean ni consultan datos espaciales. |
| Soporte GiST de rangos (`int4range`) | **Sí (incorporado)** | Restricción de exclusión de `postal_code_rules`; viene con PostgreSQL, no requiere extensión adicional. |

### 10.3 PostGIS: qué lo requiere y qué no

SPEC-001 **no usa geolocalización**: el QR de Mercado Libre no trae coordenadas
y la ubicación física del paquete (zona/rack) está explícitamente fuera de
alcance. SPEC-002 modela la ubicación física como zona/rack y excluye
explícitamente geocodificación y coordenadas (PostGIS). SPEC-006 no maneja
datos espaciales. Por lo tanto:

- No se crean columnas `geography`/`geometry`.
- No se crean índices GiST espaciales.
- No hay consultas `ST_*` en estos módulos.
- El umbral de p95 < 80 ms para consultas PostGIS no aplica; aplican los
  umbrales de API de cada spec.
- Las columnas espaciales se incorporarán en la spec que defina ruteo y
  geolocalización (SPEC-003/SPEC-004), con su propio ERD.

## 11. Integridad y auditoría

1. **Append-only:** `receptions`, `classification_history` y
   `security_events` no admiten `UPDATE` ni `DELETE` desde el rol de aplicación.
   Se implementa con `REVOKE UPDATE, DELETE` y, como defensa en profundidad, un
   trigger `BEFORE UPDATE OR DELETE` que lanza excepción. Cualquier corrección
   se hace por un nuevo registro. `refresh_tokens` y `auth_sessions` son
   mutables por diseño (rotación/revocación) pero no se borran.
2. **Atribución obligatoria:** `receptions.user_id`,
   `classification_history.user_id` y `created_by_id`/`updated_by_id` del
   catálogo provienen de la sesión autenticada (JWT/cookie), nunca del cuerpo de
   la petición (SPEC-001 RF-013; SPEC-002 RF-025; SPEC-006 RF-033). Sin usuario
   autenticado no hay escritura.
3. **Tiempo de servidor:** `occurred_at`, `created_at`, `updated_at`,
   `locked_until`, `absolute_expires_at`, `issued_at`/`expires_at`, `used_at` y
   `revoked_at` se generan en la base o en el servidor con reloj único; el
   cliente no puede fijarlos (SPEC-002 RF-024; SPEC-006 RF-067).
4. **Usuarios sin borrado:** todas las FK hacia `users` usan `ON DELETE
   RESTRICT`; los usuarios desactivados conservan su referencia en el historial
   de recepción, clasificación y seguridad (SPEC-006 RF-043).
5. **Datos sensibles:**
   - `users.password_hash` se almacena como Argon2id y nunca se devuelve en la
     API ni se registra en logs/eventos (SPEC-006 RF-004, RF-039, RF-068).
   - Los refresh tokens se almacenan solo como hash no reversible y el token en
     claro se devuelve una única vez; nunca se registra (SPEC-006 NFR, RF-060,
     RF-061).
   - El token CSRF web se guarda solo como hash en `auth_sessions`.
   - `security_events` no tiene columnas para contraseñas, hashes, tokens,
     cookies, usernames ni nombres visibles (RF-068).
   - `hash_code` y `security_digit` de SUPPORT-001 no se registran en logs ni se
     devuelven en respuestas de lectura de este contrato.
   - `phone`, `address` se almacenan porque SPEC-001 RF-010 los exige para la
     carga manual; no se indexan ni se exponen en listados.
6. **Cookie web y CSRF (SPEC-006 RF-055..RF-059):** la sesión web viaja en
   cookies `httpOnly`, `Secure`, `SameSite=Strict`; el token CSRF se exige en
   toda operación que modifique estado con sesión de cookie. El atributo y la
   allowlist CORS se configuran en el borde/aplicación, no en la base.
7. **Token de desarrollo (SPEC-006 RF-062..RF-065):** `GOFLEX_DEV_ACCESS_TOKEN`
   solo se acepta en `local`/`dev`, se asocia a un usuario de desarrollo con rol
   `operador` y no emite sesiones ni se persiste. No tiene columnas propias en
   el modelo.
8. **Atomicidad y fail closed:** las operaciones que cambian el paquete y
   agregan historial, o que rotan refresh tokens, se ejecutan en una única
   transacción; ante error no queda estado parcial. Si el almacén de usuarios o
   sesiones no está disponible, la autenticación se deniega (fail closed).
9. **Catálogo sin borrado:** zonas, racks y reglas solo se desactivan/reactivan;
   desactivar una zona no borra ni modifica ubicaciones ni historial existentes
   (SPEC-002 RF-038).
10. **Minimización:** no se almacenan datos del destinatario adicionales al CP
    en esta spec (SPEC-002 excluye nombre/dirección/teléfono/geocodificación);
    el CP se guarda solo como referencia de clasificación.

## 12. Trazabilidad RF → modelo

### 12.1 SPEC-001 — Recepción y escaneo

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
| RF-013 | `receptions.user_id`, `occurred_at`, `created_at` + §11 |
| RF-014 | Respuesta de `POST /receptions/*` con `tracking_code` y cliente |
| RF-015 | `packages.hash_code`, `packages.security_digit` |

### 12.2 SPEC-006 — Acceso, roles y RBAC

| RF | Elemento del modelo / mecanismo |
|----|----------------------------------|
| RF-001 | `auth_sessions` vigente + validación de access JWT en middleware; excepción de desarrollo fuera de tabla (RF-062) |
| RF-002 | Access JWT ≤ 15 min; `auth_sessions.created_at` determina la emisión |
| RF-003 | `refresh_tokens` (un token de un solo uso asociado a `auth_sessions.id`) |
| RF-004 | `users.password_hash` (Argon2id) |
| RF-005 | Rechazo genérico sin escritura (no se persiste el username intentado) |
| RF-006 | `users.is_active = false` → rechazo genérico de login |
| RF-007 | `users.username_normalized = lower(btrim(username))` |
| RF-008 | `auth_sessions.revoked_at` + `refresh_tokens.revoked_at`; access JWT con `sid` se invalida al validar sesión; limpieza de cookie web es de transporte |
| RF-009 | Borrado de tokens en el dispositivo Android (cliente); revocación en servidor vía RF-008 |
| RF-010 | `refresh_tokens.used_at` + nueva fila `refresh_tokens` con `replaced_by_id`; `auth_sessions.absolute_expires_at` no cambia |
| RF-011 | `refresh_tokens.token_hash` desconocido, `expires_at` vencido, `revoked_at` o sesión revocada → rechazo |
| RF-012 | `used_at IS NOT NULL` reutilizado → `auth_sessions.revoked_at` y revocación de todos sus refresh tokens |
| RF-013 | `auth_sessions.channel` + `absolute_expires_at` (7 días web / 30 días android) fijados en `created_at` |
| RF-014 | `auth_sessions.channel` asignado por el endpoint; no existe campo de canal en el cuerpo |
| RF-015 | Expiración del access JWT; renovación con `refresh_tokens` vigente |
| RF-016 | Validación de `auth_sessions.revoked_at`/`absolute_expires_at` y `users.is_active` en cada petición |
| RF-017, RF-018 | Validación de política de contraseña en servicio antes de escribir `users.password_hash`; rechazo sin cambios |
| RF-019 | `users.password_hash` actualizado |
| RF-020 | Verificación del hash actual; rechazo sin modificar `password_hash` |
| RF-021 | Revocación de todas las `auth_sessions` y `refresh_tokens` del usuario al cambiar contraseña |
| RF-022 | `users.failed_attempts`, `failed_attempt_window_started_at` |
| RF-023 | `users.failed_attempts` + `users.locked_until = now() + 15 min` |
| RF-024 | Comparación `locked_until > now()` → rechazo genérico |
| RF-025 | `locked_until <= now()` → login habilitado y contadores reiniciados |
| RF-026 | Login exitoso reinicia `failed_attempts` y ventana |
| RF-027 | Desbloqueo por `admin` reinicia `failed_attempts`, ventana y `locked_until` |
| RF-028 | Conteo/bloqueo atómico sobre la fila de `users` (`FOR UPDATE`/UPDATE condicional) |
| RF-029 | `users.role` (`user_role` enum de 4 valores) |
| RF-030, RF-031 | Matriz de capacidades en servicio evaluada contra `users.role`; denegación por defecto |
| RF-032 | Rechazo `403` sin escritura; evento `permission_denied` |
| RF-033 | Autorización en servidor con el usuario de la sesión; rol leído de `users` |
| RF-034 | `users.role` leído en cada petición (no se confía en el rol del JWT) |
| RF-035 | Alta de usuarios solo por API `admin`; no hay endpoint público de registro |
| RF-036 | Inserción en `users` con `is_active = true`, `role`, `password_hash` |
| RF-037 | `uq_users_username_normalized` |
| RF-038 | `users.role` enum, `chk_users_username_not_blank`, `chk_users_display_name_not_blank` y validación de servicio |
| RF-039 | Operación de listado lee `username`, `display_name`, `role`, `is_active`, `locked_until`; no expone `password_hash` ni sesiones/tokens |
| RF-040 | Actualización de `users.display_name`/`users.role` y `updated_at` (evento `user_update`) |
| RF-041 | `users.is_active = false`; revocación de sus `auth_sessions`/`refresh_tokens` |
| RF-042 | `users.is_active = true` |
| RF-043 | Sin borrado físico; FK `ON DELETE RESTRICT` desde historial/recepciones/sesiones/eventos |
| RF-044 | Validación de servicio que impide la autodesactivación (evento rechazado) |
| RF-045 | Validación de servicio que impide quitarse el rol `admin` |
| RF-046 | Validación de servicio que exige al menos un `users.role = 'admin'` con `is_active = true` |
| RF-047 | Operación de plataforma fuera de la API pública crea un `users.role = 'admin'` solo sin `admin` activo; evento `first_admin_init` |
| RF-048 | Rechazo de inicialización por API pública, sin autorización de plataforma o con `admin` activo; sin inserción |
| RF-049 | `users.password_hash` nuevo + `must_change_password = true`; revocación de todas las sesiones/refresh tokens del afectado; evento `password_reset` |
| RF-050 | Validación de política antes de escribir; rechazo sin modificar contraseña ni sesiones |
| RF-051 | `users.must_change_password = true` limita las capacidades de autorización a cambio de contraseña y sesión |
| RF-052 | `users.must_change_password = false` al completar el cambio |
| RF-053 | Validación de servicio que rechaza el auto-restablecimiento de `admin`; evento rechazado |
| RF-054 | Autorización `admin` en el endpoint; usuario no `admin` rechazado sin cambios |
| RF-055 | `auth_sessions.channel = 'web'`; cookies de sesión `httpOnly`/`Secure`/`SameSite=Strict` (transporte) |
| RF-056 | `auth_sessions.csrf_token_hash` + validación de header CSRF en operaciones con cookie |
| RF-057 | Rechazo `403` antes de escribir si falta o no coincide el CSRF |
| RF-058, RF-059 | Allowlist CORS en configuración de la aplicación/borde; no en base de datos |
| RF-060 | Almacenamiento cifrado Android (cliente); el servidor solo persiste `token_hash` |
| RF-061 | Middleware rechaza tokens/credenciales en URL; los tokens viajan en header, cookie o cuerpo de refresh |
| RF-062 | `GOFLEX_DEV_ACCESS_TOKEN` leído de entorno solo en `local`/`dev`; no crea filas de sesión |
| RF-063 | Configuración de entorno ignora el token en `staging`/producción; no hay tabla asociada |
| RF-064 | Usuario de desarrollo asociado con rol `operador` (nunca `admin`) |
| RF-065 | Login web/Android crea `auth_sessions`; el token de desarrollo no emite sesiones |
| RF-066 | `security_events.action` con todos los eventos enumerados en §7 |
| RF-067 | `security_events.occurred_at`, `user_id` (nullable), `action`, `result` |
| RF-068 | `security_events` omite columnas de contraseñas, hashes, tokens, cookies, usernames y nombres visibles |

### 12.3 SPEC-002 — Clasificación y ubicación

| RF | Elemento del modelo / mecanismo |
|----|----------------------------------|
| RF-001, RF-002 | Autorización en servicio por `users.role` (`operador`/`supervisor`); rechazo `401`/`403` sin escritura |
| RF-003 | Consulta de ubicación e historial restringida a `operador`/`supervisor` |
| RF-004 | `packages.ml_id` (id del QR) en la identificación |
| RF-005 | `packages.tracking_code` en la identificación |
| RF-006 | Validación de formato en la capa de API; rechazo sin escritura |
| RF-007 | Verificación de existencia de `packages` y de al menos una fila en `receptions`; rechazo sin escritura |
| RF-008 | `packages.postal_code` (nullable) mostrado o solicitado en `received` |
| RF-009 | `chk_packages_postal_code_format` |
| RF-010 | `packages.postal_code` + `classification_history.postal_code_new` |
| RF-011 | `postal_code_rules` activa con `zones.is_active`; sugerencia de zona única por exclusión de rangos |
| RF-012 | Sin regla/zona activa → `classification_history.suggested_zone_id = NULL` |
| RF-013 | `classification_history.zone_new_id` (zona activa elegida) |
| RF-014 | `classification_history.is_override`, `reason`, `user_id`, `occurred_at` |
| RF-015, RF-016 | `fk_classification_history_new_rack_zone` (rack pertenece a la zona) + validación de rack activo y de zona activa en servicio |
| RF-017 | Transición a `packages.status = 'classified'`, `current_zone_id`, `current_rack_id`, `postal_code` + inserción en `classification_history` |
| RF-018 | Respuesta de confirmación con `tracking_code`, zona y rack vigentes (`packages`) |
| RF-019 | Servicio compara CP/zona/rack vigentes; si son idénticos no inserta historial ni incrementa `version` |
| RF-020 | Inserción en `classification_history` + actualización de ubicación vigente en `packages`; `status` sigue `classified` |
| RF-021 | `chk_packages_status_supported`; servicio rechaza estados distintos de `received`/`classified` |
| RF-022 | Solicitud con CP confirmado; la operación recalcula sugerencia y registra CP anterior/nuevo en `classification_history` |
| RF-023 | `classification_history` (todos los campos de CP, zona, rack, sugerida, override, motivo, usuario y fecha/hora) |
| RF-024 | `classification_history.occurred_at`/`created_at` con default del servidor |
| RF-025 | `classification_history.user_id`; `created_by_id`/`updated_by_id` en catálogo; tomados de la sesión |
| RF-026 | `packages.current_zone_id`/`current_rack_id` + último registro de `classification_history` (`idx_classification_history_package_occurred`) |
| RF-027 | Append-only en `classification_history` (§9.1, §11) |
| RF-028 | Consulta ordenada `occurred_at ASC, created_at ASC, id ASC` del historial y ubicación vigente |
| RF-029 | Paquete `received`: `current_zone_id`/`current_rack_id` NULL; respuesta informa pendiente de clasificación |
| RF-030 | Rechazo `404` sin devolver datos de otro paquete |
| RF-031 | `packages.version` + `expected_version` en la actualización condicional |
| RF-032 | Actualización atómica de `packages` + historial en una transacción; solo una versión gana; la otra recibe conflicto |
| RF-033 | `zones` (name, is_active, created_by_id/updated_by_id, timestamps) |
| RF-034 | `racks` (`zone_id`, code, is_active, auditoría) |
| RF-035 | `postal_code_rules` (`zone_id`, rango inclusivo, is_active, auditoría) |
| RF-036 | `chk_postal_code_rules_range_order` + `excl_postal_code_rules_active_range` |
| RF-037 | Validación en servicio de zona activa y rack activo de la zona elegida |
| RF-038 | Desactivación solo cambia `is_active`; FK `ON DELETE RESTRICT` conserva paquetes e historial |
| RF-039 | Servicio verifica existencia de zona y rack activos disponibles antes de clasificar; rechazo sin cambios |
| RF-040 | `suggested_zone_id = NULL`, `is_override = false` forzado por `chk_classification_history_override`; `reason` opcional |
| RF-041 | `zones.is_active = true` + `updated_by_id`/`updated_at` |
| RF-042 | `racks.is_active = true` con verificación de zona activa en servicio |
| RF-043 | Validación de servicio que rechaza reactivar rack con zona inactiva; sin cambio en el rack |
| RF-044 | `postal_code_rules.is_active = true` |
| RF-045 | `excl_postal_code_rules_active_range` + validación de servicio; rechazo sin cambio |
| RF-046 | Servicio exige `zones.is_active` para ofrecer racks/reglas; no modifica `racks.is_active` ni `postal_code_rules.is_active` |
| RF-047 | Servicio vuelve a ofrecer racks/reglas activos al reactivar la zona (mismo estado de filas) |
| RF-048 | Nueva fila en `classification_history` con `postal_code_previous`/`postal_code_new` y misma zona/rack cuando solo cambia el CP; override recalculado |

## 13. Diferido

No se modela aquí porque las specs aprobadas no lo definen:

- **Estados posteriores a `classified` y cadena de custodia / `PackageEvent`
  genérico:** SPEC-003/SPEC-004.
- **Validación de `security_digit` en la entrega (PoD):** fuera de alcance de
  SPEC-001; SPEC-004.
- **Datos del destinatario en paquetes con QR:** el QR no los provee y SPEC-001
  no los exige; quedan `NULL` hasta que otra spec los defina.
- **Geocodificación, coordenadas y PostGIS:** fuera de alcance de SPEC-002;
  corresponden a la spec de ruteo/geolocalización (SPEC-003/SPEC-004).
- **Multi-tenant / multi-hub:** diferido a post-MVP (`docs/MVP.md` §4).
- **Log de intentos de duplicado rechazados:** si el negocio exige persistirlos,
  requiere una spec nueva.
- **Datos de clientes de Mercado Libre** (razón social, contacto, tarifas):
  SPEC-007 o el alta de clientes, que SPEC-001 deja fuera de alcance.
- **Consulta y visualización de eventos de seguridad:** SPEC-005 (SPEC-006 solo
  exige el registro en `security_events`).
- **Listado o cierre de sesiones activas de otros usuarios por `admin`:**
  explícitamente fuera de alcance de SPEC-006.
- **Historial de contraseñas, expiración periódica obligatoria y MFA/SSO:**
  fuera de alcance de SPEC-006.
- **Rate limiting por IP y allowlist CORS:** configuración/Redis, no tablas
  relacionales.
- **Historial versionado completo de cambios de catálogo:** SPEC-002 exige la
  atribución del cambio en la fila del catálogo; su historial completo requeriría
  una spec nueva.
- **Control de capacidad, ocupación o exclusividad de racks, impresión de
  etiquetas de rack y asignación automática de rack:** fuera de alcance de
  SPEC-002.
- **Borrado físico de zonas, racks, reglas o registros del historial:** fuera de
  alcance; el ciclo de vida es desactivación y reactivación.

## Historial de cambios

| Versión | Fecha | Autor | Cambio |
|---------|-------|-------|--------|
| 1.0.0 | 2026-10-31 | @architect-agent | Publicación inicial derivada de SPEC-001 (aprobada v1.0.0) |
| 2.0.0 | 2026-12-25 | @architect-agent | Ampliación derivada de SPEC-006 y SPEC-002: `users` definitivo (rol, Argon2id, cambio obligatorio, bloqueo), `auth_sessions`, `refresh_tokens`, `security_events`; `packages` con `classified`, código postal, ubicación vigente y versión optimista; `zones`, `racks`, `postal_code_rules` y `classification_history` inmutable |

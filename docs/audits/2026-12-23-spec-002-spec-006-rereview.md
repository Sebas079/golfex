# Re-auditoría — SPEC-006 y SPEC-002 tras correcciones

- **Fecha:** 2026-12-23
- **Auditor:** `@auditor-agent`
- **Rama:** `feature/specs` (sin cambio de rama, commit ni push)
- **Objeto:** verificar punto por punto los hallazgos del informe
  `docs/audits/2026-12-23-spec-002-spec-006-review.md` tras las correcciones
  del `@architect-agent`:
  - `docs/specs/SPEC-006-acceso-y-roles/spec.md` — v0.3.0, 68 RF
  - `docs/specs/SPEC-002-clasificacion-y-ubicacion/spec.md` — v0.2.0, 48 RF
- **Fuentes revisadas:** ambas specs completas, `CONSTITUCION.md`, `AGENTS.md`,
  `docs/engineering-standards.md`, `docs/MVP.md`,
  `docs/specs/SPEC-001-recepcion-y-escaneo/spec.md`, `Memory.md`,
  `docs/specs/INDEX.md` y estado/diff de Git.

## Evidencia ejecutada

- Validación programática de IDs y EARS:
  - SPEC-006: 68 RF únicos, correlativos 1..68, sin duplicados ni omisiones,
    todos dentro de la sección de requisitos funcionales; 68/68 cumplen el
    patrón EARS (`EL SISTEMA`/`CUANDO`/`SI`/`MIENTRAS`/`DONDE`).
  - SPEC-002: 48 RF únicos, correlativos 1..48, sin duplicados ni omisiones;
    48/48 cumplen el patrón EARS.
  - Todas las referencias `RF-xxx` citadas en ambos documentos resuelven a una
    definición existente; sin IDs malformados.
- `bash scripts/ci/check-memory.sh Memory.md` → ✅ `Memory.md: 50/50 líneas`.
- `bash scripts/ci/check-tasks.sh docs/specs` → ✅
  `SPEC-001-recepcion-y-escaneo: 21/22 tareas (95%)`; `Todos los task.md son
  válidos`. SPEC-002 y SPEC-006 no tienen `task.md`, lo cual es correcto antes
  de `approved` (INDEX muestra `0/0` para ambas).
- `sync-index` sobre una copia temporal de `docs/specs` → ✅ sin drift: el
  `INDEX.md` del repo es idéntico al regenerado.
- `git status --short`: rama `feature/specs`; modificados sin commit `AGENTS.md`,
  `Memory.md`, `docs/MVP.md`, `docs/specs/INDEX.md`; sin trackear
  `docs/audits/` y los directorios de SPEC-002/SPEC-006.
- No hay tests de implementación ni cobertura aplicables: ambas specs siguen en
  `in-review` y no existe código ni `task.md` asociados.

---

## 1. Verificación de hallazgos previos — SPEC-006

| Hallazgo previo | Verificación en v0.3.0 | Estado |
|---|---|---|
| **ALTO** Matriz incompleta (SPEC-001 RF-004/RF-009, SPEC-002 consulta/historial/catálogo, ambigüedad `admin`) | Matriz `:73-94` incluye: asociar cliente externo (SPEC-001 RF-004) `:79`, búsqueda de clientes `:80`, listado/estado de paquetes `:78`, duplicados `:77`, clasificación/reubicación `:83`, consulta de ubicación e historial (SPEC-002 RF-003/RF-028) `:84`, catálogo de zonas/racks/reglas solo `supervisor` `:85`. `admin` excluye explícitamente el catálogo del depósito y las operaciones de depósito/móvil `:89`; denegación por defecto `:90`; RF-030/RF-031 (`:184-190`) alineados con la matriz y specs funcionales | ✅ Resuelto |
| **ALTO** Inicialización del primer `admin` sin control de acceso ni auditoría | Actor “Operador de plataforma” `:46-47`; RF-047 `:228-230` (operación de plataforma fuera de la API pública, no accesible anónimamente, solo sin `admin` activo); RF-048 `:231-233` (rechazo vía API pública, sin autorización o con admin activo); evento de inicialización en RF-066 `:289-293`; casos límite `:366-368`; criterios/demo `:421-423` y `:431-434` | ✅ Resuelto |
| **MEDIO** Exclusión de autorización por objeto (`docs/engineering-standards.md §4.2`) | `Fuera de alcance` `:390-394` aclara que la exclusión es solo dentro de la matriz de roles de SPEC-006 y que la autorización por objeto se definirá en SPEC-003/SPEC-004 conforme al estándar | ✅ Resuelto |
| **MEDIO** Logout solo revocaba refresh token | RF-008 `:118-120`: revoca sesión, invalida refresh y access token vigente, limpia cookie web; RF-009 `:121-122` borrado en Android; caso límite `:332-334`; demo `:416-417` | ✅ Resuelto |
| **MEDIO** Vigencia y canal del refresh ambiguos | RF-013 `:131-133` fija vigencia absoluta (7 días web / 30 días Android) desde la autenticación inicial no extendida por rotación; RF-014 `:134-136` determina el canal en el servidor según el punto de acceso y no acepta canal declarado por el cliente; casos límite `:335-339` | ✅ Resuelto |
| **MEDIO** H6 prometía consulta de eventos sin RF/matriz | H6 `:61-63` aclara que la consulta/visualización corresponde a SPEC-005; `Fuera de alcance` `:400-401` delega la interfaz a SPEC-005 y mantiene el registro en SPEC-006 | ✅ Resuelto |
| **MEDIO** RF-052 no estaba en EARS | Ahora RF-060 `:266-269`: “CUANDO la app Android almacene tokens de sesión, EL SISTEMA (la app Android) los almacenará…”; verificado 68/68 EARS | ✅ Resuelto |
| **MEDIO** RF-057 (transición) no verificable | Ahora RF-065 `:283-285`: exige login con usuario y contraseña para emitir sesiones en web y Android; el token simple solo se acepta en `local`/`dev` y no emite sesiones | ✅ Resuelto |
| **MEDIO** `Memory.md` desactualizado (60 RF / 7 estados) | `Memory.md:32` indica SPEC-006 (68 RF) y SPEC-002 (48 RF) en `in-review`; `Memory.md:48` indica SPEC-002 agrega `classified` y el resto queda para SPEC-003/004; `check-memory.sh` ✅ 50/50 | ✅ Resuelto |
| **BAJO** RF-061..066 fuera de orden | Renumerados: secuencia 1..68 correlativa verificada | ✅ Resuelto |
| **BAJO** `AGENTS.md` desactualizado | `AGENTS.md:55-60` refleja SPEC-001 21/22 (95%), SPEC-006 68 RF v0.3.0 y SPEC-002 48 RF v0.2.0 en `in-review`, y ramas actuales | ✅ Resuelto |

---

## 2. Verificación de hallazgos previos — SPEC-002

| Hallazgo previo | Verificación en v0.2.0 | Estado |
|---|---|---|
| **ALTO compartido** Capacidades ausentes en la matriz de SPEC-006 | SPEC-002 mantiene la definición correcta (operador/supervisor con consulta e historial `:35-45`, `:68-76`, `:144-150`; catálogo solo supervisor `:159-197`, `:279-282`); la matriz de SPEC-006 v0.3.0 ya incorpora esas capacidades (`SPEC-006:83-85`) | ✅ Resuelto |
| **MEDIO** Motivo del override ausente en el historial inmutable | RF-023 `:130-134` incluye “marca de override y motivo del override o de la selección manual (si existe)”; decisiones `:269-270`; criterios `:393-395` | ✅ Resuelto |
| **MEDIO** Corrección de código postal sin cambio de zona/rack no definida (RF-019 vs RF-022/RF-023) | RF-019 `:117-120` no genera registro solo cuando código postal, zona y rack coinciden exactamente; RF-022 `:127-129` exige reconfirmar; RF-048 `:198-202` define actualización y nuevo registro aunque zona y rack no cambien; decisiones `:239-243`, `:273-278`; casos límite `:309-312`, `:340-342` | ✅ Resuelto |
| **BAJO** Override sin zona sugerida | RF-040 `:177-180`: selección manual sin sugerencia con `zona_sugerida = null`, `override = false` y motivo opcional; decisiones `:244-250`; casos límite `:290-293`; criterios/demo `:377-378` | ✅ Resuelto |
| **BAJO** Solapamiento RF-006/RF-007 | RF-006 `:81-83` cubre QR ilegible o formato inválido; RF-007 `:84-86` cubre identificador con formato válido inexistente o paquete sin recepción; casos límite `:296-300` | ✅ Resuelto |
| **BAJO** Reactivación y efecto de desactivar zona | RF-041..RF-047 `:181-197` definen reactivación de zonas, racks (con zona activa), reglas (sin solape) y efecto de desactivar/reactivar zona sobre racks y reglas; decisiones `:251-261`; casos límite `:322-332`; fuera de alcance `:368-369`; criterios `:385-389` | ✅ Resuelto |
| **MEDIO** `Memory.md:48` desactualizado | Actualizado conforme a “estados” de SPEC-002 (`received`/`classified` y resto para SPEC-003/004) | ✅ Resuelto |

---

## 3. Veredictos finales

```text
VEREDICTO: APROBADO
SPEC: SPEC-006 (v0.3.0, 68 RF)
ALCANCE: Re-auditoría de acceso, roles y RBAC tras correcciones
BLOQUEANTES PARA approved: ninguno
EVIDENCIA: 68 RF correlativos y únicos; 68/68 EARS; referencias RF válidas;
check-memory ✅ 50/50; check-tasks ✅; sync-index sin drift; hallazgos
ALTO/MEDIO/BAJO previos verificados como resueltos.
```

```text
VEREDICTO: APROBADO
SPEC: SPEC-002 (v0.2.0, 48 RF)
ALCANCE: Re-auditoría de clasificación y ubicación tras correcciones
BLOQUEANTES PARA approved: ninguno
EVIDENCIA: 48 RF correlativos y únicos; 48/48 EARS; referencias RF válidas;
coherencia con SPEC-001 y con la matriz de SPEC-006 v0.3.0; check-memory ✅
50/50; check-tasks ✅; sync-index sin drift; hallazgos ALTO/MEDIO/BAJO
previos verificados como resueltos.
```

---

## 4. Hallazgos residuales (no bloqueantes)

- [BAJO] `docs/specs/SPEC-006-acceso-y-roles/spec.md:11` — El frontmatter
  declara `related: ["SPEC-001"]`, pero la matriz y los casos citan
  explícitamente SPEC-002 (`:83-85`, `:339`). **Acción:** agregar `"SPEC-002"`
  a `related` en la próxima edición (no afecta INDEX ni el contenido funcional).

- [BAJO] `docs/specs/SPEC-006-acceso-y-roles/spec.md:39-40`, `:42-43`, `:77`,
  `:81`, `:89` — Quedan dos ambigüedades de redacción:
  (a) el actor dice que el `supervisor` “además interviene en duplicados e
  incidencias”, mientras la matriz asigna confirmar/rechazar duplicados a
  `operador` y `supervisor` (`:77`) y reserva “Intervenir en duplicados e
  incidencias” solo a `supervisor` (`:81`), sin que otra spec defina aún
  “incidencias”; (b) la descripción del `admin` dice “configuración del
  sistema” (`:43`) mientras la matriz la acota excluyendo el catálogo del
  depósito y operaciones de depósito/móvil (`:89`).
  **Acción:** alinear la redacción de actores con la matriz (el operador
  confirma/rechaza duplicados de SPEC-001; la intervención/incidencias del
  supervisor se detallará cuando la spec correspondiente la defina; el `admin`
  administra configuración de plataforma sin catálogo ni operación de depósito).

- [BAJO] Gobernanza Git (`feature/specs`) — Las correcciones de specs,
  `Memory.md`, `AGENTS.md`, `docs/MVP.md`, `INDEX.md` y `docs/audits/` están sin
  commit; los directorios de SPEC-002/SPEC-006 están sin trackear.
  **Acción:** commit en `feature/specs` referenciando `SPEC-006`/`SPEC-002`
  (y los RF/T aplicables) antes de integrar a `main`; no ejecutado por el
  auditor por su alcance de solo lectura.

No se detectaron hallazgos CRÍTICOS ni ALTO/MEDIO residuales, secretos,
contradicciones con SPEC-001/ERD/OpenAPI, ni desalineación de `Memory.md`,
`AGENTS.md` o `INDEX.md`.

---

## 5. Condiciones para el pase a `approved`

- Ratificación del Product Owner sobre los parámetros y decisiones de alcance
  que ambas specs declaran ratificar con la aprobación
  (`SPEC-006:467-477`, `SPEC-002:400-403`).
- Actualizar el `status` a `approved` y la versión/fecha de aprobación en ambas
  specs (lo realiza el `@architect-agent`; el auditor no edita specs).
- Recién con `approved`, crear `task.md` con tareas `T-xxx` trazables a cada
  `RF-xxx` y derivar las actualizaciones de `docs/architecture/erd.md` y
  `docs/architecture/openapi.yaml` (usuarios/credenciales/sesiones/eventos,
  estado `classified`, código postal, catálogo zonas/racks/reglas e historial
  inmutable), validándolas en CI.
- Incorporar las observaciones BAJO en la misma edición o en una edición
  editorial posterior, sin bloquear la aprobación.
- Antes de mergear a `main`, commit trazable de los cambios en
  `feature/specs`.

No se modificaron las specs ni ningún archivo fuera de `docs/audits/`. No se
cambió de rama y no se realizó commit ni push.

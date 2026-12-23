---
id: SPEC-002
title: Clasificación y ubicación de paquetes en depósito
status: approved
version: 1.0.0
owner: "@architect-agent"
approvers: ["@auditor-agent", "Product Owner"]
created: 2026-12-22
updated: 2026-12-23
depends_on: ["SPEC-001", "SPEC-006"]
related: []
---

# SPEC-002 — Clasificación y ubicación de paquetes en depósito

> Esta spec describe **QUÉ** y **POR QUÉ**. Stack, arquitectura, ERD, OpenAPI y
> firmas de funciones viven en `docs/architecture/` y en el plan técnico.

## Contexto y objetivo

SPEC-001 registra el ingreso de cada paquete al depósito y lo deja en estado
`received`, pero no registra dónde queda guardado físicamente ni a qué zona de
reparto pertenece. Para encontrarlo, preparar el despacho (SPEC-003) y auditar
quién lo movió, el depósito necesita clasificar cada paquete: capturar el
código postal de destino, sugerir una zona logística según el rango de códigos
postales, permitir que el operador confirme o corrija esa zona y asignar un rack
físico. Esta spec define la clasificación, la ubicación vigente, su historial
auditable y la consulta de esa ubicación. El código postal no viene en el QR de
Mercado Libre ni es obligatorio en la carga manual de SPEC-001; por eso esta
spec define su captura durante la clasificación. El modelo de datos y los
contratos derivados (ERD y OpenAPI) se actualizarán después de la aprobación.

## Usuarios / actores

- **Operador de depósito (`operador`):** identifica el paquete, captura el
  código postal, confirma o corrige la zona sugerida, asigna el rack y consulta
  la ubicación y el historial.
- **Supervisor de depósito (`supervisor`):** realiza las mismas operaciones que
  el operador, administra el catálogo de zonas, racks y reglas de códigos
  postales, y audita la ubicación y el historial.
- **Repartidor (`repartidor`):** no clasifica ni opera el depósito; todas las
  operaciones de esta spec le quedan denegadas por defecto.
- **Administrador (`admin`):** no clasifica, no reubica ni administra el
  catálogo del depósito; sus funciones de administración de acceso pertenecen a
  SPEC-006. Queda denegado por defecto en esta spec.
- **Usuario no autenticado:** no puede realizar ninguna operación.
- **Cliente / Mercado Libre:** no interactúa con el sistema en esta spec.

## Historias de usuario

- H1: Como operador quiero clasificar un paquete recibido indicando su código
  postal para que el sistema me sugiera la zona y yo asigne el rack
  correspondiente.
- H2: Como operador quiero corregir la zona sugerida, dejando registrado el
  motivo si lo indico, para reflejar excepciones operativas sin perder
  trazabilidad.
- H3: Como operador quiero reubicar un paquete ya clasificado cuando cambia de
  rack o de zona, conservando su historial.
- H4: Como supervisor quiero consultar la ubicación y el historial de un
  paquete para auditar quién lo clasificó o movió y cuándo.
- H5: Como supervisor quiero mantener las zonas, los racks y los rangos de
  códigos postales para que las sugerencias reflejen la operación del depósito.
- H6: Como operador quiero buscar un paquete por QR o por código de seguimiento
  para conocer su ubicación vigente o saber si aún no fue clasificado.

## Requisitos funcionales (criterios de aceptación en EARS)

- RF-001: EL SISTEMA permitirá clasificar y reubicar paquetes únicamente a
  usuarios autenticados con rol `operador` o `supervisor`.
- RF-002: SI el usuario no está autenticado o su rol no está autorizado para
  la operación solicitada (incluidos `repartidor` y `admin`), ENTONCES EL
  SISTEMA rechazará la operación con un aviso de permiso denegado, sin
  modificar datos.
- RF-003: EL SISTEMA permitirá consultar la ubicación vigente y el historial
  de clasificación de un paquete únicamente a usuarios con rol `operador` o
  `supervisor`.
- RF-004: CUANDO el operador escanea el QR de un paquete, EL SISTEMA
  identificará el paquete por el `id` del QR.
- RF-005: CUANDO el operador ingresa un código de seguimiento, EL SISTEMA
  identificará el paquete por ese código.
- RF-006: SI el QR no puede interpretarse o el identificador escaneado o
  ingresado tiene formato inválido, ENTONCES EL SISTEMA rechazará la
  identificación con el motivo, sin escribir cambios.
- RF-007: SI el identificador tiene formato válido y no corresponde a un
  paquete existente o el paquete no tiene recepción registrada, ENTONCES EL
  SISTEMA rechazará la operación con el motivo, sin escribir cambios.
- RF-008: CUANDO el operador identifica un paquete en estado `received`, EL
  SISTEMA mostrará el código postal de destino registrado o solicitará su
  ingreso si falta.
- RF-009: SI el código postal ingresado no tiene exactamente 4 dígitos
  numéricos, ENTONCES EL SISTEMA lo rechazará y solicitará un valor válido, sin
  modificar el paquete.
- RF-010: CUANDO se registra una clasificación, reubicación o corrección de
  código postal, EL SISTEMA asociará al paquete el código postal de destino
  utilizado.
- RF-011: CUANDO el paquete tiene un código postal y existe una regla activa
  que lo incluye con una zona activa, EL SISTEMA sugerirá esa zona al operador.
- RF-012: SI no existe una regla activa aplicable al código postal o la zona
  de la regla está inactiva, ENTONCES EL SISTEMA informará que no hay zona
  sugerida y requerirá que el operador seleccione una zona activa.
- RF-013: CUANDO el operador confirma la zona sugerida o selecciona manualmente
  otra zona activa, EL SISTEMA usará esa zona como zona elegida para la
  clasificación.
- RF-014: SI existe una zona sugerida activa y la zona elegida difiere de ella,
  ENTONCES EL SISTEMA registrará la operación como override (`override = true`)
  con el usuario, la fecha y hora, y el motivo si el operador lo ingresó.
- RF-015: EL SISTEMA exigirá seleccionar un rack activo perteneciente a la zona
  elegida antes de confirmar la clasificación.
- RF-016: SI el rack indicado no existe, está inactivo o no pertenece a la zona
  elegida, ENTONCES EL SISTEMA rechazará la clasificación con el motivo, sin
  modificar el paquete.
- RF-017: CUANDO el operador confirma la zona y el rack de un paquete en estado
  `received`, EL SISTEMA registrará la ubicación vigente y cambiará el estado
  del paquete a `classified`.
- RF-018: CUANDO la clasificación se completa, EL SISTEMA mostrará una
  confirmación con el código del paquete, la zona y el rack asignados.
- RF-019: SI el paquete ya está en estado `classified` y el código postal, la
  zona y el rack solicitados coinciden exactamente con los valores vigentes,
  ENTONCES EL SISTEMA informará que la ubicación ya está vigente y no registrará
  un nuevo cambio en el historial.
- RF-020: CUANDO un operador autorizado cambia la zona o el rack de un paquete
  en estado `classified`, EL SISTEMA registrará la nueva ubicación como
  reubicación auditada y mantendrá el estado `classified`.
- RF-021: SI el paquete está en un estado distinto de `received` o `classified`,
  ENTONCES EL SISTEMA rechazará la clasificación o reubicación con el motivo,
  sin modificar el paquete.
- RF-022: CUANDO el operador corrige el código postal de un paquete en estado
  `classified`, EL SISTEMA recalculará la zona sugerida y exigirá confirmar el
  código postal, la zona y el rack antes de registrar el cambio.
- RF-023: EL SISTEMA mantendrá por paquete un historial inmutable de
  clasificaciones, reubicaciones y correcciones de código postal con usuario,
  fecha y hora, código postal anterior y nuevo cuando cambie, zona y rack
  anteriores y nuevos, zona sugerida, marca de override y motivo del override o
  de la selección manual (si existe).
- RF-024: EL SISTEMA generará la fecha y hora de cada registro del historial
  con el reloj del servidor.
- RF-025: EL SISTEMA atribuirá cada clasificación, reubicación, corrección de
  código postal y cambio de catálogo al usuario autenticado, sin aceptar la
  identidad declarada por el cliente.
- RF-026: EL SISTEMA conservará una única ubicación vigente por paquete,
  correspondiente al último registro del historial.
- RF-027: EL SISTEMA impedirá modificar o eliminar registros del historial de
  clasificación.
- RF-028: CUANDO el operador o el supervisor consulta un paquete clasificado
  por QR o código de seguimiento, EL SISTEMA mostrará su estado, código postal,
  zona, rack vigentes y el historial cronológico del más antiguo al más
  reciente.
- RF-029: CUANDO el operador o el supervisor consulta un paquete en estado
  `received`, EL SISTEMA informará que está pendiente de clasificación y sin
  ubicación asignada.
- RF-030: SI el paquete consultado no existe, ENTONCES EL SISTEMA informará que
  no se encontró, sin mostrar datos de otro paquete.
- RF-031: SI el estado del paquete cambió después de que el operador cargó la
  pantalla de clasificación, ENTONCES EL SISTEMA rechazará la operación con un
  aviso de conflicto, sin registrar cambios.
- RF-032: CUANDO dos operadores envían simultáneamente una clasificación o
  reubicación del mismo paquete, EL SISTEMA aplicará solo una operación y
  rechazará la otra con un aviso de conflicto.
- RF-033: EL SISTEMA permitirá al `supervisor` crear y desactivar zonas
  logísticas.
- RF-034: EL SISTEMA permitirá al `supervisor` crear y desactivar racks
  asociados a una zona.
- RF-035: EL SISTEMA permitirá al `supervisor` definir, modificar y desactivar
  reglas que asocian un rango inclusivo de códigos postales con una zona.
- RF-036: SI el `supervisor` intenta guardar una regla cuyo rango está invertido
  o se solapa con otra regla activa, ENTONCES EL SISTEMA rechazará la regla con
  el motivo.
- RF-037: SI una zona está inactiva, o un rack está inactivo o pertenece a una
  zona inactiva, ENTONCES EL SISTEMA impedirá asignarlo en nuevas
  clasificaciones o reubicaciones.
- RF-038: CUANDO el `supervisor` desactiva una zona o un rack que tienen
  paquetes clasificados, EL SISTEMA conservará la ubicación vigente y el
  historial de esos paquetes.
- RF-039: SI no existe ninguna zona o rack activo disponible, ENTONCES EL
  SISTEMA impedirá completar la clasificación e informará que falta configurar
  el catálogo.
- RF-040: CUANDO el operador selecciona una zona activa sin que exista zona
  sugerida, EL SISTEMA registrará la selección como manual sin sugerencia con
  `zona_sugerida = null`, `override = false` y el motivo si el operador lo
  ingresó.
- RF-041: EL SISTEMA permitirá al `supervisor` reactivar zonas previamente
  desactivadas.
- RF-042: EL SISTEMA permitirá al `supervisor` reactivar racks previamente
  desactivados cuya zona esté activa.
- RF-043: SI el `supervisor` intenta reactivar un rack cuya zona está inactiva,
  ENTONCES EL SISTEMA rechazará la reactivación con el motivo, sin modificar el
  rack.
- RF-044: EL SISTEMA permitirá al `supervisor` reactivar reglas previamente
  desactivadas.
- RF-045: SI el `supervisor` intenta reactivar una regla cuyo rango se solapa
  con otra regla activa, ENTONCES EL SISTEMA rechazará la reactivación con el
  motivo, sin modificar la regla.
- RF-046: CUANDO el `supervisor` desactiva una zona, EL SISTEMA dejará de
  ofrecer sus racks y reglas para nuevas clasificaciones, reubicaciones o
  sugerencias aunque conserven su propio estado.
- RF-047: CUANDO el `supervisor` reactiva una zona, EL SISTEMA volverá a ofrecer
  sus racks y reglas que estén activos.
- RF-048: CUANDO se confirma una corrección de código postal en un paquete
  `classified`, EL SISTEMA actualizará el código postal vigente y registrará un
  nuevo registro en el historial con el código postal anterior y nuevo, la zona
  y el rack resultantes y la marca de override si corresponde, aunque la zona y
  el rack no cambien.

## Requisitos no funcionales

- **NFR-001 Rendimiento:** las operaciones de clasificación, reubicación,
  sugerencia de zona, consulta y mantenimiento del catálogo deben responder en
  ≤ 300 ms en el percentil 95 (API), con hasta 10 operadores concurrentes.
- **NFR-002 Conectividad:** la clasificación opera en el portal web del depósito
  con conexión a internet. Si se pierde la conexión, el sistema bloqueará la
  confirmación de clasificación o reubicación y mostrará un aviso; una operación
  solo se considera exitosa tras la confirmación del servidor y no existe cola
  offline.
- **NFR-003 Seguridad:** autenticación y roles según SPEC-006, con denegación
  por defecto. La identidad y el rol provienen de la sesión autenticada, nunca
  del cuerpo de la petición. Toda entrada se valida en el servidor.
- **NFR-004 Auditoría:** toda clasificación, reubicación, corrección de código
  postal, override y cambio de catálogo queda atribuido a usuario y a fecha/hora
  del servidor. El historial es inmutable. Los intentos rechazados no dejan
  registros de dominio; solo queda su `correlation_id` en los logs.
- **NFR-005 Integridad:** cada operación es atómica: si falla una validación o
  hay conflicto, no deja cambios parciales en el paquete, la ubicación ni el
  historial.
- **NFR-006 Privacidad y logs:** los logs son estructurados e incluyen
  `correlation_id`; nunca registran nombre, dirección o teléfono del
  destinatario, contenido del QR, `hash_code` ni `security_digit`. Los mensajes
  de error visibles no exponen stack traces ni detalles internos.
- **NFR-007 Mensajes:** los mensajes de rechazo visibles para el operador están
  en español e indican el motivo.

## Decisiones aprobadas

Ratificadas por el Product Owner y aprobadas por el `@auditor-agent` el
2026-12-23:

- **Captura del código postal:** el código postal es el del destino del
  paquete. Como SPEC-001 no lo captura (el QR no lo trae y la carga manual solo
  exige dirección en texto libre), se captura en la clasificación si el paquete
  no lo tiene registrado. Se adopta el formato numérico de 4 dígitos,
  conservando ceros a la izquierda. Su corrección posterior se realiza durante
  una reubicación y queda auditada; si el código postal cambia sin cambiar zona
  ni rack, se actualiza el código postal y se registra igualmente un nuevo
  registro inmutable en el historial con código postal anterior y nuevo, zona y
  rack sin cambio y marca de override si corresponde.
- **Zona sugerida y override:** la regla por rango de código postal solo
  sugiere; el operador siempre confirma la zona y asigna el rack. La marca de
  override es `true` únicamente cuando existe una zona sugerida activa y el
  operador elige una zona distinta; en ese caso se registran usuario, fecha/hora
  y motivo opcional. Si no hay zona sugerida, la selección se registra como
  selección manual sin sugerencia (`zona_sugerida = null`, `override = false`),
  con motivo opcional si el operador lo ingresa.
- **Catálogo mínimo:** esta spec incluye el mantenimiento mínimo de zonas,
  racks y reglas de rangos de códigos postales por el `supervisor`, porque sin
  él la clasificación no es operable. Cada rack pertenece a una única zona; una
  zona puede tener varios racks. Un rack puede alojar varios paquetes: en el
  MVP no hay control de capacidad ni de ocupación exclusiva. Las zonas, racks y
  reglas pueden desactivarse y reactivarse. Mientras una zona está inactiva, sus
  racks y reglas no se ofrecen para asignación ni sugerencia aunque conserven su
  propio estado; al reactivar la zona, los racks y reglas que estén activos
  vuelven a estar disponibles. La reactivación de una regla valida que no se
  solape con otra regla activa, y un rack solo puede reactivarse si su zona está
  activa.
- **Estados:** SPEC-002 define únicamente `received` y `classified`. La primera
  clasificación transiciona `received` → `classified`; una reubicación o
  corrección de código postal mantiene `classified`. Cualquier otro estado queda
  para SPEC-003/SPEC-004 y se rechaza en esta spec.
- **Historial y ubicación vigente:** se requiere un historial de
  clasificación/ubicación propio e inmutable, separado del historial de ingresos
  de SPEC-001, donde cada clasificación, reubicación o corrección de código
  postal agrega un registro. El registro incluye el motivo del override o de la
  selección manual cuando existe. La ubicación vigente del paquete es el último
  registro del historial. La representación técnica del historial (registro
  dedicado o eventos) se define en el ERD derivado tras la aprobación.
- **Concurrencia:** se adopta rechazo por conflicto. Una operación basada en un
  estado desactualizado o simultánea a otra sobre el mismo paquete se rechaza
  sin escribir; solo se aplica una. Un reenvío idéntico con el mismo código
  postal, zona y rack ya vigentes no genera un nuevo registro; si el código
  postal cambia, se actualiza y se registra un nuevo historial aunque la zona y
  el rack no cambien.
- **Roles:** `operador` y `supervisor` clasifican, reubican y consultan;
  `supervisor` administra el catálogo. `repartidor` y `admin` quedan denegados
  por defecto en esta spec; la autenticación y la definición completa de roles
  viven en SPEC-006.
- **Operación online:** la clasificación se realiza en el portal web del
  depósito con conexión; sin conexión se bloquea y se avisa, sin
  encolamiento offline.

## Casos límite

- Código postal con formato inválido (letras, longitud distinta de 4 o vacío).
- Código postal válido sin regla activa aplicable, o con regla cuya zona está
  inactiva: se trata como sin zona sugerida; la selección manual de una zona
  activa se registra con `zona_sugerida = null`, `override = false` y motivo
  opcional.
- Configuración o reactivación de regla con rango invertido (desde mayor que
  hasta) o solapado con otra regla activa: se rechaza con el motivo.
- QR ilegible o identificador escaneado o ingresado con formato inválido:
  rechazo con motivo, sin escritura (RF-006).
- Identificador con formato válido que no corresponde a un paquete existente, o
  paquete existente sin recepción registrada: rechazo con motivo, sin escritura
  (RF-007).
- Paquete `received` sin código postal (caso típico de QR y de carga manual):
  se solicita antes de sugerir la zona.
- Doble clasificación secuencial con el mismo código postal, zona y rack: se
  informa que la ubicación ya está vigente, sin nuevo registro.
- Doble clasificación secuencial con distinta zona o rack: se procesa como
  reubicación auditada.
- Zona elegida distinta de una zona sugerida activa: se registra como override
  (`override = true`) con motivo opcional.
- Corrección de código postal sin cambio de zona ni rack: se actualiza el
  código postal y se registra un nuevo registro en el historial con código
  postal anterior y nuevo, zona y rack sin cambio y marca de override si
  corresponde.
- Dos operadores clasificando o reubicando el mismo paquete a la vez: solo se
  aplica una operación; la otra recibe aviso de conflicto y debe recargar.
- Operación enviada con datos desactualizados del paquete: conflicto sin
  escritura.
- Reubicación dentro de la misma zona (cambio de rack) o a otra zona: el rack
  debe existir, estar activo y pertenecer a la zona elegida.
- Rack inexistente, inactivo o de otra zona: rechazo con motivo, sin escritura.
- Rack con varios paquetes: no es error; no hay control de capacidad ni de
  ocupación exclusiva en el MVP.
- Zona o rack desactivados después de haber clasificado paquetes: la ubicación
  vigente y el historial existentes se conservan; no se permiten asignaciones
  nuevas.
- Zona desactivada: sus racks y reglas dejan de ofrecerse para nuevas
  clasificaciones, reubicaciones y sugerencias aunque conserven su estado
  propio. Al reactivar la zona, los racks y reglas que estén activos vuelven a
  estar disponibles.
- Reactivación de un rack con su zona inactiva: rechazo con motivo, sin cambiar
  el estado del rack.
- Reactivación de una regla que se solapa con otra regla activa: rechazo con
  motivo, sin cambiar el estado de la regla.
- Catálogo sin zonas o racks activos y disponibles: no se puede completar la
  clasificación y se informa que falta configurar el catálogo.
- Paquete en estado distinto de `received` o `classified` (estados futuros de
  SPEC-003/SPEC-004): transición rechazada.
- Consulta de paquete `received`: se informa pendiente de clasificación y sin
  ubicación.
- Consulta de paquete inexistente: mensaje de no encontrado.
- Corrección de código postal durante una reubicación: se recalcula la
  sugerencia y se exige reconfirmar código postal, zona y rack antes de
  registrar el cambio.
- Pérdida de conexión durante la operación: se bloquea y se avisa; no se
  registra nada como exitoso hasta la confirmación del servidor.
- Usuario no autenticado o sin rol autorizado (incluidos `repartidor` y
  `admin`): operación denegada sin cambios.
- Falla a mitad de una operación: sin cambios parciales en paquete, ubicación
  ni historial.

## Fuera de alcance

- Asignación automática de rack sin intervención del operador.
- Despacho, bolsines, pallets, manifiestos, handshake de custodia y entrega
  (SPEC-003/SPEC-004).
- Ruteo, VRP, clustering y optimización de picking o de ubicación física.
- Control de capacidad, ocupación o exclusividad de racks.
- Impresión de etiquetas (de paquete o de rack) y generación de códigos de barra.
- Aplicación móvil, modo offline, sincronización diferida y notificaciones.
- Multi-hub y multi-tenant.
- Captura de otros datos del destinatario distintos del código postal (nombre,
  dirección, teléfono) y geocodificación o coordenadas (PostGIS).
- Clasificación por criterios distintos del código postal (peso, volumen,
  prioridad, cliente).
- Autenticación, definición de roles, alta de usuarios y gestión de acceso
  (SPEC-006).
- Modificación de los datos de recepción definidos en SPEC-001.
- Persistir intentos rechazados de clasificación en el historial.
- Eliminación física de zonas, racks, reglas o registros del historial; su ciclo
  de vida es solo desactivación y reactivación.
- Torre de control, tableros, KPIs, BI y facturación (SPEC-005 y post-MVP).

## Criterios de finalización

- Todos los RF de esta spec con tests en verde.
- Cobertura ≥ 80% en los módulos afectados.
- Demo manual del flujo principal: clasificación con zona sugerida confirmada,
  clasificación con override y motivo, código postal sin regla con selección
  manual (`zona_sugerida = null`, `override = false`), asignación de rack,
  cambio de estado a `classified`, consulta de ubicación e historial,
  reubicación auditada, corrección de código postal sin cambio de zona/rack con
  nuevo registro de historial, doble clasificación sin duplicar historial,
  conflicto por concurrencia, rechazo por rack inválido, código postal inválido,
  QR o identificador inválido, paquete inexistente, paquete sin recepción y
  permisos denegados a `repartidor` y `admin`.
- Demo manual del catálogo: alta, desactivación y reactivación de zona, rack y
  regla; rechazo de rango invertido o solapado; rechazo de reactivación de rack
  con zona inactiva; rechazo de reactivación de regla solapada; conservación de
  ubicaciones al desactivar; efecto de desactivar y reactivar una zona sobre sus
  racks y reglas.
- Bloqueo y aviso al perder la conexión durante la clasificación.
- Prueba de rendimiento que verifique p95 ≤ 300 ms con 10 operadores
  concurrentes.
- Historial inmutable verificado (sin modificación ni borrado), con motivo del
  override o de la selección manual cuando existe, y atribuido a usuario y reloj
  del servidor.
- ERD y `openapi.yaml` actualizados a partir de esta spec aprobada y validados
  en CI.
- `task.md` creado tras la aprobación y `Memory.md` actualizado al implementar.

## Dudas abiertas

Ninguna. Las decisiones de alcance fueron ratificadas por el Product Owner y
aprobadas por el `@auditor-agent` el 2026-12-23.

## Historial de cambios

| Versión | Fecha | Autor | Cambio |
|---------|-------|-------|--------|
| 0.1.0 | 2026-12-22 | @architect-agent | Creación inicial a partir del alcance aprobado por el Product Owner y de SPEC-001, ERD, OpenAPI y MVP |
| 0.2.0 | 2026-12-23 | @architect-agent | Correcciones de auditoría: motivo override, corrección de CP, no-sugerencia, RF-006/007, ciclo de catálogo |
| 1.0.0 | 2026-12-23 | @architect-agent | Aprobación PO + @auditor-agent; status approved |

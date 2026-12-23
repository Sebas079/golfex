---
id: SPEC-006
title: Acceso, roles y RBAC
status: approved
version: 1.0.0
owner: "@architect-agent"
approvers: ["@auditor-agent", "Product Owner"]
created: 2026-12-22
updated: 2026-12-23
depends_on: []
related: ["SPEC-001", "SPEC-002"]
---

# SPEC-006 — Acceso, roles y RBAC

> Esta spec describe **QUÉ** y **POR QUÉ**. Stack, arquitectura, ERD, OpenAPI y
> firmas de funciones viven en `docs/architecture/` y en el plan técnico.

## Contexto y objetivo

El MVP exige que cada acción sobre un paquete quede atribuida a una persona y
que cada persona acceda solo a las funciones de su rol, tanto en el portal web
del depósito como en la app Android de los repartidores. SPEC-001 dejó fuera de
alcance la autenticación y modeló `users` de forma mínima y provisional. Esta
spec define el acceso definitivo: inicio de sesión con usuario y contraseña,
sesiones revocables, política de contraseñas, bloqueo por intentos fallidos,
gestión de usuarios por un administrador, los cuatro roles MVP con denegación
por defecto y el registro de eventos de seguridad. También fija la frontera del
token simple de desarrollo `GOFLEX_DEV_ACCESS_TOKEN`, que no es un mecanismo de
producción.

Esta spec **amplía** la entidad `users` provisional del ERD derivado de SPEC-001
(credenciales, rol, estado de bloqueo y sesiones). El ERD y `openapi.yaml` se
derivan de esta spec una vez aprobada; no se definen en este documento.

## Usuarios / actores

- **Operador de depósito (`operador`):** recepción, escaneo y clasificación;
  confirma o rechaza los ingresos duplicados de SPEC-001 conforme a la matriz.
- **Supervisor de depósito (`supervisor`):** incluye las tareas del operador
  (incluida la confirmación o rechazo de duplicados de SPEC-001); su
  intervención en incidencias de depósito queda reservada a este rol y se
  detallará cuando la spec correspondiente las defina.
- **Repartidor (`repartidor`):** opera la app móvil de campo y el PoD.
- **Administrador (`admin`):** gestiona usuarios, roles, desbloqueos y
  configuración de la plataforma, sin incluir el catálogo del depósito ni las
  operaciones de depósito o móvil.
- **Visitante no autenticado:** solo puede iniciar sesión o renovar una sesión;
  no accede a ningún recurso del sistema.
- **Operador de plataforma:** ejecuta la operación de plataforma, fuera de la
  API pública, de inicialización del primer administrador.

## Historias de usuario

- H1: Como operador quiero iniciar sesión con usuario y contraseña para acceder
  a recepción y clasificación sin compartir credenciales.
- H2: Como operador quiero mantener mi sesión activa mientras trabajo para no
  reingresar la contraseña en cada escaneo.
- H3: Como supervisor quiero confirmar o rechazar duplicados e intervenir en
  incidencias de depósito para resolver excepciones sin depender de un
  administrador.
- H4: Como repartidor quiero iniciar sesión en la app Android y que el token
  quede protegido en el dispositivo para trabajar en la calle.
- H5: Como administrador quiero crear, editar, activar y desactivar usuarios
  para controlar quién puede operar el sistema.
- H6: Como administrador quiero desbloquear cuentas bloqueadas y que los
  eventos de seguridad queden registrados para poder investigar incidentes (su
  consulta y visualización corresponde a SPEC-005).
- H7: Como usuario quiero cambiar mi contraseña y cerrar sesión para invalidar
  accesos que ya no uso.

## Roles y matriz de permisos

Cada usuario tiene exactamente un rol. Las capacidades no listadas se deniegan
por defecto. La matriz recoge las capacidades ya definidas por SPEC-001 y
SPEC-002; las specs futuras añaden las suyas sin modificar los cuatro roles.

| Capacidad | `operador` | `supervisor` | `repartidor` | `admin` |
|-----------|:----------:|:------------:|:------------:|:-------:|
| Iniciar sesión, renovar sesión, cerrar sesión y cambiar la contraseña propia | ✓ | ✓ | ✓ | ✓ |
| Registrar ingresos de paquetes: escaneo QR y carga manual (SPEC-001) | ✓ | ✓ | — | — |
| Confirmar o rechazar ingresos duplicados (SPEC-001 RF-005 a RF-007) | ✓ | ✓ | — | — |
| Consultar/listar paquetes y su estado de recepción (SPEC-001) | ✓ | ✓ | — | — |
| Asociar un cliente a un paquete externo (SPEC-001 RF-004) | ✓ | ✓ | — | — |
| Buscar clientes por nombre o ID (SPEC-001 RF-009) | ✓ | ✓ | — | — |
| Intervenir en incidencias de depósito (alcance a definir por la spec correspondiente) | — | ✓ | — | — |
| Consultar historial y auditoría de recepción (SPEC-001 H4) | — | ✓ | — | — |
| Clasificar paquetes, reubicarlos y asignar ubicación (SPEC-002) | ✓ | ✓ | — | — |
| Consultar ubicación e historial de clasificación (SPEC-002 RF-003 y RF-028) | ✓ | ✓ | — | — |
| Administrar el catálogo de zonas, racks y reglas de códigos postales, incluida su desactivación y reactivación (SPEC-002) | — | ✓ | — | — |
| Operar la app móvil de campo y registrar PoD (SPEC-004) | — | — | ✓ | — |
| Gestionar usuarios: alta, edición de nombre visible y rol, activación/desactivación y desbloqueo | — | — | — | ✓ |
| Restablecer la contraseña de otros usuarios con una contraseña temporal | — | — | — | ✓ |
| Administrar la configuración de la plataforma (excluye el catálogo del depósito y las operaciones de depósito o móvil) | — | — | — | ✓ |
| Cualquier otra capacidad, incluidas las de SPEC-003, SPEC-005 y SPEC-007 hasta que su spec la asigne explícitamente | — | — | — | — |

> La inicialización del primer `admin` no es una capacidad de ningún rol de
> aplicación: es una operación de plataforma fuera de la API pública (ver
> Gestión de usuarios, RF-047 y RF-048).

## Requisitos funcionales (criterios de aceptación en EARS)

### Autenticación y sesión

- RF-001: EL SISTEMA exigirá una sesión autenticada y vigente para toda
  operación distinta de iniciar sesión o renovar una sesión, salvo la excepción
  de desarrollo definida en esta spec.
- RF-002: CUANDO un usuario envía un nombre de usuario y una contraseña válidos
  correspondientes a una cuenta activa y no bloqueada, EL SISTEMA iniciará una
  sesión autenticada y emitirá un access token JWT con vida útil máxima de
  15 minutos.
- RF-003: CUANDO el inicio de sesión es válido, EL SISTEMA emitirá además un
  refresh token de un solo uso asociado a esa sesión.
- RF-004: EL SISTEMA verificará toda contraseña contra un hash Argon2id y nunca
  almacenará ni comparará contraseñas en texto plano.
- RF-005: SI el nombre de usuario o la contraseña son incorrectos, ENTONCES EL
  SISTEMA rechazará el inicio de sesión con un mensaje genérico que no revele si
  el nombre de usuario existe.
- RF-006: SI la cuenta del usuario está inactiva, ENTONCES EL SISTEMA rechazará
  el inicio de sesión con el mismo mensaje genérico de credenciales inválidas.
- RF-007: EL SISTEMA comparará los nombres de usuario sin distinguir mayúsculas
  ni espacios exteriores.
- RF-008: CUANDO un usuario autenticado cierra sesión, EL SISTEMA revocará la
  sesión actual, invalidará su refresh token y su access token vigente, y en el
  portal web limpiará la cookie de sesión.
- RF-009: CUANDO un usuario cierra sesión en la app Android, EL SISTEMA (la app
  Android) borrará los tokens almacenados en el dispositivo.
- RF-010: CUANDO un cliente presenta un refresh token válido y vigente, EL
  SISTEMA rotará la sesión emitiendo un nuevo access token y un nuevo refresh
  token, e invalidará el refresh token presentado.
- RF-011: SI un refresh token está revocado, expiró o es desconocido, ENTONCES
  EL SISTEMA rechazará la renovación.
- RF-012: SI un refresh token ya utilizado se presenta nuevamente, ENTONCES EL
  SISTEMA rechazará la renovación y revocará la sesión a la que pertenece ese
  token.
- RF-013: EL SISTEMA limitará toda sesión a una vigencia absoluta de 7 días en
  el portal web y 30 días en la app Android, contada desde la autenticación
  inicial y no extendida por la rotación de refresh tokens.
- RF-014: EL SISTEMA determinará el canal (portal web o app Android) en el
  servidor según el punto de acceso de la autenticación y no aceptará un canal
  declarado por el cliente.
- RF-015: SI un access token expiró, ENTONCES EL SISTEMA rechazará la petición
  como no autorizada y el cliente podrá renovar la sesión con un refresh token
  válido.
- RF-016: SI un access token pertenece a una sesión revocada o a una cuenta
  inactiva, ENTONCES EL SISTEMA rechazará la petición como no autorizada.

### Contraseñas

- RF-017: EL SISTEMA exigirá que toda contraseña tenga entre 12 y 128
  caracteres y contenga al menos una letra minúscula, una mayúscula, un dígito
  y un carácter especial.
- RF-018: SI una contraseña no cumple la política o coincide con el nombre de
  usuario o el nombre visible, ENTONCES EL SISTEMA la rechazará como contraseña
  débil.
- RF-019: CUANDO un usuario autenticado presenta su contraseña actual y una
  nueva contraseña válida, EL SISTEMA actualizará el hash de su contraseña.
- RF-020: SI la contraseña actual presentada no coincide, ENTONCES EL SISTEMA
  rechazará el cambio sin modificar la contraseña.
- RF-021: CUANDO un usuario cambia su contraseña, EL SISTEMA revocará todas sus
  sesiones activas y exigirá un nuevo inicio de sesión.

### Bloqueo por intentos fallidos

- RF-022: EL SISTEMA contará los intentos fallidos de inicio de sesión
  consecutivos por usuario dentro de una ventana móvil de 15 minutos.
- RF-023: CUANDO un usuario acumula 5 intentos fallidos consecutivos dentro de
  la ventana de 15 minutos, EL SISTEMA bloqueará temporalmente el inicio de
  sesión de ese usuario durante 15 minutos.
- RF-024: MIENTRAS un usuario está bloqueado temporalmente, EL SISTEMA
  rechazará todo intento de inicio de sesión con el mensaje genérico de
  credenciales inválidas.
- RF-025: CUANDO transcurren 15 minutos desde el inicio del bloqueo, EL SISTEMA
  habilitará nuevamente el inicio de sesión del usuario y reiniciará su contador
  de intentos fallidos.
- RF-026: CUANDO un inicio de sesión es exitoso antes de alcanzar el umbral, EL
  SISTEMA reiniciará el contador de intentos fallidos del usuario.
- RF-027: CUANDO un `admin` desbloquea a un usuario bloqueado, EL SISTEMA
  habilitará inmediatamente el inicio de sesión de ese usuario y reiniciará su
  contador de intentos fallidos.
- RF-028: CUANDO varios intentos fallidos llegan de forma concurrente para el
  mismo usuario, EL SISTEMA aplicará el conteo y el bloqueo de forma atómica de
  modo que no se supere el umbral sin bloquear la cuenta.

### Roles y autorización

- RF-029: EL SISTEMA asignará a cada usuario exactamente uno de los cuatro roles
  MVP: `operador`, `supervisor`, `repartidor` o `admin`.
- RF-030: EL SISTEMA autorizará cada operación según la capacidad exigida y el
  rol del usuario autenticado, conforme a la matriz de permisos de esta spec y a
  las capacidades asignadas explícitamente por SPEC-001, SPEC-002 y las futuras
  specs funcionales que las declaren.
- RF-031: EL SISTEMA denegará por defecto toda operación cuya capacidad no esté
  asignada explícitamente al rol del usuario en la matriz de esta spec o en la
  spec funcional que la defina.
- RF-032: SI un usuario autenticado intenta una operación para la que su rol no
  tiene permiso, ENTONCES EL SISTEMA rechazará la operación sin modificar datos.
- RF-033: EL SISTEMA validará la autorización en el servidor en cada petición,
  con independencia de lo que muestre la interfaz.
- RF-034: CUANDO un `admin` cambia el rol de un usuario, EL SISTEMA aplicará el
  nuevo rol a todas las peticiones posteriores del usuario.

### Gestión de usuarios

- RF-035: EL SISTEMA no ofrecerá registro público de usuarios; solo un `admin`
  podrá crear cuentas.
- RF-036: CUANDO un `admin` crea un usuario indicando nombre de usuario, nombre
  visible, rol y contraseña inicial, EL SISTEMA creará la cuenta como activa si
  los datos son válidos.
- RF-037: SI el nombre de usuario ya existe comparando sin distinguir
  mayúsculas ni espacios exteriores, ENTONCES EL SISTEMA rechazará el alta sin
  crear la cuenta.
- RF-038: SI el nombre de usuario o el nombre visible están vacíos o el rol no
  es uno de los cuatro roles MVP, ENTONCES EL SISTEMA rechazará el alta sin
  crear la cuenta.
- RF-039: EL SISTEMA permitirá a un `admin` consultar los usuarios con nombre de
  usuario, nombre visible, rol, estado activo y estado de bloqueo, sin exponer
  hashes de contraseña ni tokens.
- RF-040: CUANDO un `admin` edita el nombre visible o el rol de un usuario, EL
  SISTEMA guardará el cambio.
- RF-041: CUANDO un `admin` desactiva a un usuario, EL SISTEMA impedirá nuevos
  inicios de sesión y revocará todas las sesiones activas de ese usuario.
- RF-042: CUANDO un `admin` reactiva a un usuario, EL SISTEMA habilitará
  nuevamente el inicio de sesión de ese usuario.
- RF-043: EL SISTEMA conservará los usuarios desactivados y su referencia en los
  registros históricos de recepción, sin borrado físico.
- RF-044: SI un `admin` intenta desactivar su propia cuenta, ENTONCES EL SISTEMA
  rechazará la operación.
- RF-045: SI un `admin` intenta quitarse a sí mismo el rol `admin`, ENTONCES EL
  SISTEMA rechazará la operación.
- RF-046: SI una desactivación o un cambio de rol dejaría el sistema sin al
  menos un usuario `admin` activo, ENTONCES EL SISTEMA rechazará la operación.
- RF-047: EL SISTEMA permitirá crear el primer usuario `admin` únicamente
  mediante una operación de plataforma fuera de la API pública, no accesible
  anónimamente y disponible solo mientras no exista ningún `admin` activo.
- RF-048: SI un intento de inicialización del primer `admin` se realiza a través
  de la API pública, sin autorización de plataforma o existiendo ya un `admin`
  activo, ENTONCES EL SISTEMA lo rechazará sin crear la cuenta.
- RF-049: CUANDO un `admin` restablece la contraseña de otro usuario indicando
  una contraseña temporal que cumple la política de contraseñas, EL SISTEMA
  guardará el nuevo hash Argon2id, revocará todas las sesiones activas del
  usuario afectado y marcará que debe cambiar la contraseña en su próximo inicio
  de sesión.
- RF-050: SI la contraseña temporal no cumple la política de contraseñas,
  ENTONCES EL SISTEMA rechazará el restablecimiento sin modificar la contraseña
  ni las sesiones del usuario afectado.
- RF-051: MIENTRAS un usuario tiene un cambio de contraseña pendiente, EL
  SISTEMA solo le permitirá cambiar su contraseña y renovar o cerrar su sesión,
  y le denegará las demás capacidades hasta completar el cambio.
- RF-052: CUANDO el usuario completa el cambio de contraseña pendiente, EL
  SISTEMA levantará la marca y habilitará sus capacidades según su rol.
- RF-053: SI un `admin` intenta restablecer su propia contraseña mediante este
  mecanismo, ENTONCES EL SISTEMA rechazará la operación y solo admitirá el
  cambio con contraseña actual conforme a RF-019.
- RF-054: SI un usuario distinto de `admin` intenta restablecer la contraseña
  de otro usuario, ENTONCES EL SISTEMA rechazará la operación sin modificar la
  contraseña ni las sesiones del usuario afectado.

### Seguridad de canales y dispositivos

- RF-055: EL SISTEMA entregará la sesión del portal web mediante una cookie
  marcada `httpOnly`, `Secure` y `SameSite=Strict`.
- RF-056: EL SISTEMA exigirá un token CSRF válido en toda operación que modifique
  estado iniciada con sesión de cookie.
- RF-057: SI una operación con sesión de cookie modifica estado sin un token CSRF
  válido, ENTONCES EL SISTEMA la rechazará sin modificar datos.
- RF-058: EL SISTEMA solo aceptará solicitudes cross-origin de navegador desde
  los orígenes incluidos explícitamente en la allowlist configurada.
- RF-059: SI el origen de una solicitud cross-origin no está en la allowlist,
  ENTONCES EL SISTEMA rechazará la solicitud sin conceder acceso CORS.
- RF-060: CUANDO la app Android almacene tokens de sesión, EL SISTEMA (la app
  Android) los almacenará exclusivamente en almacenamiento cifrado respaldado
  por Android Keystore y no los escribirá en logs ni en almacenamiento en texto
  plano.
- RF-061: EL SISTEMA no aceptará tokens ni credenciales enviados en la URL de
  una petición.

### Token simple de desarrollo

- RF-062: DONDE el entorno sea `local` o `dev`, EL SISTEMA aceptará el token
  simple de desarrollo configurado en la variable `GOFLEX_DEV_ACCESS_TOKEN` como
  excepción documentada de desarrollo.
- RF-063: SI el entorno es `staging` o producción, ENTONCES EL SISTEMA ignorará
  y rechazará el token simple de desarrollo aunque la variable esté configurada;
  la variable debe permanecer vacía en `staging` y producción.
- RF-064: EL SISTEMA asociará el token simple de desarrollo a un usuario de
  desarrollo con rol `operador` y no le concederá capacidades de `admin`.
- RF-065: EL SISTEMA exigirá inicio de sesión con usuario y contraseña para
  emitir sesiones en el portal web y en la app Android; el token simple de
  desarrollo solo se acepta en `local`/`dev` y no emite sesiones.

### Eventos de seguridad

- RF-066: EL SISTEMA registrará un evento de seguridad para cada inicio de
  sesión exitoso y fallido, bloqueo, desbloqueo, cierre de sesión, renovación,
  revocación, cambio de contraseña, restablecimiento de contraseña (incluidos
  los rechazados), inicialización del primer `admin` (exitosa o rechazada),
  alta, edición, activación y desactivación de usuario y rechazo por permisos.
- RF-067: EL SISTEMA incluirá en cada evento de seguridad la fecha y hora UTC,
  el identificador interno del usuario cuando exista, la acción y el resultado.
- RF-068: EL SISTEMA excluirá de los eventos de seguridad contraseñas, hashes de
  contraseña, tokens, cookies, nombres de usuario y nombres visibles.

## Requisitos no funcionales

- **Rendimiento:** el 95 % de las solicitudes de inicio de sesión, renovación y
  validación de acceso debe responderse en ≤ 300 ms con hasta 50 usuarios
  concurrentes.
- **Límite de tasa:** las solicitudes de inicio de sesión se limitan a 30
  intentos por minuto por dirección IP; los intentos excedentes se rechazan
  temporalmente sin afectar a otros usuarios.
- **Cifrado en tránsito:** en `staging` y producción, todo tráfico de
  autenticación viaja sobre TLS 1.2 o superior.
- **Almacenamiento de secretos:** las contraseñas se almacenan solo como hash
  Argon2id y los refresh tokens solo como hash no reversible; nunca en claro ni
  recuperables desde la base de datos.
- **Logs:** los logs son estructurados en JSON con `correlation_id`, no incluyen
  PII, contraseñas, hashes, tokens ni cookies, y los errores devueltos al
  cliente no exponen stack traces.
- **Cabeceras de seguridad:** el portal web envía CSP, HSTS,
  `X-Content-Type-Options`, `Referrer-Policy` y `Permissions-Policy`.
- **Accesibilidad:** el inicio de sesión y la gestión de usuarios del portal web
  cumplen WCAG 2.1 AA.
- **Fail closed:** si el almacén de usuarios o de sesiones no está disponible,
  el sistema deniega la operación en lugar de conceder acceso.

## Casos límite

- Credenciales inválidas o nombre de usuario inexistente: mensaje genérico sin
  revelar existencia (RF-005).
- Usuario inactivo: se rechaza el login con el mensaje genérico (RF-006) y se
  rechazan sus tokens activos (RF-016).
- Usuario bloqueado que intenta iniciar sesión con contraseña correcta: se
  rechaza sin crear sesión (RF-024).
- Intentos fallidos concurrentes del mismo usuario: el bloqueo se aplica de
  forma atómica al alcanzar el umbral (RF-028).
- Logout: la sesión queda revocada, el access token vigente se rechaza, el
  refresh token deja de renovar, la cookie web se limpia y la app Android borra
  los tokens almacenados (RF-008, RF-009 y RF-016).
- Sesión que alcanza su vigencia absoluta de 7 días (web) o 30 días (Android):
  exige un nuevo inicio de sesión aunque el refresh token se haya rotado
  (RF-013).
- Cliente que intenta declarar el canal (web o Android) en la petición: se
  ignora; el canal lo determina el servidor según el punto de acceso (RF-014).
- Access token expirado: petición rechazada y renovación posible con refresh
  válido (RF-015).
- Refresh token expirado, revocado o desconocido: renovación rechazada
  (RF-011).
- Refresh token reutilizado: se revoca la sesión a la que pertenece (RF-012).
- Dos renovaciones concurrentes con el mismo refresh token: solo una se acepta;
  la otra se rechaza y se trata como reutilización (RF-010 y RF-012).
- Rol insuficiente: operación rechazada sin modificar datos (RF-031 y RF-032).
- Contraseña débil o igual al usuario o nombre visible: rechazada (RF-018).
- Cambio de contraseña con contraseña actual incorrecta: rechazado sin cambios
  (RF-020).
- Cambio de contraseña o desactivación con sesiones activas: todas las sesiones
  quedan revocadas (RF-021 y RF-041).
- Admin intenta desactivarse a sí mismo, quitarse el rol `admin` o dejar el
  sistema sin administradores activos: operación rechazada (RF-044, RF-045 y
  RF-046).
- Alta de usuario con nombre duplicado variando mayúsculas o con espacios
  exteriores: rechazada (RF-037).
- Cambio de rol de un usuario con sesión activa: el nuevo rol aplica desde la
  siguiente petición (RF-034).
- Usuario desactivado con historial de recepciones: se conserva la referencia
  histórica, sin borrado físico (RF-043).
- Token simple de desarrollo enviado en `staging` o producción: rechazado
  (RF-063).
- Operación con cookie sin token CSRF válido u origen fuera de la allowlist:
  rechazada sin modificar datos (RF-057 y RF-059).
- Inicialización del primer administrador cuando ya existe un administrador
  activo, mediante la API pública o sin autorización de plataforma: rechazada
  sin crear la cuenta (RF-048).
- `admin` restablece la contraseña de otro usuario con una contraseña temporal
  válida: se guarda el nuevo hash Argon2id, se revocan sus sesiones activas y
  queda pendiente el cambio de contraseña en el próximo inicio de sesión
  (RF-049).
- Contraseña temporal débil o que no cumple la política: restablecimiento
  rechazado sin modificar la contraseña ni las sesiones del afectado (RF-050).
- Usuario con cambio de contraseña pendiente intenta operar una capacidad
  distinta de cambiar su contraseña o gestionar su sesión: denegado hasta
  completar el cambio (RF-051); al completarlo se levanta la marca y recupera
  las capacidades de su rol (RF-052).
- `admin` intenta restablecer su propia contraseña mediante el mecanismo de
  temporal: rechazado; solo aplica el cambio con contraseña actual (RF-053).
- Usuario distinto de `admin` intenta restablecer la contraseña de otro:
  rechazado sin modificar la contraseña ni las sesiones del afectado (RF-054).

## Fuera de alcance

- SSO, OAuth/OIDC con proveedores externos (Google, Microsoft, etc.).
- Autenticación multifactor (MFA/2FA) y códigos por SMS.
- Recuperación de contraseña por correo electrónico o autoservicio.
- Registro público de usuarios o invitaciones por correo.
- Roles personalizados, más de un rol por usuario o permisos por objeto dentro
  de la matriz de roles de esta spec; la autorización a nivel de objeto
  (p. ej. que un repartidor quede limitado a sus manifiestos y paquetes) se
  definirá en SPEC-003/SPEC-004 conforme a `docs/engineering-standards.md`
  §4.2.
- Historial de contraseñas, expiración periódica obligatoria o CAPTCHA.
- Multi-tenant y multi-hub; el aislamiento por cliente se resuelve en su
  infraestructura según la Constitución.
- Gestión por parte del `admin` de sesiones activas de otros usuarios (listar o
  cerrar sesiones ajenas).
- Interfaz de consulta de eventos de seguridad: esta spec exige el registro; su
  visualización corresponde a SPEC-005.
- Definición funcional de recepción, clasificación, despacho, PoD, torre de
  control y lectura de Mercado Libre: SPEC-001, SPEC-002, SPEC-003, SPEC-004,
  SPEC-005 y SPEC-007 consumen los roles y permisos definidos aquí.
- Contratos técnicos, endpoints, esquemas de datos y migraciones: se derivan en
  ERD y `openapi.yaml` al aprobar esta spec.

## Criterios de finalización

- Todos los RF con tests en verde, incluidos tests de autorización por rol para
  cada capacidad de la matriz y contract tests contra el OpenAPI derivado.
- Cobertura ≥ 80 % en los módulos afectados de backend, frontend web y app
  Android.
- Demo manual: login válido e inválido, bloqueo tras 5 intentos y desbloqueo
  por expiración y por `admin`, rotación y reutilización de refresh, vigencia
  absoluta de sesión no extendida por rotación, logout que revoca la sesión e
  invalida el access token vigente (web limpia cookie; Android borra tokens),
  cambio de contraseña con revocación, alta/edición/desactivación/reactivación
  de usuarios, restablecimiento de contraseña por `admin` con temporal y cambio
  obligatorio en el siguiente inicio de sesión, rechazo de auto-restablecimiento
  y de rol insuficiente, inicialización del primer `admin` solo por operación de
  plataforma y rechazada vía API pública o con un `admin` activo, rechazo de
  CSRF y CORS no permitidos, y token de desarrollo rechazado fuera de
  `local`/`dev`.
- Demo de la matriz: asociación de cliente externo y búsqueda de clientes
  (operador/supervisor), consulta de ubicación e historial de clasificación
  (operador/supervisor), catálogo de zonas/racks/reglas solo `supervisor` y
  configuración de plataforma del `admin` sin incluir el catálogo del depósito.
- Prueba de carga que evidencie p95 ≤ 300 ms con 50 usuarios concurrentes.
- ERD y `openapi.yaml` actualizados y validados en CI.
- Revisión de seguridad sin hallazgos críticos y verificación de que los logs no
  contienen PII, contraseñas ni tokens; los eventos de inicialización del primer
  `admin` y de restablecimiento de contraseña quedan registrados sin datos
  sensibles.
- `Memory.md` actualizado y aprobación del `@auditor-agent`.

## Decisiones aprobadas

Alcance aprobado por el Product Owner el 2026-12-22:

- Login con usuario y contraseña; hash Argon2id, nunca MD5/SHA1.
- Access JWT de vida corta (≤ 15 min) y refresh rotativo con revocación.
- Sesión web en cookie `httpOnly` + `Secure` + `SameSite=Lax/Strict`; CSRF
  activo; CORS con allowlist explícita; app Android con tokens en
  Keystore/almacenamiento cifrado.
- Cuatro roles MVP: `operador`, `supervisor`, `repartidor` y `admin`, con
  matriz de permisos por capacidad y denegación por defecto.
- Gestión de usuarios por `admin` (alta, edición básica de nombre visible y rol,
  activación/desactivación); sin auto-registro público.
- Bloqueo temporal tras intentos fallidos (5 intentos / 15 min, bloqueo de
  15 min), desbloqueo por `admin` o expiración, y eventos de seguridad sin datos
  sensibles.
- `GOFLEX_DEV_ACCESS_TOKEN` solo existe en `local`/`dev` como excepción
  documentada; no es mecanismo de producción y el login real lo reemplaza.
- Logout revoca la sesión (refresh y access token vigente) y limpia la cookie
  web; cambio de contraseña o desactivación revocan las sesiones.

Decisión del Product Owner del 2026-12-23:

- El rol `admin` puede restablecer la contraseña de otro usuario asignando una
  contraseña temporal que cumple la política de contraseñas. El restablecimiento
  guarda el nuevo hash Argon2id, revoca todas las sesiones activas del usuario
  afectado y exige el cambio de contraseña en el próximo inicio de sesión; el
  `admin` no puede aplicar este mecanismo a su propia cuenta y un usuario no
  `admin` es rechazado.

Los parámetros concretos fijados en esta spec (política de contraseñas,
umbrales de bloqueo, vigencia absoluta de sesión, matriz de permisos, alcance de
la excepción de desarrollo y operación de inicialización del primer
administrador) se ratifican junto con la aprobación de la spec.

El Product Owner y el `@auditor-agent` aprobaron esta spec el 2026-12-23
(re-auditoría favorable en
`docs/audits/2026-12-23-spec-002-spec-006-rereview.md`, veredicto APROBADO), por
lo que pasa a `status: approved` con versión 1.0.0.

## Dudas abiertas

Ninguna. La duda sobre el restablecimiento de contraseña por `admin` fue
resuelta por el Product Owner el 2026-12-23. Los parámetros concretos fijados en
esta spec fueron ratificados con la aprobación del Product Owner y del
`@auditor-agent` el 2026-12-23.

## Historial de cambios

| Versión | Fecha | Autor | Cambio |
|---------|-------|-------|--------|
| 0.1.0 | 2026-12-22 | @architect-agent | Creación inicial a partir del alcance aprobado por el Product Owner |
| 0.2.0 | 2026-12-23 | @architect-agent | Decisión del PO: `admin` restablece contraseña de otro usuario con temporal y cambio obligatorio; matriz, eventos, casos límite y criterios actualizados |
| 0.3.0 | 2026-12-23 | @architect-agent | Correcciones de auditoría: matriz, primer admin, logout, refresh, EARS, orden RF (66 → 68 RF correlativos) |
| 1.0.0 | 2026-12-23 | @architect-agent | Aprobación PO + @auditor-agent; status approved |



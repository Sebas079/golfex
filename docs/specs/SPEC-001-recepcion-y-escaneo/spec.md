---
id: SPEC-001
title: Recepción y escaneo de paquetes en depósito
status: approved
version: 1.0.0
owner: "@architect-agent"
approvers: ["@auditor-agent", "Product Owner"]
created: 2026-10-21
updated: 2026-10-21
depends_on: []
related: []
---

# SPEC-001 — Recepción y escaneo de paquetes en depósito

> Esta spec describe **QUÉ** y **POR QUÉ**. Stack, arquitectura, ERD, OpenAPI y
> firmas de funciones viven en `docs/architecture/` y en el plan técnico.

## Contexto y objetivo

Los paquetes de clientes existentes —principalmente envíos de Mercado Libre— se
recolectan en el domicilio del cliente y se transportan al depósito para su
clasificación y posterior despacho a la zona correspondiente. Hoy no existe un
registro confiable de qué paquetes ingresaron físicamente. Esta spec define la
recepción y el escaneo: el punto único donde un paquete pasa a estar bajo
custodia del depósito.

## Usuarios / actores

- **Operador de recepción:** escanea y registra los paquetes que llegan.
- **Supervisor de depósito:** interviene ante duplicados o incidencias (a confirmar).
- **Cliente:** origen del paquete; no interactúa con el sistema en esta spec.
- **Mercado Libre:** provee el QR de cada envío (caso principal).

## Datos del QR (Mercado Libre)

El QR contiene un objeto con estos campos:

| Campo | Significado |
|-------|-------------|
| `id` | Identificador único del envío. |
| `sender_id` | Identificador del cliente remitente. |
| `hash_code` | Hash de seguridad del envío. |
| `security_digit` | Dígito de seguridad usado en la entrega. |

## Historias de usuario

- H1: Como operador de recepción quiero escanear el QR de cada paquete para
  registrar su ingreso y saber a qué cliente pertenece.
- H2: Como operador quiero cargar manualmente un paquete sin QR para que no
  quede fuera del inventario del depósito.
- H3: Como operador quiero que el sistema me avise si un paquete ya fue
  ingresado para decidir si lo vuelvo a registrar.
- H4: Como supervisor quiero saber quién y cuándo registró cada paquete para
  poder auditar la recepción.

## Requisitos funcionales (criterios de aceptación en EARS)

- RF-001: CUANDO el operador escanea un QR válido, EL SISTEMA registrará el
  paquete como recibido en depósito y mostrará el código del paquete, el
  cliente asociado y la fecha y hora del ingreso.
- RF-002: EL SISTEMA obtendrá del QR el identificador único del paquete (`id`)
  y el identificador del cliente remitente (`sender_id`).
- RF-003: CUANDO el operador escanea un paquete, EL SISTEMA asociará el
  paquete al cliente correspondiente al `sender_id`.
- RF-004: SI el `sender_id` del QR no existe en el sistema, ENTONCES EL SISTEMA
  registrará el paquete como externo y permitirá asociarlo manualmente a un
  cliente después.
- RF-005: SI el identificador del paquete ya está registrado, ENTONCES EL
  SISTEMA mostrará una advertencia de duplicado y solicitará confirmación
  explícita antes de registrar un nuevo ingreso.
- RF-006: CUANDO el operador confirme el ingreso de un duplicado, EL SISTEMA
  registrará el nuevo ingreso y conservará el historial del ingreso anterior.
- RF-007: SI el operador rechaza el ingreso de un duplicado, ENTONCES EL
  SISTEMA no modificará el registro existente.
- RF-008: SI el QR no puede leerse o el paquete no tiene QR, ENTONCES EL
  SISTEMA ofrecerá la opción de carga manual.
- RF-009: EL SISTEMA permitirá buscar al cliente por nombre y por ID durante la
  carga manual.
- RF-010: EL SISTEMA exigirá código de seguimiento, nombre e ID de cliente,
  destinatario, dirección y teléfono para aceptar una carga manual; el peso,
  las medidas y la descripción serán opcionales.
- RF-011: SI el cliente no existe, ENTONCES EL SISTEMA creará o reutilizará un
  cliente de tipo externo usando el nombre y el ID ingresados; si no se provee
  ID, usará el cliente genérico `EXTERNO`.
- RF-012: SI el código escaneado no corresponde a un paquete válido, ENTONCES
  EL SISTEMA rechazará el ingreso y mostrará el motivo.
- RF-013: EL SISTEMA registrará para cada ingreso la fecha, la hora y el
  usuario que lo realizó.
- RF-014: CUANDO el ingreso se complete, EL SISTEMA mostrará una confirmación
  visible con el código del paquete y el cliente asociado.
- RF-015: EL SISTEMA almacenará los campos `hash_code` y `security_digit` del
  QR asociados al paquete para su uso en la entrega, sin validarlos durante la
  recepción.

## Requisitos no funcionales

- La recepción opera en el portal web del depósito con conexión a internet. Si
  se pierde la conexión, el sistema bloqueará el escaneo y mostrará un aviso.
- Cada escaneo debe resolverse en ≤ 2 s en el percentil 95 con hasta 10
  operadores concurrentes.
- Los datos del QR no deben exponerse en logs ni en mensajes de error.

## Casos límite

- QR duplicado: se advierte y el operador decide.
- QR ilegible o paquete sin QR: se ofrece carga manual.
- `sender_id` inexistente o ausente.
- Código inválido o QR de un formato desconocido.
- Dos operadores escanean el mismo paquete al mismo tiempo: el primero
  registra y el segundo recibe la advertencia de duplicado.
- Carga manual con campos incompletos.
- Paquete ya registrado con datos distintos a los del nuevo escaneo.
- Falla del lector de QR durante la recepción.

## Fuera de alcance

- Impresión de etiquetas.
- Asignación de zona o rack y ubicación física del paquete: se realiza
  manualmente y no se registra en esta spec.
- Despacho al transportista, ruteo y entrega.
- Alta y edición de clientes, más allá de la identificación y del registro de
  externos que se confirme.
- Aplicación móvil, modo offline y notificaciones.
- Validación de `security_digit` en la entrega (PoD).
- Integración directa con la API de Mercado Libre: solo se lee el QR.

## Criterios de finalización

- Todos los RF con test en verde.
- Demo manual: escaneo válido, duplicado confirmado, duplicado rechazado,
  carga manual con cliente existente, carga manual con cliente externo y QR
  inválido.
- Cobertura ≥ 80% en los módulos afectados.

## Decisiones aprobadas

- Carga manual: código, cliente (nombre/ID), destinatario, dirección y teléfono
  obligatorios; peso, medidas y descripción opcionales.
- Cliente externo: registro reutilizable por ID; sin ID, cliente genérico
  `EXTERNO`.
- Duplicados: cualquier operador con permiso de recepción puede confirmar; la
  decisión queda auditada.
- Recepción online: sin conexión se bloquea el escaneo.
- `hash_code` y `security_digit`: se almacenan, no se validan en recepción.
- `sender_id` inexistente: se marca como externo y se permite asociación
  manual posterior.

## Dudas abiertas

Ninguna. Las decisiones pendientes fueron aprobadas el 2026-10-21.

## Historial de cambios

| Versión | Fecha | Autor | Cambio |
|---------|-------|-------|--------|
| 0.1.0 | 2026-10-21 | @architect-agent | Creación inicial a partir de la entrevista |
| 1.0.0 | 2026-10-21 | @architect-agent | Aprobación de decisiones y paso a `approved` |

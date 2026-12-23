---
title: MVP — GoFlex Platform
status: approved
version: 1.0.1
owner: "@architect-agent"
approvers: ["@auditor-agent", "Product Owner"]
created: 2026-10-31
updated: 2026-11-28
---

# MVP — GoFlex Platform

> Este documento define **qué** entra en el MVP y **qué** queda diferido. No
> reemplaza a las specs: cada capacidad se especifica en su propio
> `docs/specs/SPEC-xxx/spec.md` con requisitos EARS `RF-xxx`.

## 1. Definición

El MVP es la **cadena de custodia completa de un paquete**: desde que ingresa al
depósito hasta que se entrega (o se registra el intento fallido) con prueba
digital de entrega (PoD).

> **Frase guía:** *cada paquete del piloto tiene un rastro verificable de quién lo
> tuvo y cuándo, y toda entrega tiene una prueba válida.*

El MVP no optimiza: **traza**. El ruteo automático, la facturación y el BI son
optimizaciones que solo tienen sentido después de que la custodia funcione.

## 2. Propuesta de valor que valida

1. Saber qué paquetes ingresaron realmente al depósito y quién los recibió.
2. Saber en qué estado está cada paquete en todo momento.
3. Saber quién lo tiene y cuándo cambió de manos.
4. Probar que la entrega ocurrió, con evidencia digital.
5. Sentar la base de datos y eventos para el ruteo y el BI posteriores.

## 3. Alcance incluido

| # | Capacidad | Descripción | Spec |
|---|-----------|-------------|------|
| 1 | Recepción y escaneo | Escaneo de QR de Mercado Libre, carga manual, duplicados y auditoría del ingreso. | SPEC-001 (approved) |
| 2 | Clasificación y ubicación | Asignación de zona por código postal o regla manual y ubicación física (rack) del paquete. | SPEC-002 |
| 3 | Despacho y custodia | Manifiesto, asignación manual a repartidor y handshake de custodia por escaneo cruzado. | SPEC-003 |
| 4 | App móvil y PoD | Manifiesto del repartidor, lista ordenada de paradas, navegación por intents y PoD (foto + GPS + firma/código). | SPEC-004 |
| 5 | Torre de control | Tablero de estados, búsqueda de paquete y auditoría de la cadena de custodia. | SPEC-005 |
| 6 | Acceso y roles | Autenticación JWT y RBAC mínimo (operador, supervisor, repartidor, admin). | SPEC-006 |
| 7 | Lectura de envíos ML | Sincronización de solo lectura de envíos de Mercado Libre para prellenar y conciliar. | SPEC-007 |

## 4. Fuera de alcance (diferido a post-MVP)

- Optimización de rutas (VRP/OR-Tools), clustering DBSCAN y ventanas horarias.
- Offline-first completo con Room bidireccional y resolución de conflictos.
- Escritura de estados de vuelta a Mercado Libre.
- Notificaciones push (FCM).
- Facturación, tarifas y liquidaciones a repartidores.
- BI avanzado (OTD, FTD, costo por paquete, tiempo medio de parada).
- Impresión de etiquetas ZPL/PDF y generación de bolsines/pallets.
- Multi-tenant y multi-hub.
- Mapa embebido con Google Maps SDK; solo se usan intents a apps externas.
- Validación de `security_digit` contra Mercado Libre.

## 5. Decisiones de alcance

Aprobadas por el Product Owner el 2026-10-31.

| Decisión | Valor elegido | Motivo |
|----------|---------------|--------|
| Alcance | Cadena completa hasta PoD | Valida el ciclo real y la propuesta de trazabilidad. |
| Ruteo | Asignación manual + lista ordenada | Cero dependencia de OR-Tools/OSRM; suficiente para el piloto. |
| Offline | Online-first con cola de reintento | Simple y robusto para un piloto urbano; sin sincronización bidireccional. |
| Mercado Libre | Solo lectura de envíos | Bajo riesgo; el estado final se gestiona en GoFlex. |
| Navegación | Intents a Google Maps/Waze | Sin SDK ni costo de API. |
| Métrica de éxito | Trazabilidad completa del piloto | Mide el objetivo real del MVP, no una optimización. |

## 6. Flujo funcional

```mermaid
flowchart LR
    A[QR Mercado Libre] --> B[Recepción<br/>SPEC-001]
    B --> C[Clasificación y rack<br/>SPEC-002]
    C --> D[Manifiesto y handshake<br/>SPEC-003]
    D --> E[App repartidor<br/>SPEC-004]
    E --> F{Entrega}
    F -->|Exitosa| G[PoD válido]
    F -->|Fallida| H[Intento registrado]
    G --> I[Torre de control<br/>SPEC-005]
    H --> I
```

## 7. Desglose en specs

| Spec | Alcance | Depende de | Estado |
|------|---------|------------|--------|
| SPEC-001 | Recepción y escaneo | — | approved |
| SPEC-006 | Acceso, roles y RBAC | — | approved |
| SPEC-002 | Clasificación y ubicación | SPEC-001, SPEC-006 | approved |
| SPEC-003 | Despacho y handshake de custodia | SPEC-001, SPEC-002 | draft |
| SPEC-004 | App móvil del repartidor y PoD | SPEC-003, SPEC-006 | draft |
| SPEC-005 | Torre de control y KPIs básicos | SPEC-003, SPEC-004 | draft |
| SPEC-007 | Lectura de envíos de Mercado Libre | SPEC-001, SPEC-006 | draft |

**Secuencia recomendada:** SPEC-006 → SPEC-002 → SPEC-003 → SPEC-004 →
SPEC-005. SPEC-007 puede ejecutarse en paralelo con SPEC-002/003 y es la primera
candidata a recorte si el timebox se ajusta.

## 8. Métricas de éxito del MVP

| Métrica | Objetivo | Cómo se mide |
|---------|----------|--------------|
| Cobertura de custodia | 100% de paquetes del piloto con eventos de recepción, clasificación, despacho y entrega/intento | Consulta de auditoría por paquete |
| PoD válido | 100% de entregas con foto, GPS, timestamp y firma o código | Validación automática del registro |
| Pérdidas y duplicados | 0 paquetes sin trazabilidad; duplicados solo con confirmación auditada | Reporte de incidencias |
| Reintento de sincronización | 100% de PoD encolados sincronizados tras reconexión, sin duplicar | Test de integración y logs |
| Latencia de escaneo | p95 ≤ 2 s con 10 operadores concurrentes | Prueba de carga |
| Adopción de la app | ≥ 90% de paradas gestionadas desde la app | Eventos de la app vs. total de paradas |

## 9. Piloto

- **Alcance:** 1 hub, 1 cliente (Mercado Libre), 5–10 repartidores.
- **Duración:** 2 semanas.
- **Volumen:** 500–1.000 paquetes.
- **Condición de arranque:** specs aprobadas, ERD/OpenAPI publicados y flujo
  end-to-end demostrado en staging.

## 10. Timebox e hitos

| Semana | Hito |
|--------|------|
| 1–2 | SPEC-006 (acceso) y SPEC-002 (clasificación); ERD y `openapi.yaml`; base Docker/CI. |
| 3–4 | SPEC-003 (despacho) y SPEC-007 (lectura ML). |
| 5–6 | SPEC-004 (app móvil y PoD); pruebas de sincronización. |
| 7 | SPEC-005 (torre de control); integración end-to-end. |
| 8 | Hardening, pruebas de carga, preparación del piloto y auditoría. |

> El timebox es agresivo. Si hay desvío, se recorta primero SPEC-007 y luego el
> tablero avanzado de SPEC-005; **nunca** la custodia ni el PoD.

## 11. Supuestos y riesgos

| Tipo | Descripción | Mitigación |
|------|-------------|------------|
| Supuesto | Hay acceso a muestras reales de QR de Mercado Libre. | Validarlas antes de la semana 3. |
| Supuesto | El piloto opera en zona urbana con cobertura razonable. | La cola de reintento cubre baches cortos. |
| Supuesto | Los repartidores usan Android 8 o superior. | Definir 1–2 dispositivos soportados. |
| Riesgo | Variabilidad del formato de QR de ML. | Parser tolerante y tests con muestras reales. |
| Riesgo | Precisión GPS en interiores. | PoD con GPS aproximado + timestamp + foto. |
| Riesgo | Almacenamiento de fotos en 100 GB NVMe. | WebP comprimido y retención de 90 días. |
| Riesgo | Adopción por parte de los repartidores. | UX mínima, capacitación y métrica de adopción. |
| Riesgo | Timebox de 8 semanas. | Recorte planificado de SPEC-007 y BI. |

## 12. Definición de MVP terminado

- [ ] SPEC-001 a SPEC-007 en estado `implemented` (o recortadas formalmente).
- [ ] Flujo end-to-end demostrable: recepción → clasificación → despacho → PoD → tablero.
- [ ] Cobertura de tests ≥ 80% en backend, frontend y mobile.
- [ ] ERD y `openapi.yaml` actualizados y validados en CI.
- [ ] Piloto de 2 semanas ejecutado con las métricas de la sección 8.
- [ ] `Memory.md` actualizado y auditoría favorable del `@auditor-agent`.

## 13. Próximos pasos

1. ✅ Aprobado por el Product Owner y el `@auditor-agent` el 2026-10-31.
2. El `@architect-agent` redacta SPEC-006 y SPEC-002 en EARS y las deja
   `in-review`.
3. Derivar ERD y `openapi.yaml` de las specs aprobadas.
4. ⏳ Git: `main` existe con commit de recuperación; faltan `staging` y el
   pipeline base.
5. Implementar en el orden de la sección 7.

## Historial de cambios

| Versión | Fecha | Autor | Cambio |
|---------|-------|-------|--------|
| 1.0.0 | 2026-10-31 | Agente principal | Definición inicial del MVP a partir de la entrevista con el Product Owner |
| 1.0.1 | 2026-11-28 | @architect-agent | Estado `approved` alineado con la aprobación del PO del 2026-10-31 |

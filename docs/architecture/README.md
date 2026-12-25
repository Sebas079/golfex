# Arquitectura — GoFlex Platform

Artefactos técnicos derivados de las especificaciones funcionales aprobadas.

| Archivo | Contenido | Estado |
|---------|-----------|--------|
| `erd.md` | Modelo entidad-relación (PostgreSQL 16 + PostGIS) derivado de SPEC-001, SPEC-006 y SPEC-002 | Publicado v2.0.0 (2026-12-25) |
| `openapi.yaml` | Contrato OpenAPI de la API REST/WSS derivado de SPEC-001, SPEC-006 y SPEC-002 | Publicado v2.0.0 (2026-12-25); 6 operaciones activas de SPEC-001 y 33 derivadas marcadas `x-pending: true` |

## Regla de orden

`spec funcional` → `ERD` → `openapi.yaml` → `código`.

No se escriben contratos técnicos ni código sin una spec funcional aprobada.

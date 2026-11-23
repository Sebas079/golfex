# RECOVERY.md — Reconstrucción del repositorio GoFlex

> Fecha de recuperación: 2026-11-23
> Motivo: el disco que contenía `D:\goFlex` quedó ilegible (la PC pide formatearlo).
> El repositorio no se había publicado en un remoto, así que no existía copia externa.

## ¿De dónde salió esta recuperación?

No se recuperó del disco dañado. Se reconstruyó desde la **base de datos local de
sesiones de OpenCode**, que guarda el historial completo de cada conversación y de
cada herramienta ejecutada:

```
C:\Users\sebas\.local\share\opencode\opencode.db
```

Ahí quedaron registrados los contenidos de los archivos leídos, escritos y
editados durante las sesiones del proyecto:

| Sesión | Fecha | Directorio original |
|--------|-------|---------------------|
| "Inicio de proyecto" | 2026-10-20 | `D:\goflex` |
| "Greeting" | 2026-10-30 | `D:\goFlex` |
| "ERD y OpenAPI de SPEC-001" | 2026-10-31 | `d:\goFlex` |
| "Conversación de trabajo retomada" | 2026-11-09 | `D:\goflex` |

La reconstrucción se hizo reproduciendo en orden cronológico las operaciones
`read`, `write` y `edit` sobre cada ruta, tomando siempre el último estado
conocido de cada archivo. Se recuperaron **124 archivos**.

## Estado recuperado

Coincide con el repo tal como estaba el **9 de noviembre de 2026**:

- Rama de trabajo: `feature/frontend`
- `SPEC-001 — Recepción y escaneo`: 12/20 tareas (60%)
- Backend y frontend web cerrados; pendientes: mobile (T-018..T-020),
  QA (T-013..T-015) y DevOps (T-016/T-017).
- El contenido de `Memory.md`, `task.md` y `INDEX.md` es el del 9/11.

## Qué NO se recuperó (y no hace falta)

Son artefactos regenerables o copias externas:

| Elemento | Cómo restaurarlo |
|----------|------------------|
| `frontend-web/node_modules/`, `package-lock.json` | `cd frontend-web; npm install` |
| `frontend-web/.next/`, `coverage/`, `tsconfig.tsbuildinfo` | `npm run build` / `npm test` |
| `backend/.venv/` | `python -m venv .venv` + `pip install -e ".[dev]"` |
| `android-app/` | Era una copia de `C:\Users\sebas\testApp` (plantilla Compose vacía). Se copia de nuevo si existe, o se rehace desde el scaffold. |
| Historial de Git (commits/ramas) | No recuperable. Se reinicia el repositorio con un commit base de recuperación. |

## Nota sobre los duplicados

Durante una sesión se leyeron tres archivos con nombres del tipo
`CONSTITUCION.md - GoFlex Platform.md`. Eran versiones antiguas/parciales de
`CONSTITUCION.md`, `PLAN.md` y `AGENTS_SQUAD.md`; se descartaron porque las
versiones canónicas son más nuevas y completas.

## Prevención

1. Crear un remoto (GitHub/GitLab) y hacer `git push` tras cada avance.
2. Mantener una copia de seguridad automática del código productivo.
3. `opencode.db` también puede respaldarse: contiene el historial de trabajo y
   sirvió como última red de seguridad en este caso.

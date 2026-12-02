# DESIGN_SYSTEM.md — Identidad de Marca, Paleta de Colores y Tokens UI

> GoFlex Platform · Documento normativo de diseño.
> Cumplimiento obligatorio para `@frontend-web-agent` (Next.js / Tailwind CSS) y
> `@mobile-dev-agent` (Kotlin / Jetpack Compose). Verificado por
> `@auditor-agent` antes de aprobar cualquier interfaz a producción.

## 1. Propósito y alcance (contrato SDD)

Este documento define los activos oficiales de marca, los tokens de color, las
reglas de contraste y la semántica visual de GoFlex Platform.

## 2. Activos de marca (`/Brand`)

- **Ubicación oficial:** `/Brand/`
- **Referencias:**
  - Web: `frontend-web/public/brand/`
  - Android: `android-app/app/src/main/res/drawable/`

### Isologotipo oficial (`goflex-logo.png`)

Cubo logístico isométrico con nodos de ruta en cian eléctrico (`#06B6D4`),
violeta eléctrico (`#7C3AED`) y relleno esmeralda (`#10B981`), acompañado de la
tipografía GoFlex (**Go** en cian, **Flex** en violeta) sobre fondo índigo
profundo (`#121836`).

**Regla de fondo del logo:** usar siempre sobre superficies oscuras (`#121836`
o `#0F172A`) para mantener el contraste óptimo del isotipo y el wordmark
bicolor.

## 3. Paleta de colores oficial (design tokens)

### 3.1 Colores core de marca

| Token | Nombre | HEX | RGB | Uso principal |
|---|---|---|---|---|
| `--color-brand-navy` | Deep Indigo Slate | `#121836` | 18, 24, 54 | Fondo de marca, sidebar B2B, splash screen, dark mode app |
| `--color-brand-cyan` | Electric Cyan | `#06B6D4` | 6, 182, 212 | Acción primaria, rutas activas, escaneo QR, navegación GPS |
| `--color-brand-violet` | Electric Violet | `#7C3AED` | 124, 58, 237 | Optimización VRP/IA, badges SaaS, acciones secundarias |
| `--color-brand-emerald` | Emerald Green | `#10B981` | 16, 185, 129 | Confirmaciones, entrega exitosa (`delivered`), PoD válido |

### 3.2 Superficies y neutros (modo claro y oscuro)

| Token | Modo claro (depósito / día) | Modo oscuro (torre de control / noche) | Uso |
|---|---|---|---|
| `--bg-canvas` | `#F8FAFC` | `#0B0F24` | Fondo general de pantalla |
| `--bg-surface` | `#FFFFFF` | `#121836` | Tarjetas, modales, hojas inferiores |
| `--bg-surface-elevated` | `#F1F5F9` | `#1C254B` | Filas seleccionadas, inputs, contenedores secundarios |
| `--border-subtle` | `#E2E8F0` | `#2A3566` | Divisores, bordes de tablas y tarjetas |
| `--text-primary` | `#0F172A` | `#F8FAFC` | Títulos, direcciones de entrega, números de tracking |
| `--text-secondary` | `#475569` | `#94A3B8` | Metadatos, etiquetas auxiliares, timestamps |

### 3.3 Semántica por estado de paquete (`packages.status`)

Todos los badges, pines de mapa y tarjetas de bultos deben respetar
estrictamente esta codificación cromática.

| Estado en BD | Etiqueta UI | Color base | Fondo badge (15%) | Uso en mapa / lista |
|---|---|---|---|---|
| `pending_inbound` | Pendiente ingreso | `#64748B` (Slate) | `rgba(100, 116, 139, 0.15)` | Bulto importado por CSV aún sin escanear en planta |
| `in_warehouse` | En depósito | `#7C3AED` (Violet) | `rgba(124, 58, 237, 0.15)` | Bulto escaneado y ubicado en rack |
| `assigned` | Asignado | `#06B6D4` (Cyan) | `rgba(6, 182, 212, 0.15)` | Bulto asignado a manifiesto de repartidor |
| `in_transit` | En ruta | `#F59E0B` (Amber) | `rgba(245, 158, 11, 0.15)` | Repartidor en recorrido activo hacia el domicilio |
| `delivered` | Entregado | `#10B981` (Emerald) | `rgba(16, 185, 129, 0.15)` | Entrega confirmada con PoD |
| `failed` | Fallido / Ausente | `#EF4444` (Red) | `rgba(239, 68, 68, 0.15)` | Intento fallido (requiere reprogramación) |
| `returned` | Devuelto | `#DC2626` (Dark Red) | `rgba(220, 38, 38, 0.15)` | Reingresado a depósito por devolución |

## 4. Implementación técnica por plataforma

### 4.1 Frontend web (`frontend-web` — Tailwind CSS)

Extender `tailwind.config.ts` con los tokens oficiales:

```ts
// tailwind.config.ts (fragmento de especificación)
export default {
  theme: {
    extend: {
      colors: {
        goflex: {
          navy: "#121836",
          "navy-dark": "#0B0F24",
          "navy-light": "#1C254B",
          cyan: "#06B6D4",
          violet: "#7C3AED",
          emerald: "#10B981",
          amber: "#F59E0B",
          danger: "#EF4444",
        },
      },
    },
  },
};
```

### 4.2 App móvil Android (`android-app` — Kotlin / Jetpack Compose Material 3)

Definir en `ui/theme/Color.kt` los esquemas `LightColorScheme` (uso diurno bajo
luz solar) y `DarkColorScheme` (uso nocturno):

```kotlin
// ui/theme/Color.kt (especificación oficial)
val GoFlexNavy = Color(0xFF121836)
val GoFlexNavyDark = Color(0xFF0B0F24)
val GoFlexNavyElevated = Color(0xFF1C254B)
val GoFlexCyan = Color(0xFF06B6D4)
val GoFlexViolet = Color(0xFF7C3AED)
val GoFlexEmerald = Color(0xFF10B981)
val GoFlexAmber = Color(0xFFF59E0B)
val GoFlexDanger = Color(0xFFEF4444)
```

## 5. Reglas de UX y ergonomía operativa

### 5.1 Contraste en calle (app móvil)

Los botones críticos en ruta ("Escanear QR", "Iniciar navegación", "Confirmar
entrega") deben tener una altura mínima de **52 dp** y usar contraste alto
(`#06B6D4` o `#10B981` con texto `#0B0F24` o `#FFFFFF` según ratio WCAG AA
≥ 4.5:1).

### 5.2 Alerta de reordenamiento manual

Cuando el repartidor altere manualmente el orden numerado de su lista de
entregas generando un desvío > 20 % respecto del ruteo óptimo, mostrar un
banner sutil en `--color-amber` (`#F59E0B`) sin bloquear su decisión operativa.

### 5.3 Densidad de datos en depósito (web)

En las tablas de 2.000 a 8.000 paquetes diarios, priorizar tipografía tabular
(`tabular-nums`) para códigos de tracking, horarios y conteos.

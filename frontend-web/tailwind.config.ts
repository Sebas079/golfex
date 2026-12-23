import type { Config } from "tailwindcss";

/**
 * Tokens oficiales de GoFlex (docs/design/DESIGN_SYSTEM.md).
 * Los colores de superficie y texto se resuelven por CSS variables para
 * soportar modo claro (deposito/dia) y oscuro (torre de control/noche).
 */
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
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
        surface: {
          canvas: "var(--bg-canvas)",
          DEFAULT: "var(--bg-surface)",
          elevated: "var(--bg-surface-elevated)",
        },
        "border-subtle": "var(--border-subtle)",
        content: {
          primary: "var(--text-primary)",
          secondary: "var(--text-secondary)",
        },
      },
      fontVariantNumeric: {
        tabular: "tabular-nums",
      },
    },
  },
  plugins: [],
};

export default config;

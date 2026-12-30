import type { UserRole } from "@/lib/api/schemas";

/**
 * Ruta inicial del portal segun el rol (SPEC-006, matriz de permisos, T-020).
 * El deposito (escaneo, carga manual y paquetes) es para operador/supervisor;
 * `admin` gestiona usuarios. `repartidor` opera la app movil y no tiene rutas
 * de deposito en el portal.
 */
export function homePathForRole(role: UserRole): string {
  switch (role) {
    case "admin":
      return "/users";
    case "operador":
    case "supervisor":
    case "repartidor":
      return "/scan";
  }
}

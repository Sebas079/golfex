import { describe, expect, it } from "vitest";

import { homePathForRole } from "@/lib/auth/home";

describe("homePathForRole", () => {
  it("lleva al admin a la gestion de usuarios", () => {
    expect(homePathForRole("admin")).toBe("/users");
  });

  it.each(["operador", "supervisor", "repartidor"] as const)(
    "lleva a %s a la pantalla de escaneo",
    (role) => {
      expect(homePathForRole(role)).toBe("/scan");
    },
  );
});

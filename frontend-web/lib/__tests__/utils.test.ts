import { describe, expect, it } from "vitest";

import { cn } from "@/lib/utils";

describe("cn", () => {
  it("une clases", () => {
    expect(cn("a", "b")).toBe("a b");
  });

  it("descarta valores falsy", () => {
    expect(cn("a", false, undefined, null, "b")).toBe("a b");
  });

  it("resuelve conflictos de Tailwind quedandose con la ultima clase", () => {
    expect(cn("px-2", "px-4")).toBe("px-4");
  });
});

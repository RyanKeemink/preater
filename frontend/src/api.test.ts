import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";

describe("API errors", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("surfaces FastAPI detail messages", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          detail: "PVGIS has no usable data for this location; check the coordinates.",
        }),
      }),
    );

    await expect(api.production(7)).rejects.toThrow(
      "PVGIS has no usable data for this location; check the coordinates.",
    );
  });
});

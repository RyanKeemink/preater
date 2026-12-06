import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Site } from "../../api";
import { SiteForm } from "./SiteForm";

afterEach(cleanup);

describe("SiteForm numeric fields", () => {
  it("keeps new numeric fields blank while preserving numeric input types", () => {
    render(<SiteForm submitLabel="Save site" onSubmit={vi.fn()} />);

    for (const label of ["Latitude", "Longitude", "Roof area (m²) Optional", "Panel capacity (kWp)"]) {
      expect(screen.getByLabelText(label)).toHaveAttribute("type", "number");
    }
    expect(screen.getByLabelText("Latitude")).toHaveValue(null);
    expect(screen.getByLabelText("Longitude")).toHaveValue(null);
    expect(screen.getByLabelText("Panel capacity (kWp)")).toHaveValue(null);
  });

  it("converts entered numeric drafts when submitting and keeps a blank roof area null", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<SiteForm submitLabel="Save site" onSubmit={onSubmit} />);

    fireEvent.change(screen.getByLabelText("Client name"), { target: { value: "Demo" } });
    fireEvent.change(screen.getByLabelText("Address"), { target: { value: "Example Street" } });
    fireEvent.change(screen.getByLabelText("Latitude"), { target: { value: "52.0907" } });
    fireEvent.change(screen.getByLabelText("Longitude"), { target: { value: "-5.1214" } });
    fireEvent.change(screen.getByLabelText("Panel capacity (kWp)"), { target: { value: "5.5" } });

    fireEvent.click(screen.getByRole("button", { name: "Save site" }));

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith({
        clientName: "Demo",
        address: "Example Street",
        latitude: 52.0907,
        longitude: -5.1214,
        roofAreaM2: null,
        peakKwp: 5.5,
      }),
    );
  });

  it("prepopulates existing numeric values when editing a site", () => {
    const site: Site = {
      id: 1,
      clientName: "Demo",
      address: "Example Street",
      latitude: 52.0907,
      longitude: 5.1214,
      roofAreaM2: 80,
      peakKwp: 5.5,
    };

    render(<SiteForm initial={site} submitLabel="Save changes" onSubmit={vi.fn()} />);

    expect(screen.getByLabelText("Latitude")).toHaveValue(52.0907);
    expect(screen.getByLabelText("Longitude")).toHaveValue(5.1214);
    expect(screen.getByLabelText("Roof area (m²) Optional")).toHaveValue(80);
    expect(screen.getByLabelText("Panel capacity (kWp)")).toHaveValue(5.5);
  });
});

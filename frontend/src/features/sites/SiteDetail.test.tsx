import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { api } from "../../api";
import { SiteDetail } from "./SiteDetail";

vi.mock("../../api", () => ({
  api: {
    getSite: vi.fn(),
    production: vi.fn(),
    battery: vi.fn(),
  },
}));

describe("SiteDetail battery estimate", () => {
  it("shows use, grid exports, and imports for both scenarios", async () => {
    vi.mocked(api.getSite).mockResolvedValue({
      id: 1,
      clientName: "Client",
      address: "Example Street",
      latitude: 52,
      longitude: 5,
      roofAreaM2: null,
      peakKwp: 4,
    });
    vi.mocked(api.production).mockResolvedValue({ yearlyKwh: 500, monthlyKwh: [] });
    vi.mocked(api.battery).mockResolvedValue({
      productionKwh: 500,
      consumptionKwh: 1_000,
      batteryAddsKwh: 80,
      withoutBattery: {
        selfUsedKwh: 120,
        directSolarUsedKwh: 120,
        batteryChargedKwh: 0,
        batteryDischargedKwh: 0,
        selfConsumptionPercent: 24,
        selfSufficiencyPercent: 12,
        gridImportKwh: 880,
        gridExportKwh: 380,
      },
      withBattery: {
        selfUsedKwh: 200,
        directSolarUsedKwh: 120,
        batteryChargedKwh: 100,
        batteryDischargedKwh: 80,
        selfConsumptionPercent: 40,
        selfSufficiencyPercent: 20,
        gridImportKwh: 800,
        gridExportKwh: 280,
      },
    });

    render(
      <MemoryRouter initialEntries={["/sites/1"]}>
        <Routes>
          <Route path="/sites/:id" element={<SiteDetail />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByRole("heading", { name: "Client" });
    fireEvent.change(screen.getByLabelText("Battery capacity (kWh)"), {
      target: { value: "0" },
    });
    fireEvent.change(screen.getByLabelText("Household use per year (kWh)"), {
      target: { value: "1000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Calculate" }));

    const withoutBattery = await screen.findByRole("region", { name: "Without battery" });
    expect(api.battery).toHaveBeenCalledWith(1, 0, 1000);
    const withBattery = screen.getByRole("region", { name: "With battery" });
    expect(within(withoutBattery).getAllByText("120 kWh")).toHaveLength(2);
    expect(within(withoutBattery).getByText("380 kWh")).toBeInTheDocument();
    expect(within(withoutBattery).getByText("880 kWh")).toBeInTheDocument();
    expect(within(withoutBattery).getByText("24.0%")).toBeInTheDocument();
    expect(within(withoutBattery).getByText("12.0%")).toBeInTheDocument();
    expect(within(withBattery).getByText("200 kWh")).toBeInTheDocument();
    expect(within(withBattery).getByText("120 kWh")).toBeInTheDocument();
    expect(within(withBattery).getByText("100 kWh")).toBeInTheDocument();
    expect(within(withBattery).getByText("80 kWh")).toBeInTheDocument();
    expect(within(withBattery).getByText("280 kWh")).toBeInTheDocument();
    expect(within(withBattery).getByText("800 kWh")).toBeInTheDocument();
    expect(within(withBattery).getByText("40.0%")).toBeInTheDocument();
    expect(within(withBattery).getByText("20.0%")).toBeInTheDocument();
  });
});

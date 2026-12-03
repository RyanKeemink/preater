import pytest

from app.battery import simulate_battery
from tests.test_auth import register
from tests.test_sites import SITE


def test_no_generation_means_no_self_use():
    result = simulate_battery(
        hourly_watts=[0.0] * 8760,
        normalized_use_factors=[1 / 35040] * 35040,
        annual_use_kwh=4200,
        capacity_kwh=8,
    )
    assert result["productionKwh"] == 0
    assert result["withoutBattery"]["selfUsedKwh"] == 0
    assert result["withoutBattery"]["directSolarUsedKwh"] == 0
    assert result["withoutBattery"]["batteryChargedKwh"] == 0
    assert result["withoutBattery"]["batteryDischargedKwh"] == 0
    assert result["withoutBattery"]["gridExportKwh"] == 0
    assert result["withBattery"]["selfUsedKwh"] == 0
    assert result["withBattery"]["directSolarUsedKwh"] == 0
    assert result["withBattery"]["batteryChargedKwh"] == 0
    assert result["withBattery"]["batteryDischargedKwh"] == 0
    assert result["withBattery"]["gridExportKwh"] == 0


def test_battery_increases_self_use_with_capacity_and_efficiency_loss():
    generation = [4000.0] + [0.0] * 8759
    load_factors = [0.0] * 35040
    load_factors[8] = 0.25
    load_factors[100] = 0.75
    result = simulate_battery(
        hourly_watts=generation,
        normalized_use_factors=load_factors,
        annual_use_kwh=4,
        capacity_kwh=2,
    )
    assert result["batteryAddsKwh"] > 0
    assert result["withBattery"]["selfUsedKwh"] < 4
    assert result["withBattery"]["selfUsedKwh"] <= result["consumptionKwh"]
    assert result["withBattery"]["selfUsedKwh"] <= result["productionKwh"]
    assert result["withoutBattery"]["gridExportKwh"] == pytest.approx(4)
    assert result["withBattery"]["gridExportKwh"] < result["withoutBattery"]["gridExportKwh"]
    assert result["withoutBattery"]["selfUsedKwh"] == pytest.approx(
        result["withoutBattery"]["directSolarUsedKwh"]
    )
    assert result["withBattery"]["selfUsedKwh"] == pytest.approx(
        result["withBattery"]["directSolarUsedKwh"]
        + result["withBattery"]["batteryDischargedKwh"]
    )
    assert result["withBattery"]["batteryChargedKwh"] > 0
    assert result["withBattery"]["batteryDischargedKwh"] > 0
    assert result["productionKwh"] == pytest.approx(
        result["withBattery"]["directSolarUsedKwh"]
        + result["withBattery"]["batteryChargedKwh"]
        + result["withBattery"]["gridExportKwh"]
    )
    assert result["consumptionKwh"] == pytest.approx(
        result["withBattery"]["directSolarUsedKwh"]
        + result["withBattery"]["batteryDischargedKwh"]
        + result["withBattery"]["gridImportKwh"]
    )


def test_zero_capacity_matches_without_battery():
    generation = [1000.0] * 8760
    result = simulate_battery(
        hourly_watts=generation,
        normalized_use_factors=[1 / 35040] * 35040,
        annual_use_kwh=8760,
        capacity_kwh=0,
    )
    assert result["batteryAddsKwh"] == pytest.approx(0)
    assert result["withBattery"]["selfUsedKwh"] == pytest.approx(
        result["withoutBattery"]["selfUsedKwh"]
    )
    assert result["withBattery"]["gridExportKwh"] == pytest.approx(
        result["withoutBattery"]["gridExportKwh"]
    )
    assert result["withBattery"]["batteryChargedKwh"] == pytest.approx(0)
    assert result["withBattery"]["batteryDischargedKwh"] == pytest.approx(0)


def test_battery_endpoint_returns_estimate_for_owned_site(client, monkeypatch):
    csrf = register(client).json()["csrfToken"]
    created = client.post(
        "/api/sites",
        json=SITE,
        headers={"X-CSRF-Token": csrf},
    )
    site_id = created.json()["id"]

    async def hourly(site, year=2023):
        assert site.id == site_id
        assert year == 2023
        return [1_000.0] * 8_760

    monkeypatch.setattr("app.routes.battery.get_hourly_production", hourly)
    response = client.get(
        f"/api/sites/{site_id}/battery?capacityKwh=8&annualUseKwh=4200"
    )
    assert response.status_code == 200
    result = response.json()
    assert result["productionKwh"] == pytest.approx(8_760)
    assert result["consumptionKwh"] == pytest.approx(4_200)
    assert set(result["withoutBattery"]) == {
        "selfUsedKwh",
        "directSolarUsedKwh",
        "batteryChargedKwh",
        "batteryDischargedKwh",
        "selfConsumptionPercent",
        "selfSufficiencyPercent",
        "gridImportKwh",
        "gridExportKwh",
    }
    assert result["withBattery"]["selfUsedKwh"] >= result["withoutBattery"]["selfUsedKwh"]

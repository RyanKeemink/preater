
import asyncio
from types import SimpleNamespace

import httpx
import pytest

from app.pvgis import PVGISNoData, PVGISUnavailable, get_production_estimate
from tests.test_auth import register
from tests.test_sites import SITE


def create_site(client):
    csrf = register(client).json()["csrfToken"]
    response = client.post(
        "/api/sites",
        json=SITE,
        headers={"X-CSRF-Token": csrf},
    )
    return response.json()["id"]


def test_production_shape_and_pvgis_error(client, monkeypatch):
    site_id = create_site(client)

    async def production(site):
        return {
            "yearlyKwh": 9200.0,
            "monthlyKwh": [
                {"month": month, "kwh": float(month * 10)}
                for month in range(1, 13)
            ],
        }

    monkeypatch.setattr(
        "app.routes.production.get_production_estimate",
        production,
    )
    response = client.get(f"/api/sites/{site_id}/production")
    assert response.status_code == 200
    assert response.json()["yearlyKwh"] == 9200.0
    assert len(response.json()["monthlyKwh"]) == 12

    async def no_data(site):
        raise PVGISNoData("PVGIS has no data for this location")

    monkeypatch.setattr(
        "app.routes.production.get_production_estimate",
        no_data,
    )
    no_data_response = client.get(f"/api/sites/{site_id}/production")
    assert no_data_response.status_code == 422
    assert "no data" in no_data_response.json()["message"].lower()


def test_pvgis_client_parses_yearly_and_monthly_results(monkeypatch):
    class FakeResponse:
        status_code = 200
        text = ""
        is_error = False

        def json(self):
            return {
                "outputs": {
                    "totals": {"fixed": {"E_y": 9200}},
                    "monthly": {
                        "fixed": [{"month": month, "E_m": month * 100} for month in range(1, 13)]
                    },
                }
            }

    class FakeClient:
        def __init__(self, timeout):
            assert timeout == 20

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, url, params):
            assert url == "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc"
            assert params["peakpower"] == 8.5
            return FakeResponse()

    monkeypatch.setattr("app.pvgis.httpx.AsyncClient", FakeClient)
    site = SimpleNamespace(latitude=52.08, longitude=4.31, peak_kwp=8.5)

    result = asyncio.run(get_production_estimate(site))
    assert result["yearlyKwh"] == 9200
    assert result["monthlyKwh"] == [
        {"month": month, "kwh": float(month * 100)} for month in range(1, 13)
    ]


def test_pvgis_malformed_response_is_reported(monkeypatch):
    class FakeResponse:
        status_code = 200
        text = ""
        is_error = False

        def json(self):
            return {"outputs": {"totals": {}, "monthly": {"fixed": []}}}

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, *_args, **_kwargs):
            return FakeResponse()

    monkeypatch.setattr("app.pvgis.httpx.AsyncClient", FakeClient)
    site = SimpleNamespace(latitude=52.08, longitude=4.31, peak_kwp=8.5)
    with pytest.raises(PVGISUnavailable, match="incomplete production response"):
        asyncio.run(get_production_estimate(site))


def test_pvgis_location_over_sea_is_reported_as_no_data(monkeypatch):
    class FakeResponse:
        status_code = 400
        text = '{"message":"Location over the sea. Please, select another location","status":400}'
        is_error = True

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, *_args, **_kwargs):
            return FakeResponse()

    monkeypatch.setattr("app.pvgis.httpx.AsyncClient", FakeClient)
    site = SimpleNamespace(latitude=0, longitude=0, peak_kwp=8.5)

    with pytest.raises(PVGISNoData, match="check the coordinates"):
        asyncio.run(get_production_estimate(site))


def test_pvgis_timeout_is_reported(monkeypatch):
    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, *_args, **_kwargs):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr("app.pvgis.httpx.AsyncClient", FakeClient)
    site = SimpleNamespace(latitude=52.08, longitude=4.31, peak_kwp=8.5)
    with pytest.raises(PVGISUnavailable, match="timed out"):
        asyncio.run(get_production_estimate(site))

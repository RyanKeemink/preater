import math
from typing import Any

import httpx

from app.constants import (
    FIRST_MONTH_NUMBER,
    HOURS_PER_NON_LEAP_YEAR,
    MONTHS_PER_YEAR,
    PVGIS_BATTERY_PRODUCTION_YEAR,
    PVGIS_ENABLED_OPTION,
    PVGIS_NO_DATA_HTTP_STATUS_CODES,
    PVGIS_REQUEST_TIMEOUT_SECONDS,
    PVGIS_SYSTEM_LOSS_PERCENT,
)
from app.models import Site

BASE_URL = "https://re.jrc.ec.europa.eu/api/v5_3"


class PVGISNoData(Exception):
    """PVGIS has no usable data for the requested location."""


class PVGISUnavailable(Exception):
    """PVGIS could not be reached or returned an unusable response."""


async def _request(endpoint: str, params: dict[str, object]) -> dict[str, Any]:
    """Request and decode one response from the fixed PVGIS API host.

    Args:
        endpoint: PVGIS endpoint name, such as ``PVcalc``.
        params: Validated query values for the endpoint.

    Returns:
        Decoded JSON object returned by PVGIS.

    Raises:
        PVGISNoData: If the location has no usable PVGIS data.
        PVGISUnavailable: If the service fails or returns invalid data.
    """
    try:
        async with httpx.AsyncClient(timeout=PVGIS_REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(f"{BASE_URL}/{endpoint}", params=params)
    except httpx.TimeoutException as exc:
        raise PVGISUnavailable("PVGIS request timed out") from exc
    except httpx.RequestError as exc:
        raise PVGISUnavailable("PVGIS could not be reached") from exc

    if response.status_code in PVGIS_NO_DATA_HTTP_STATUS_CODES:
        error_text = response.text.lower()
        if "no data" in error_text or "location over the sea" in error_text:
            raise PVGISNoData(
                "PVGIS has no usable data for this location; check the coordinates."
            )
    if response.is_error:
        raise PVGISUnavailable("PVGIS returned an upstream error")
    try:
        data = response.json()
    except ValueError as exc:
        raise PVGISUnavailable("PVGIS returned invalid JSON") from exc
    if not isinstance(data, dict):
        raise PVGISUnavailable("PVGIS returned an unexpected response")
    return data


def _finite_number(value: object, description: str) -> float:
    """Convert a PVGIS value to a finite, non-negative float.

    Args:
        value: Raw response value to validate.
        description: Human-readable label used in validation errors.

    Returns:
        Validated floating-point value.
    """
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise PVGISUnavailable(f"PVGIS response is missing {description}") from exc
    if not math.isfinite(number) or number < 0:
        raise PVGISUnavailable(f"PVGIS returned an invalid {description}")
    return number


async def get_production_estimate(site: Site) -> dict[str, object]:
    """Fetch and normalize PVGIS annual and monthly production estimates.

    Args:
        site: Solar site whose coordinates and capacity define the PVGIS request.

    Returns:
        Yearly kWh and exactly twelve ordered monthly kWh values.
    """
    data = await _request(
        "PVcalc",
        {
            "lat": site.latitude,
            "lon": site.longitude,
            "peakpower": site.peak_kwp,
            "loss": PVGIS_SYSTEM_LOSS_PERCENT,
            "optimalangles": PVGIS_ENABLED_OPTION,
            "outputformat": "json",
        },
    )
    try:
        outputs = data["outputs"]
        yearly = _finite_number(outputs["totals"]["fixed"]["E_y"], "yearly production")
        raw_months = outputs["monthly"]["fixed"]
    except (KeyError, TypeError) as exc:
        if "no data" in str(data).lower():
            raise PVGISNoData("PVGIS has no data for this location") from exc
        raise PVGISUnavailable("PVGIS returned an incomplete production response") from exc

    if not isinstance(raw_months, list) or len(raw_months) != MONTHS_PER_YEAR:
        raise PVGISUnavailable(
            f"PVGIS did not return {MONTHS_PER_YEAR} monthly production values"
        )
    monthly = []
    for expected_month, item in enumerate(raw_months, start=FIRST_MONTH_NUMBER):
        if not isinstance(item, dict):
            raise PVGISUnavailable("PVGIS returned an invalid monthly production entry")
        try:
            month = int(item["month"])
            kwh = _finite_number(item["E_m"], f"month {expected_month} production")
        except (KeyError, TypeError, ValueError) as exc:
            raise PVGISUnavailable("PVGIS returned an invalid monthly production entry") from exc
        if month != expected_month:
            raise PVGISUnavailable("PVGIS returned monthly values in an unexpected order")
        monthly.append({"month": month, "kwh": kwh})
    return {"yearlyKwh": yearly, "monthlyKwh": monthly}


async def get_hourly_production(
    site: Site,
    year: int = PVGIS_BATTERY_PRODUCTION_YEAR,
) -> list[float]:
    """Fetch one non-leap year's hourly PV power series from PVGIS.

    Args:
        site: Solar site whose location and capacity define the request.
        year: Calendar year requested from PVGIS.

    Returns:
        Hourly average PV power values in watts, in chronological order.
    """
    data = await _request(
        "seriescalc",
        {
            "lat": site.latitude,
            "lon": site.longitude,
            "peakpower": site.peak_kwp,
            "loss": PVGIS_SYSTEM_LOSS_PERCENT,
            "pvcalculation": PVGIS_ENABLED_OPTION,
            "startyear": year,
            "endyear": year,
            "outputformat": "json",
        },
    )
    try:
        hourly = data["outputs"]["hourly"]
    except (KeyError, TypeError) as exc:
        if "no data" in str(data).lower():
            raise PVGISNoData("PVGIS has no hourly data for this location") from exc
        raise PVGISUnavailable("PVGIS returned an incomplete hourly response") from exc
    if not isinstance(hourly, list) or len(hourly) != HOURS_PER_NON_LEAP_YEAR:
        if not hourly:
            raise PVGISNoData("PVGIS has no hourly data for this location")
        raise PVGISUnavailable(
            f"PVGIS did not return {HOURS_PER_NON_LEAP_YEAR:,} hourly production values"
        )
    if any(not isinstance(row, dict) for row in hourly):
        raise PVGISUnavailable("PVGIS returned an invalid hourly production entry")
    return [_finite_number(row.get("P"), "hourly production") for row in hourly]

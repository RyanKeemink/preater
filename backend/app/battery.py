from collections.abc import Sequence

from app.constants import (
    BATTERY_CHARGE_EFFICIENCY,
    BATTERY_DISCHARGE_EFFICIENCY,
    HOURS_PER_NON_LEAP_YEAR,
    INITIAL_BATTERY_CHARGE_KWH,
    MIN_ENERGY_KWH,
    MIN_PV_POWER_WATTS,
    PERCENT_MULTIPLIER,
    QUARTER_HOUR_INTERVALS_PER_YEAR,
    QUARTER_HOURS_PER_HOUR,
    WATTS_PER_KILOWATT,
)


def simulate_battery(
    hourly_watts: Sequence[float],
    normalized_use_factors: Sequence[float],
    annual_use_kwh: float,
    capacity_kwh: float,
) -> dict[str, object]:
    """Estimate solar self-use over a year with and without a home battery.

    Args:
        hourly_watts: PVGIS hourly average power values in watts.
        normalized_use_factors: Ordered quarter-hour household-use weights summing to one.
        annual_use_kwh: Household electricity use over the modeled year.
        capacity_kwh: Usable battery energy capacity.

    Returns:
        Annual production, consumption, grid imports, and self-use metrics.

    Raises:
        ValueError: If input series have the wrong lengths or invalid energy limits.
    """
    if (
        len(hourly_watts) != HOURS_PER_NON_LEAP_YEAR
        or len(normalized_use_factors) != QUARTER_HOUR_INTERVALS_PER_YEAR
    ):
        raise ValueError(
            "Battery simulation requires a non-leap year of hourly and quarter-hour data"
        )
    if annual_use_kwh <= 0 or capacity_kwh < 0:
        raise ValueError("Annual use must be positive and battery capacity cannot be negative")

    load = [annual_use_kwh * factor for factor in normalized_use_factors]
    solar = [
        max(MIN_PV_POWER_WATTS, watts) / WATTS_PER_KILOWATT / QUARTER_HOURS_PER_HOUR
        for watts in hourly_watts
        for _ in range(QUARTER_HOURS_PER_HOUR)
    ]
    consumption_kwh = sum(load)
    production_kwh = sum(solar)

    direct_self_use = [min(pv, demand) for pv, demand in zip(solar, load, strict=True)]
    without_self_used = sum(direct_self_use)
    without_grid_import = max(0.0, consumption_kwh - without_self_used)

    state_of_charge = INITIAL_BATTERY_CHARGE_KWH
    with_self_used = 0.0
    for pv, demand in zip(solar, load, strict=True):
        direct_use = min(pv, demand)
        surplus = pv - direct_use
        deficit = demand - direct_use
        with_self_used += direct_use

        charge_input = min(
            surplus,
            max(MIN_ENERGY_KWH, capacity_kwh - state_of_charge)
            / BATTERY_CHARGE_EFFICIENCY,
        )
        state_of_charge += charge_input * BATTERY_CHARGE_EFFICIENCY
        delivered = min(deficit, state_of_charge * BATTERY_DISCHARGE_EFFICIENCY)
        state_of_charge -= delivered / BATTERY_DISCHARGE_EFFICIENCY
        with_self_used += delivered

    with_self_used = min(with_self_used, consumption_kwh, production_kwh)
    with_grid_import = max(0.0, consumption_kwh - with_self_used)

    def summary(self_used: float, grid_import: float) -> dict[str, float]:
        """Build percentage and grid-import metrics for one battery scenario."""
        return {
            "selfUsedKwh": self_used,
            "selfConsumptionPercent": (
                PERCENT_MULTIPLIER * self_used / production_kwh if production_kwh else 0.0
            ),
            "selfSufficiencyPercent": (
                PERCENT_MULTIPLIER * self_used / consumption_kwh if consumption_kwh else 0.0
            ),
            "gridImportKwh": grid_import,
        }

    return {
        "productionKwh": production_kwh,
        "consumptionKwh": consumption_kwh,
        "withoutBattery": summary(without_self_used, without_grid_import),
        "withBattery": summary(with_self_used, with_grid_import),
        "batteryAddsKwh": max(MIN_ENERGY_KWH, with_self_used - without_self_used),
    }

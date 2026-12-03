from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.auth import AuthContext, get_auth_context
from app.battery import simulate_battery
from app.constants import (
    ANNUAL_USE_MAX_KWH,
    ANNUAL_USE_MIN_KWH,
    BATTERY_CAPACITY_MAX_KWH,
    BATTERY_CAPACITY_MIN_KWH,
    PVGIS_BATTERY_PRODUCTION_YEAR,
)
from app.database import get_db
from app.models import StandardProfile, StandardProfileInterval
from app.pvgis import PVGISNoData, PVGISUnavailable, get_hourly_production
from app.routes.sites import _owned_site

router = APIRouter(prefix="/api/sites")


@router.get("/{site_id}/battery")
async def battery_estimate(
    site_id: int,
    capacityKwh: float = Query(
        ge=BATTERY_CAPACITY_MIN_KWH,
        le=BATTERY_CAPACITY_MAX_KWH,
        allow_inf_nan=False,
    ),
    annualUseKwh: float = Query(
        gt=ANNUAL_USE_MIN_KWH,
        le=ANNUAL_USE_MAX_KWH,
        allow_inf_nan=False,
    ),
    context: AuthContext = Depends(get_auth_context),
    db: OrmSession = Depends(get_db),
):
    """Estimate owner-specific solar self-consumption with and without storage.

    Args:
        site_id: Site identifier from the route.
        capacityKwh: Battery capacity requested by the advisor.
        annualUseKwh: Estimated household electricity use per year.
        context: Authenticated advisor session.
        db: Database session containing site and profile data.

    Returns:
        Battery simulation metrics based on the stored standard load profile.
    """
    site = _owned_site(db, site_id, context.user.id)
    profile = db.scalar(
        select(StandardProfile).where(StandardProfile.profile_code == "E1A_AZI")
    )
    if profile is None:
        raise HTTPException(status_code=503, detail="Household standard profile is unavailable")
    factors = db.scalars(
        select(StandardProfileInterval.afname_factor)
        .where(StandardProfileInterval.profile_id == profile.id)
        .order_by(StandardProfileInterval.interval_index)
    ).all()
    try:
        hourly = await get_hourly_production(site, year=PVGIS_BATTERY_PRODUCTION_YEAR)
        return simulate_battery(hourly, factors, annualUseKwh, capacityKwh)
    except PVGISNoData as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PVGISUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

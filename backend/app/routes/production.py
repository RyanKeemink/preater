from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as OrmSession

from app.auth import AuthContext, get_auth_context
from app.database import get_db
from app.pvgis import PVGISNoData, PVGISUnavailable, get_production_estimate
from app.routes.sites import _owned_site

router = APIRouter(prefix="/api/sites")


@router.get("/{site_id}/production")
async def production(
    site_id: int,
    context: AuthContext = Depends(get_auth_context),
    db: OrmSession = Depends(get_db),
):
    """Return PVGIS yearly and monthly production for an owned site.

    Args:
        site_id: Site identifier from the route.
        context: Authenticated advisor session.
        db: Database session used to load the caller-owned site.

    Returns:
        PVGIS yearly production and twelve monthly totals.
    """
    site = _owned_site(db, site_id, context.user.id)
    try:
        return await get_production_estimate(site)
    except PVGISNoData as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PVGISUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

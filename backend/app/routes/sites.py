from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.auth import AuthContext, get_auth_context, require_csrf
from app.database import get_db
from app.models import Site
from app.schemas import SiteInput, SiteResponse

router = APIRouter(prefix="/api/sites")


def _owned_site(db: OrmSession, site_id: int, owner_id: int) -> Site:
    """Load a site only when it belongs to the authenticated advisor.

    Args:
        db: Active database session.
        site_id: Requested site identifier.
        owner_id: Authenticated advisor identifier.

    Returns:
        The matching owned site.

    Raises:
        HTTPException: If the site is missing or belongs to another advisor.
    """
    site = db.scalar(select(Site).where(Site.id == site_id, Site.owner_id == owner_id))
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    return site


@router.get("")
def list_sites(
    context: AuthContext = Depends(get_auth_context),
    db: OrmSession = Depends(get_db),
):
    """List the caller's sites in stable identifier order.

    Args:
        context: Authenticated advisor session.
        db: Database session used to query owned sites.

    Returns:
        A list of sites serialized with the API's camelCase fields.
    """
    sites = db.scalars(
        select(Site).where(Site.owner_id == context.user.id).order_by(Site.id)
    ).all()
    return [SiteResponse.model_validate(site).model_dump(by_alias=True) for site in sites]


@router.post("", status_code=201)
def create_site(
    payload: SiteInput,
    context: AuthContext = Depends(require_csrf),
    db: OrmSession = Depends(get_db),
):
    """Create a site owned by the authenticated advisor.

    Args:
        payload: Validated site fields from the request body.
        context: Authenticated advisor session with a valid CSRF token.
        db: Database session used to persist the new site.

    Returns:
        The created site in the API response shape.
    """
    site = Site(owner_id=context.user.id, **payload.model_dump())
    db.add(site)
    db.commit()
    db.refresh(site)
    return SiteResponse.model_validate(site).model_dump(by_alias=True)


@router.get("/{site_id}")
def get_site(
    site_id: int,
    context: AuthContext = Depends(get_auth_context),
    db: OrmSession = Depends(get_db),
):
    """Return one site after checking its owner.

    Args:
        site_id: Requested site identifier.
        context: Authenticated advisor session.
        db: Database session used to query the site.

    Returns:
        The owned site in the API response shape.
    """
    site = _owned_site(db, site_id, context.user.id)
    return SiteResponse.model_validate(site).model_dump(by_alias=True)


@router.put("/{site_id}")
def update_site(
    site_id: int,
    payload: SiteInput,
    context: AuthContext = Depends(require_csrf),
    db: OrmSession = Depends(get_db),
):
    """Replace an owned site's editable fields.

    Args:
        site_id: Requested site identifier.
        payload: Complete validated set of replacement site fields.
        context: Authenticated advisor session with a valid CSRF token.
        db: Database session used to update the site.

    Returns:
        The updated site in the API response shape.
    """
    site = _owned_site(db, site_id, context.user.id)
    for key, value in payload.model_dump().items():
        setattr(site, key, value)
    db.commit()
    db.refresh(site)
    return SiteResponse.model_validate(site).model_dump(by_alias=True)


@router.delete("/{site_id}", status_code=204)
def delete_site(
    site_id: int,
    context: AuthContext = Depends(require_csrf),
    db: OrmSession = Depends(get_db),
):
    """Delete an owned site.

    Args:
        site_id: Requested site identifier.
        context: Authenticated advisor session with a valid CSRF token.
        db: Database session used to delete the site.

    Returns:
        Empty HTTP 204 response.
    """
    site = _owned_site(db, site_id, context.user.id)
    db.delete(site)
    db.commit()
    return Response(status_code=204)

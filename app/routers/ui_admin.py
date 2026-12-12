from fastapi import Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlmodel import Session, select

from app.database import engine
from app.dependencies.auth import AdminDep
from app.models.listing import Listing
from app.services import applications, listings
from app.utilities.flash import flash

from . import router, templates


def _list_published_for_admin() -> list[Listing]:
    with Session(engine) as session:
        return session.exec(
            select(Listing)
            .where(Listing.status == "published")
            .order_by(Listing.deadline)
        ).all()


@router.get("/admin/listings", name="admin_listings_view")
async def admin_listings_view(request: Request, user: AdminDep):
    requested_view = request.query_params.get("view", "")
    view = requested_view if requested_view in {"pending", "published"} else ""
    published_listings = _list_published_for_admin()
    return templates.TemplateResponse(
        request=request,
        name="admin_pages/listings.html",
        context={
            "user": user,
            "view": view,
            "pending_listings": listings.list_pending_for_admin(),
            "published_listings": [
                {**listing.model_dump(), "is_open": listings.is_open(listing)}
                for listing in published_listings
            ],
        },
    )


@router.post("/admin/listings/{listing_id}/publish", name="admin_publish_listing")
async def admin_publish_listing(
    request: Request,
    listing_id: int,
    user: AdminDep,
):
    result = listings.publish_listing(user.id, listing_id)
    if not result["ok"]:
        flash(request, result["error"], "danger")
    else:
        flash(
            request,
            f"Listing published; {result['notification_count']} subscribers notified.",
        )
    return RedirectResponse(
        url="/admin/listings",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/admin/listings/{listing_id}/reject", name="admin_reject_listing")
async def admin_reject_listing(
    request: Request,
    listing_id: int,
    user: AdminDep,
):
    result = listings.reject_listing(user.id, listing_id)
    if not result["ok"]:
        flash(request, result["error"], "danger")
    else:
        flash(request, "Listing rejected.")
    return RedirectResponse(
        url="/admin/listings",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post(
    "/admin/listings/{listing_id}/unpublish",
    name="admin_unpublish_listing",
)
async def admin_unpublish_listing(
    request: Request,
    listing_id: int,
    user: AdminDep,
):
    result = listings.unpublish_listing(user.id, listing_id)
    if not result["ok"]:
        flash(request, result["error"], "danger")
    else:
        flash(request, "Listing unpublished.")
    return RedirectResponse(
        url="/admin/listings",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get(
    "/admin/listings/{listing_id}/export",
    name="admin_export_applicants",
)
async def admin_export_applicants(listing_id: int, user: AdminDep):
    result = applications.export_applicants(user.id, listing_id)
    if not result["ok"]:
        return JSONResponse(
            status_code=result["status_code"],
            content={"error": result["error"]},
        )

    return JSONResponse(
        content=result["package"],
        headers={
            "Content-Disposition": (
                f'attachment; filename="applicants-{listing_id}.json"'
            )
        },
    )

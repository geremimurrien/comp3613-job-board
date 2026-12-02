from . import router, templates  # noqa: F401
from fastapi import Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.dependencies.roles import GraduateDep
from app.services import applications
from app.services import listings
from app.services.graduate_views import (
    active_application,
    get_listing,
    is_subscribed,
    my_applications_view,
    notifications_for,
)
from app.utilities.flash import flash
from starlette import status


@router.get("/app/notifications", response_class=HTMLResponse)
async def graduate_notifications_view(
    request: Request,
    user: GraduateDep,
):
    return templates.TemplateResponse(
        request=request,
        name="graduate/notifications.html",
        context={
            "user": user,
            "notifications": notifications_for(user.id),
        },
    )


@router.get("/app/applications", response_class=HTMLResponse)
async def graduate_applications_view(
    request: Request,
    user: GraduateDep,
):
    return templates.TemplateResponse(
        request=request,
        name="graduate/applications.html",
        context={
            "user": user,
            "applications": my_applications_view(user.id),
        },
    )


@router.get("/app/jobs", response_class=HTMLResponse)
async def graduate_jobs_view(
    request: Request,
    user: GraduateDep,
):
    jobs = listings.list_jobs_for_graduates()
    return templates.TemplateResponse(
        request=request,
        name="graduate/jobs.html",
        context={
            "user": user,
            "jobs": jobs,
            "subscribed": is_subscribed(user.id),
        },
    )


@router.post("/app/jobs/subscribe")
async def graduate_jobs_subscribe(
    request: Request,
    user: GraduateDep,
):
    result = listings.subscribe(user.id)
    if result["ok"]:
        flash(request, "Subscribed to job alerts.")
    else:
        flash(request, result["error"], "danger")
    return RedirectResponse(
        url=request.url_for("graduate_jobs_view"),
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/app/jobs/{listing_id}", response_class=HTMLResponse)
async def graduate_job_detail_view(
    request: Request,
    listing_id: int,
    user: GraduateDep,
):
    listing = get_listing(listing_id)
    if listing is None or not listings.is_open(listing):
        flash(request, "This job is no longer open", "danger")
        return RedirectResponse(
            url=request.url_for("graduate_jobs_view"),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    application = active_application(user.id, listing_id)
    return templates.TemplateResponse(
        request=request,
        name="graduate/job_detail.html",
        context={
            "user": user,
            "listing": listing,
            "application": application,
            "cover_letter": "",
            "resume_text": "",
        },
    )


@router.post("/app/jobs/{listing_id}/apply")
async def graduate_job_apply_action(
    request: Request,
    listing_id: int,
    user: GraduateDep,
    cover_letter: str = Form(default=""),
    resume_text: str | None = Form(default=None),
):
    resume_text = resume_text or None
    result = applications.apply(
        user.id,
        listing_id,
        cover_letter,
        resume_text,
    )

    if result["ok"]:
        if result.get("external"):
            flash(request, result["message"])
        else:
            flash(request, "Application submitted.")
        return RedirectResponse(
            url=request.url_for(
                "graduate_job_detail_view",
                listing_id=listing_id,
            ),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    listing = get_listing(listing_id)
    if listing is None or not listings.is_open(listing):
        flash(request, "This job is no longer open", "danger")
        return RedirectResponse(
            url=request.url_for("graduate_jobs_view"),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    flash(request, result["error"], "danger")
    application = active_application(user.id, listing_id)
    return templates.TemplateResponse(
        request=request,
        name="graduate/job_detail.html",
        status_code=result.get("status_code", 400),
        context={
            "user": user,
            "listing": listing,
            "application": application,
            "cover_letter": cover_letter,
            "resume_text": resume_text or "",
        },
    )

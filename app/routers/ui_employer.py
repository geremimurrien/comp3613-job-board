from datetime import date

from fastapi import Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.dependencies.roles import EmployerDep
from app.services import applications, listings
from app.services.application_history import application_history
from app.services.employer_views import (
    employer_listings,
    listing_by_id,
    listing_for_application,
    username_for_user,
)
from app.utilities.flash import flash
from app.utilities.timefmt import trinidad_today

from . import router, templates


@router.get("/app/employer/listings", response_class=HTMLResponse)
async def employer_listings_view(request: Request, user: EmployerDep):
    return templates.TemplateResponse(
        request=request,
        name="employer/listings.html",
        context={
            "user": user,
            "listings": employer_listings(user.id),
        },
    )


@router.get("/app/employer/listings/new", response_class=HTMLResponse)
async def employer_new_listing_view(request: Request, user: EmployerDep):
    return templates.TemplateResponse(
        request=request,
        name="employer/new_listing.html",
        context={
            "user": user,
            "form": None,
            "today": trinidad_today().isoformat(),
        },
    )


@router.post("/app/employer/listings/new", response_class=HTMLResponse)
async def employer_new_listing_action(
    request: Request,
    user: EmployerDep,
    title: str = Form(),
    company: str = Form(),
    description: str = Form(),
    apply_mode: str = Form(),
    external_url: str | None = Form(default=None),
    deadline: str = Form(),
):
    form = {
        "title": title,
        "company": company,
        "description": description,
        "apply_mode": apply_mode,
        "external_url": external_url or "",
        "deadline": deadline,
    }
    today = trinidad_today()
    try:
        submitted_deadline = date.fromisoformat(deadline)
    except ValueError:
        submitted_deadline = None

    if submitted_deadline is not None and submitted_deadline < today:
        flash(request, "Deadline cannot be in the past.", "danger")
        return templates.TemplateResponse(
            request=request,
            name="employer/new_listing.html",
            context={
                "user": user,
                "form": form,
                "today": today.isoformat(),
            },
        )

    result = listings.submit_listing(
        user.id,
        title,
        company,
        description,
        apply_mode,
        deadline,
        external_url,
    )
    if not result["ok"]:
        flash(request, result["error"], "danger")
        return templates.TemplateResponse(
            request=request,
            name="employer/new_listing.html",
            context={
                "user": user,
                "form": form,
                "today": today.isoformat(),
            },
        )

    flash(request, "Submitted for admin review", "success")
    return RedirectResponse(
        url="/app/employer/listings",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get(
    "/app/employer/listings/{listing_id}/applicants",
    response_class=HTMLResponse,
)
async def employer_applicants_view(
    request: Request,
    user: EmployerDep,
    listing_id: int,
):
    listing = listing_by_id(listing_id)
    result = applications.listing_applicants(user.id, listing_id)
    applicant_views = []

    if not result["ok"]:
        flash(request, result["error"], "danger")
    elif result["ok"]:
        for applicant in result["applicants"]:
            history = application_history(applicant["id"])
            allowed_actions = history["allowed_actions"]

            status_history = []
            for change in history["status_history"]:
                change_view = dict(change)
                change_view["actor_username"] = username_for_user(
                    change["actor_id"]
                )
                status_history.append(change_view)

            applicant_views.append(
                {
                    **applicant,
                    "username": username_for_user(applicant["graduate_id"]),
                    "allowed_actions": allowed_actions,
                    "status_history": status_history,
                    "closed": history["closed"],
                }
            )

    return templates.TemplateResponse(
        request=request,
        name="employer/applicants.html",
        context={
            "user": user,
            "listing": listing if result["ok"] else None,
            "applicants": applicant_views,
        },
    )


@router.post(
    "/app/employer/applications/{application_id}/transition",
)
async def employer_application_transition(
    request: Request,
    user: EmployerDep,
    application_id: int,
    action: str = Form(),
):
    listing = listing_for_application(application_id)
    result = applications.transition_application(
        user.id,
        application_id,
        action,
    )
    if result["ok"]:
        flash(
            request,
            f"Moved from {result['from_status']} to {result['to_status']}",
            "success",
        )
    else:
        flash(request, result["error"], "danger")

    if listing is not None:
        redirect_url = f"/app/employer/listings/{listing.id}/applicants"
    else:
        redirect_url = "/app/employer/listings"
    return RedirectResponse(
        url=redirect_url,
        status_code=status.HTTP_303_SEE_OTHER,
    )

from datetime import datetime, timedelta, timezone

from sqlmodel import select

from app.models.application import Application
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.status_change import StatusChange
from app.services.application_history import application_history


def _login(client, username: str, password: str = "employer-dev") -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200


def _create_listing(db, users, *, status="published", deadline=None, employer="employer"):
    if deadline is None:
        deadline = (
            datetime.now(timezone.utc).date() + timedelta(days=7)
        ).isoformat()
    listing = Listing(
        employer_id=users[employer],
        title=f"UI listing {len(db.exec(select(Listing)).all())}",
        company="Test Company",
        description="Test role",
        apply_mode="collect",
        external_url=None,
        deadline=deadline,
        status=status,
    )
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


def _create_application(db, listing, users, graduate="grad.dcit", status="submitted"):
    application = Application(
        listing_id=listing.id,
        graduate_id=users[graduate],
        cover_letter=f"{status} cover letter",
        resume_text="Test resume",
        status=status,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


def test_owner_sees_legal_action_buttons(client, users, db):
    listing = _create_listing(db, users)
    _create_application(db, listing, users)
    _login(client, "employer")

    response = client.get(f"/app/employer/listings/{listing.id}/applicants")

    assert response.status_code == 200
    assert "Mark reviewed" in response.text
    assert "Shortlist" not in response.text
    assert "submitted cover letter" in response.text
    assert "grad.dcit" in response.text


def test_legal_transition_adds_history_and_notification(client, users, db):
    listing = _create_listing(db, users)
    application = _create_application(db, listing, users)
    _login(client, "employer")

    response = client.post(
        f"/app/employer/applications/{application.id}/transition",
        data={"action": "mark_reviewed"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    db.expire_all()
    changed = db.get(Application, application.id)
    assert changed.status == "reviewed"
    assert db.exec(
        select(StatusChange).where(
            StatusChange.application_id == application.id
        )
    ).first() is not None
    notification = db.exec(
        select(Notification).where(
            Notification.user_id == users["grad.dcit"]
        )
    ).first()
    assert notification is not None

    redirected = client.get(
        f"/app/employer/listings/{listing.id}/applicants"
    )
    assert "Moved from submitted to reviewed" in redirected.text
    assert redirected.text.count("Moved from submitted to reviewed") == 1
    assert "Status history" in redirected.text
    assert "submitted" in redirected.text
    assert "reviewed" in redirected.text
    assert "employer" in redirected.text


def test_application_history_actions_respect_listing_open_state(users, db):
    open_listing = _create_listing(db, users)
    closed_listing = _create_listing(db, users, status="unpublished")
    open_submitted = _create_application(
        db, open_listing, users, status="submitted"
    )
    open_reviewed = _create_application(
        db, open_listing, users, status="reviewed"
    )
    open_shortlisted = _create_application(
        db, open_listing, users, status="shortlisted"
    )
    closed_submitted = _create_application(
        db, closed_listing, users, status="submitted"
    )
    closed_reviewed = _create_application(
        db, closed_listing, users, status="reviewed"
    )
    closed_shortlisted = _create_application(
        db, closed_listing, users, status="shortlisted"
    )

    assert application_history(open_submitted.id)["allowed_actions"] == [
        "mark_reviewed"
    ]
    assert application_history(open_reviewed.id)["allowed_actions"] == [
        "shortlist"
    ]
    assert application_history(open_shortlisted.id)["allowed_actions"] == [
        "reject",
        "hire",
    ]
    assert application_history(closed_submitted.id)["allowed_actions"] == []
    assert application_history(closed_reviewed.id)["allowed_actions"] == []
    closed_history = application_history(closed_shortlisted.id)
    assert closed_history["allowed_actions"] == ["reject", "hire"]
    assert closed_history["status_history"] == []


def test_application_history_has_no_actions_when_listing_is_missing(users, db):
    application = Application(
        listing_id=999999,
        graduate_id=users["grad.dcit"],
        cover_letter="Orphaned application",
        resume_text="Test resume",
        status="shortlisted",
    )
    db.add(application)
    db.commit()
    db.refresh(application)

    history = application_history(application.id)

    assert history["ok"] is True
    assert history["allowed_actions"] == []
    assert history["status_history"] == []


def test_stale_action_shows_exact_refusal_and_changes_nothing(client, users, db):
    listing = _create_listing(db, users)
    application = _create_application(db, listing, users)
    _login(client, "employer")

    first = client.post(
        f"/app/employer/applications/{application.id}/transition",
        data={"action": "mark_reviewed"},
        follow_redirects=True,
    )
    assert first.status_code == 200
    assert first.text.count("Moved from submitted to reviewed") == 1

    stale = client.post(
        f"/app/employer/applications/{application.id}/transition",
        data={"action": "mark_reviewed"},
        follow_redirects=False,
    )
    assert stale.status_code == 303
    assert stale.headers["location"] == (
        f"/app/employer/listings/{listing.id}/applicants"
    )

    db.expire_all()
    assert db.get(Application, application.id).status == "reviewed"
    applicants_page = client.get(stale.headers["location"])
    assert (
        "invalid transition from reviewed using action mark_reviewed"
        in applicants_page.text
    )
    assert (
        applicants_page.text.count(
            "invalid transition from reviewed using action mark_reviewed"
        )
        == 1
    )


def test_employer2_cannot_view_or_change_owner_applications(client, users, db):
    listing = _create_listing(db, users)
    application = _create_application(db, listing, users)
    _login(client, "employer2")

    page = client.get(f"/app/employer/listings/{listing.id}/applicants")
    assert page.status_code == 200
    assert "forbidden" in page.text
    assert page.text.count("forbidden") == 1
    assert listing.title not in page.text
    assert "submitted cover letter" not in page.text
    assert "Mark reviewed" not in page.text

    response = client.post(
        f"/app/employer/applications/{application.id}/transition",
        data={"action": "mark_reviewed"},
        follow_redirects=False,
    )
    assert response.status_code == 303

    db.expire_all()
    assert db.get(Application, application.id).status == "submitted"
    redirected = client.get(
        f"/app/employer/listings/{listing.id}/applicants"
    )
    assert (
        "only the listing employer may transition applications"
        in redirected.text
    )


def test_closed_listing_hides_submitted_and_reviewed_but_keeps_shortlisted(
    client, users, db
):
    listing = _create_listing(
        db,
        users,
        status="unpublished",
    )
    _create_application(db, listing, users, status="submitted")
    _create_application(db, listing, users, status="reviewed")
    _create_application(db, listing, users, status="shortlisted")
    _login(client, "employer")

    page = client.get(f"/app/employer/listings/{listing.id}/applicants")

    assert page.status_code == 200
    assert (
        "Listing closed: this application can no longer be changed"
        in page.text
    )
    assert "Reject" in page.text
    assert "Hire" in page.text
    assert "Mark reviewed" not in page.text
    assert "Shortlist" not in page.text


def test_graduate_opening_employer_listings_gets_401(client):
    _login(client, "grad.dcit", "grad-dev")

    response = client.get("/app/employer/listings")

    assert response.status_code == 401

from datetime import datetime, timedelta, timezone

from sqlmodel import select

from app.models.application import Application
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.subscription import Subscription


def _login(client, username: str, password: str) -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200


def _create_listing(db, users, *, status="pending", days_until_deadline=7):
    deadline = (
        datetime.now(timezone.utc).date() + timedelta(days=days_until_deadline)
    ).isoformat()
    listing = Listing(
        employer_id=users["employer"],
        title="UI admin test listing",
        company="Admin Test Company",
        description="A listing created by the admin UI test.",
        apply_mode="collect",
        external_url=None,
        deadline=deadline,
        status=status,
    )
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


def test_pending_listing_is_displayed(client, users, db):
    listing = _create_listing(db, users)
    _login(client, "admin", "admin-dev")

    response = client.get("/admin/listings")

    assert response.status_code == 200
    assert listing.company in response.text
    assert listing.title in response.text
    assert f"/admin/listings/{listing.id}/publish" in response.text
    assert f"/admin/listings/{listing.id}/reject" in response.text


def test_publish_moves_listing_and_notifies_subscribed_graduate(
    client, users, db
):
    listing = _create_listing(db, users)
    seeded_subscription = db.exec(
        select(Subscription).where(
            Subscription.graduate_id == users["grad.dcit"]
        )
    ).first()
    if seeded_subscription is not None:
        db.delete(seeded_subscription)
        db.commit()
    db.add(Subscription(graduate_id=users["grad.dcit"]))
    db.commit()
    _login(client, "admin", "admin-dev")

    response = client.post(
        f"/admin/listings/{listing.id}/publish",
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/listings"
    db.expire_all()
    assert db.get(Listing, listing.id).status == "published"
    notification = db.exec(
        select(Notification).where(
            Notification.user_id == users["grad.dcit"]
        )
    ).first()
    assert notification is not None

    page = client.get(response.headers["location"])
    assert listing.title in page.text
    assert "1 subscribers notified" in page.text


def test_reject_removes_listing_from_pending(client, users, db):
    listing = _create_listing(db, users)
    _login(client, "admin", "admin-dev")

    response = client.post(
        f"/admin/listings/{listing.id}/reject",
        follow_redirects=False,
    )

    assert response.status_code == 303
    db.expire_all()
    assert db.get(Listing, listing.id).status == "rejected"
    page = client.get(response.headers["location"])
    assert listing.title not in page.text


def test_publishing_already_published_listing_shows_refusal_without_change(
    client, users, db
):
    listing = _create_listing(db, users, status="published")
    _login(client, "admin", "admin-dev")

    response = client.post(
        f"/admin/listings/{listing.id}/publish",
        follow_redirects=False,
    )

    assert response.status_code == 303
    db.expire_all()
    assert db.get(Listing, listing.id).status == "published"
    assert db.exec(select(Notification)).all() == []
    page = client.get(response.headers["location"])
    assert "only pending listings can be published" in page.text


def test_unpublish_removes_listing_from_open_published_section(
    client, users, db
):
    listing = _create_listing(db, users, status="published")
    _login(client, "admin", "admin-dev")

    response = client.post(
        f"/admin/listings/{listing.id}/unpublish",
        follow_redirects=False,
    )

    assert response.status_code == 303
    db.expire_all()
    assert db.get(Listing, listing.id).status == "unpublished"
    page = client.get(response.headers["location"])
    assert listing.title not in page.text


def test_expired_published_listing_is_displayed_as_closed(client, users, db):
    listing = _create_listing(
        db, users, status="published", days_until_deadline=-1
    )
    _login(client, "admin", "admin-dev")

    response = client.get("/admin/listings")

    assert response.status_code == 200
    assert listing.title in response.text
    company_cell = response.text.index(listing.company)
    row_end = response.text.index("</tr>", company_cell)
    assert "Closed" in response.text[company_cell:row_end]
    assert f"/admin/listings/{listing.id}/unpublish" in response.text
    assert f"/admin/listings/{listing.id}/export" in response.text


def test_expired_published_listing_can_be_unpublished(client, users, db):
    listing = _create_listing(
        db, users, status="published", days_until_deadline=-1
    )
    _login(client, "admin", "admin-dev")

    response = client.post(
        f"/admin/listings/{listing.id}/unpublish",
        follow_redirects=False,
    )

    assert response.status_code == 303
    db.expire_all()
    assert db.get(Listing, listing.id).status == "unpublished"


def test_non_admin_cannot_open_admin_listings(client):
    _login(client, "employer", "employer-dev")

    response = client.get("/admin/listings")

    assert response.status_code == 401

    _login(client, "grad.dcit", "grad-dev")
    response = client.get("/admin/listings")
    assert response.status_code == 401


def test_admin_can_export_applicants_as_json(client, users, db):
    listing = _create_listing(db, users, status="published")
    application = Application(
        listing_id=listing.id,
        graduate_id=users["grad.dcit"],
        cover_letter="Export test cover letter",
        resume_text="Export test resume",
        status="submitted",
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    _login(client, "admin", "admin-dev")

    response = client.get(f"/admin/listings/{listing.id}/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers["content-disposition"] == (
        f'attachment; filename="applicants-{listing.id}.json"'
    )
    assert response.json() == [
        {
            "id": application.id,
            "listing_id": listing.id,
            "graduate_id": users["grad.dcit"],
            "cover_letter": "Export test cover letter",
            "resume_text": "Export test resume",
            "status": "submitted",
        }
    ]


def test_admin_can_export_applicants_for_expired_published_listing(
    client, users, db
):
    listing = _create_listing(
        db, users, status="published", days_until_deadline=-1
    )
    application = Application(
        listing_id=listing.id,
        graduate_id=users["grad.dcit"],
        cover_letter="Expired listing cover letter",
        resume_text="Expired listing resume",
        status="submitted",
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    _login(client, "admin", "admin-dev")

    response = client.get(f"/admin/listings/{listing.id}/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()[0]["cover_letter"] == "Expired listing cover letter"
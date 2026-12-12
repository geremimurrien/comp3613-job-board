from datetime import timedelta

from sqlmodel import select

from app.models.listing import Listing
from app.utilities.timefmt import trinidad_today


def _login_as_employer(client):
    response = client.post(
        "/login",
        data={"username": "employer", "password": "employer-dev"},
        follow_redirects=False,
    )
    assert response.status_code == 303


def _listing_form(deadline, title="Deadline test listing"):
    return {
        "title": title,
        "company": "Test Company",
        "description": "A test role.",
        "apply_mode": "collect",
        "deadline": deadline,
    }


def test_past_deadline_is_rejected_without_creating_listing(client, db):
    _login_as_employer(client)
    deadline = (trinidad_today() - timedelta(days=1)).isoformat()
    form = _listing_form(deadline, title="Past deadline listing")

    response = client.post(
        "/app/employer/listings/new",
        data=form,
        follow_redirects=False,
    )

    assert response.status_code == 200
    assert "Deadline cannot be in the past." in response.text
    assert 'value="Past deadline listing"' in response.text
    assert "A test role." in response.text
    assert db.exec(
        select(Listing).where(Listing.title == "Past deadline listing")
    ).all() == []


def test_today_deadline_is_accepted(client, db):
    _login_as_employer(client)
    today = trinidad_today()
    page = client.get("/app/employer/listings/new")
    assert f'min="{today.isoformat()}"' in page.text

    response = client.post(
        "/app/employer/listings/new",
        data=_listing_form(today.isoformat(), title="Today deadline listing"),
        follow_redirects=False,
    )

    assert response.status_code == 303
    listing = db.exec(
        select(Listing).where(Listing.title == "Today deadline listing")
    ).one()
    assert listing.deadline == today.isoformat()


def test_future_deadline_is_accepted(client, db):
    _login_as_employer(client)
    deadline = (trinidad_today() + timedelta(days=1)).isoformat()

    response = client.post(
        "/app/employer/listings/new",
        data=_listing_form(deadline, title="Future deadline listing"),
        follow_redirects=False,
    )

    assert response.status_code == 303
    listing = db.exec(
        select(Listing).where(Listing.title == "Future deadline listing")
    ).one()
    assert listing.deadline == deadline

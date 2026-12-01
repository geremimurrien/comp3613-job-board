from fastapi.testclient import TestClient
from sqlmodel import select

from app.models.application import Application
from app.models.listing import Listing
from app.models.user import User
from app.services.applications import transition_application


def login(
    client: TestClient,
    username: str = "grad.dcit",
    password: str = "grad-dev",
) -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303


def get_listing(db, title: str) -> Listing:
    return db.exec(select(Listing).where(Listing.title == title)).one()


def get_user(db, username: str) -> User:
    return db.exec(select(User).where(User.username == username)).one()


def test_dcit_graduate_sees_seeded_applications(client) -> None:
    login(client)

    response = client.get("/app/applications")

    assert response.status_code == 200
    assert "Expired Analyst Role" in response.text


def test_closed_listing_uses_application_display_status(client) -> None:
    login(client)

    response = client.get("/app/applications")

    assert response.status_code == 200
    assert response.text.count(">closed</span>") == 2
    assert ">shortlisted</span>" in response.text
    assert ">rejected</span>" in response.text
    assert ">hired</span>" in response.text


def test_status_transition_appears_in_newest_first_order(
    client,
    db,
    users,
) -> None:
    login(client)
    listing = get_listing(db, "Junior Software Engineer")
    response = client.post(
        f"/app/jobs/{listing.id}/apply",
        data={"cover_letter": "Application for history test"},
        follow_redirects=False,
    )
    assert response.status_code == 303

    graduate = get_user(db, "grad.dcit")
    application = db.exec(
        select(Application).where(
            Application.listing_id == listing.id,
            Application.graduate_id == graduate.id,
        )
    ).one()
    result = transition_application(
        users["employer"],
        application.id,
        "mark_reviewed",
    )
    assert result["ok"] is True

    response = client.get("/app/applications")

    assert response.status_code == 200
    assert response.text.index("Junior Software Engineer") < response.text.index(
        "Expired Analyst Role"
    )
    assert ">reviewed</span>" in response.text
    assert "<td>submitted</td>" in response.text
    assert "<td>reviewed</td>" in response.text


def test_graduate_without_applications_sees_empty_state(client) -> None:
    login(client, "grad.other")

    response = client.get("/app/applications")

    assert response.status_code == 200
    assert "You have not applied for any jobs yet" in response.text
    assert 'href="/app/jobs"' in response.text


def test_applications_are_private_to_each_graduate(client, db) -> None:
    listing = get_listing(db, "Junior Software Engineer")
    graduate = get_user(db, "grad.other")
    db.add(
        Application(
            listing_id=listing.id,
            graduate_id=graduate.id,
            cover_letter="Unique private cover letter 84721",
            resume_text="Private resume",
            status="submitted",
        )
    )
    db.commit()

    login(client, "grad.dcit")
    dcit_response = client.get("/app/applications")
    assert dcit_response.status_code == 200
    assert "Junior Software Engineer" not in dcit_response.text

    login(client, "grad.other")
    other_response = client.get("/app/applications")
    assert other_response.status_code == 200
    assert "Junior Software Engineer" in other_response.text
    assert "Expired Analyst Role" not in other_response.text


def test_missing_listing_application_is_shown(client, db) -> None:
    graduate = get_user(db, "grad.dcit")
    db.add(
        Application(
            listing_id=999999,
            graduate_id=graduate.id,
            cover_letter="Application for a missing listing",
            resume_text="Resume",
            status="submitted",
        )
    )
    db.commit()

    login(client)
    response = client.get("/app/applications")

    assert response.status_code == 200
    assert "Listing no longer available" in response.text


def test_employer_cannot_open_graduate_applications(client) -> None:
    login(client, "employer", "employer-dev")

    response = client.get("/app/applications")

    assert response.status_code == 401

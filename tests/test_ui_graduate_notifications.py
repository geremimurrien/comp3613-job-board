from fastapi.testclient import TestClient
from sqlmodel import select

from app.models.application import Application
from app.models.listing import Listing
from app.models.user import User
from app.services.applications import transition_application
from app.services.listings import publish_listing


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


def _apply_and_mark_reviewed(client, db, users) -> int:
    login(client)
    listing = get_listing(db, "Junior Software Engineer")
    response = client.post(
        f"/app/jobs/{listing.id}/apply",
        data={"cover_letter": "Application for notification test"},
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
    transition_result = transition_application(
        users["employer"],
        application.id,
        "mark_reviewed",
    )
    assert transition_result["ok"] is True
    return application.id


def test_status_change_notifies_graduate(client, db, users) -> None:
    _apply_and_mark_reviewed(client, db, users)

    response = client.get("/app/notifications")

    assert response.status_code == 200
    assert "changed from submitted to reviewed" in response.text


def test_refused_transition_creates_no_notification(client, db, users) -> None:
    application_id = _apply_and_mark_reviewed(client, db, users)
    before_failed_change = client.get("/app/notifications")
    assert before_failed_change.status_code == 200
    before_count = before_failed_change.text.count('class="list-group-item"')
    assert "changed from submitted to reviewed" in before_failed_change.text

    refused_result = transition_application(
        users["employer"],
        application_id,
        "hire",
    )
    assert refused_result["ok"] is False
    after_failed_change = client.get("/app/notifications")
    assert after_failed_change.text.count('class="list-group-item"') == before_count


def test_publish_notifies_subscribed_graduate_only(client, db, users) -> None:
    qa_intern = get_listing(db, "QA Intern")
    publish_result = publish_listing(users["admin"], qa_intern.id)
    assert publish_result["ok"] is True

    login(client)
    dcit_response = client.get("/app/notifications")
    assert dcit_response.status_code == 200
    assert "New job published: QA Intern" in dcit_response.text

    login(client, "grad.other")
    other_response = client.get("/app/notifications")
    assert other_response.status_code == 200
    assert "New job published: QA Intern" not in other_response.text


def test_notifications_are_newest_first(client, db, users) -> None:
    _apply_and_mark_reviewed(client, db, users)
    qa_intern = get_listing(db, "QA Intern")
    publish_result = publish_listing(users["admin"], qa_intern.id)
    assert publish_result["ok"] is True

    dcit_response = client.get("/app/notifications")
    assert dcit_response.status_code == 200
    assert "New job published: QA Intern" in dcit_response.text
    assert "changed from submitted to reviewed" in dcit_response.text
    assert dcit_response.text.index("New job published: QA Intern") < (
        dcit_response.text.index("changed from submitted to reviewed")
    )


def test_graduate_cannot_see_another_graduates_notifications(
    client,
    db,
    users,
) -> None:
    _apply_and_mark_reviewed(client, db, users)
    qa_intern = get_listing(db, "QA Intern")
    publish_result = publish_listing(users["admin"], qa_intern.id)
    assert publish_result["ok"] is True

    login(client, "grad.other")
    other_response = client.get("/app/notifications")
    assert other_response.status_code == 200
    assert "changed from submitted to reviewed" not in other_response.text
    assert "New job published: QA Intern" not in other_response.text


def test_graduate_without_notifications_sees_empty_state(client) -> None:
    login(client, "grad.other")

    response = client.get("/app/notifications")

    assert response.status_code == 200
    assert "You have no notifications yet" in response.text


def test_employer_cannot_open_graduate_notifications(client) -> None:
    login(client, "employer", "employer-dev")

    response = client.get("/app/notifications")

    assert response.status_code == 401

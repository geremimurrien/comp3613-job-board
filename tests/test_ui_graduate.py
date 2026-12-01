from fastapi.testclient import TestClient
from sqlmodel import select

from app.models.application import Application
from app.models.listing import Listing
from app.models.subscription import Subscription
from app.models.user import User
from app.utilities.security import encrypt_password


def login(client: TestClient, username: str = "grad.dcit") -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": "grad-dev"},
        follow_redirects=False,
    )
    assert response.status_code == 303


def listing_id(db, title: str) -> int:
    return db.exec(select(Listing).where(Listing.title == title)).one().id


def test_dcit_graduate_sees_subscribed(client) -> None:
    login(client)
    response = client.get("/app/jobs")

    assert response.status_code == 200
    assert "Subscribed" in response.text


def test_new_dcit_graduate_can_subscribe(client, db) -> None:
    graduate = User(
        username="grad.new",
        email="grad.new@example.com",
        password=encrypt_password("grad-dev"),
        role="graduate",
        programme="DCIT",
        field_preference="software",
        resume_text="Python resume.",
    )
    db.add(graduate)
    db.commit()
    db.refresh(graduate)

    login(client, "grad.new")
    response = client.post("/app/jobs/subscribe", follow_redirects=False)

    assert response.status_code == 303
    subscriptions = db.exec(
        select(Subscription).where(
            Subscription.graduate_id == graduate.id
        )
    ).all()
    assert len(subscriptions) == 1


def test_non_dcit_graduate_cannot_subscribe(client, db) -> None:
    login(client, "grad.other")
    before = db.exec(select(Subscription)).all()
    response = client.post(
        "/app/jobs/subscribe",
        follow_redirects=False,
    )

    assert response.status_code == 303
    response = client.get("/app/jobs")
    assert "DCIT graduates only" in response.text
    after = db.exec(select(Subscription)).all()
    assert len(after) == len(before)


def test_non_dcit_apply_is_failed_with_no_application(client, db) -> None:
    login(client, "grad.other")
    lid = listing_id(db, "Junior Software Engineer")
    before = db.exec(select(Application)).all()

    response = client.post(
        f"/app/jobs/{lid}/apply",
        data={"cover_letter": "I want this job.", "resume_text": "My resume"},
        follow_redirects=False,
    )

    assert response.status_code == 403
    assert "DCIT graduates only" in response.text
    assert len(db.exec(select(Application)).all()) == len(before)


def test_empty_cover_letter_keeps_typed_resume(client, db) -> None:
    login(client)
    lid = listing_id(db, "Junior Software Engineer")
    before = db.exec(select(Application)).all()

    response = client.post(
        f"/app/jobs/{lid}/apply",
        data={"cover_letter": "", "resume_text": "Typed resume text"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert "cover letter is required" in response.text
    assert "Typed resume text" in response.text
    assert len(db.exec(select(Application)).all()) == len(before)


def test_duplicate_application_is_failed_with_no_new_row(client, db) -> None:
    login(client)
    lid = listing_id(db, "Junior Software Engineer")
    graduate = db.exec(
        select(User).where(User.username == "grad.dcit")
    ).one()
    db.add(
        Application(
            listing_id=lid,
            graduate_id=graduate.id,
            cover_letter="Existing",
            resume_text="Existing resume",
            status="submitted",
        )
    )
    db.commit()
    before = db.exec(select(Application)).all()

    response = client.post(
        f"/app/jobs/{lid}/apply",
        data={"cover_letter": "Another application", "resume_text": ""},
        follow_redirects=False,
    )

    assert response.status_code == 409
    assert "active application already exists" in response.text
    assert len(db.exec(select(Application)).all()) == len(before)


def test_expired_listing_apply_creates_no_application(client, db) -> None:
    login(client)
    lid = listing_id(db, "Expired Analyst Role")
    before = db.exec(select(Application)).all()

    response = client.post(
        f"/app/jobs/{lid}/apply",
        data={"cover_letter": "I want this expired job.", "resume_text": ""},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert len(db.exec(select(Application)).all()) == len(before)
    assert client.get("/app/jobs").status_code == 200


def test_can_reapply_after_rejection(client, db) -> None:
    login(client)
    lid = listing_id(db, "Junior Software Engineer")
    graduate = db.exec(
        select(User).where(User.username == "grad.dcit")
    ).one()
    old_application = Application(
        listing_id=lid,
        graduate_id=graduate.id,
        cover_letter="Rejected application",
        resume_text="Old resume",
        status="rejected",
    )
    db.add(old_application)
    db.commit()
    db.refresh(old_application)

    response = client.post(
        f"/app/jobs/{lid}/apply",
        data={"cover_letter": "My new application", "resume_text": "New resume"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    applications = db.exec(
        select(Application).where(
            Application.listing_id == lid,
            Application.graduate_id == graduate.id,
        )
    ).all()
    new_application = next(
        application for application in applications
        if application.id != old_application.id
    )
    db.refresh(old_application)
    assert old_application.status == "rejected"
    assert new_application.status == "submitted"


def test_employer_cannot_open_graduate_jobs(client) -> None:
    response = client.post(
        "/login",
        data={"username": "employer", "password": "employer-dev"},
        follow_redirects=False,
    )
    assert response.status_code == 303

    assert client.get("/app/jobs").status_code == 401


def test_external_listing_has_link_no_form_and_no_application(client, db) -> None:
    listing = db.exec(
        select(Listing).where(Listing.title == "QA Intern")
    ).one()
    listing.status = "published"
    db.add(listing)
    db.commit()

    login(client)
    response = client.get(f"/app/jobs/{listing.id}")

    assert response.status_code == 200
    assert "https://example.com/apply/qa" in response.text
    assert "Apply on company website" in response.text
    assert 'name="cover_letter"' not in response.text

    before = db.exec(select(Application)).all()
    post_response = client.post(
        f"/app/jobs/{listing.id}/apply",
        data={"cover_letter": "Not used", "resume_text": "Not used"},
        follow_redirects=False,
    )
    assert post_response.status_code == 303
    assert len(db.exec(select(Application)).all()) == len(before)


def test_external_listing_rejects_javascript_url(client, db) -> None:
    listing = db.exec(
        select(Listing).where(Listing.title == "QA Intern")
    ).one()
    listing.status = "published"
    listing.external_url = "javascript:alert(1)"
    db.add(listing)
    db.commit()

    login(client)
    response = client.get(f"/app/jobs/{listing.id}")

    assert response.status_code == 200
    assert 'href="javascript:' not in response.text
    assert "The company link for this job is not available." in response.text


def test_cover_letter_is_html_escaped(client, db) -> None:
    login(client)
    lid = listing_id(db, "Junior Software Engineer")

    response = client.post(
        f"/app/jobs/{lid}/apply",
        data={
            "cover_letter": "<script>alert(1)</script>",
            "resume_text": "Python",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303

    detail = client.get(f"/app/jobs/{lid}")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in detail.text
    assert "<script>alert(1)</script>" not in detail.text


def test_closed_and_missing_detail_redirect(client, db) -> None:
    login(client)
    expired = db.exec(
        select(Listing).where(Listing.title == "Expired Analyst Role")
    ).one()

    expired_response = client.get(
        f"/app/jobs/{expired.id}",
        follow_redirects=False,
    )
    missing_response = client.get(
        "/app/jobs/999999",
        follow_redirects=False,
    )

    assert expired_response.status_code == 303
    assert missing_response.status_code == 303

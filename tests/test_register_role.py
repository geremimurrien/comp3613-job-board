import pytest
from sqlmodel import select

from app.models.user import User


@pytest.mark.parametrize(
    ("role", "home_heading", "home_link"),
    [
        ("graduate", "Graduate home", 'href="/app/jobs"'),
        ("employer", "Employer home", 'href="/app/employer/listings"'),
    ],
)
def test_registration_role_is_stored_and_shows_matching_home(
    client, db, role, home_heading, home_link
):
    username = f"new-{role}"
    response = client.post(
        "/register",
        data={
            "username": username,
            "email": f"{username}@example.com",
            "password": "test-password",
            "role": role,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    user = db.exec(select(User).where(User.username == username)).one()
    assert user.role == role

    login_response = client.post(
        "/login",
        data={"username": username, "password": "test-password"},
        follow_redirects=False,
    )
    assert login_response.status_code == 303
    home = client.get("/app")

    assert home.status_code == 200
    assert home_heading in home.text
    assert home_link in home.text


def test_registration_rejects_admin_role_by_falling_back_to_graduate(client, db):
    response = client.post(
        "/register",
        data={
            "username": "tampered-role",
            "email": "tampered-role@example.com",
            "password": "test-password",
            "role": "admin",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    user = db.exec(select(User).where(User.username == "tampered-role")).one()
    assert user.role == "graduate"
    assert user.role != "admin"


def test_registration_without_role_defaults_to_graduate(client, db):
    response = client.post(
        "/register",
        data={
            "username": "default-role",
            "email": "default-role@example.com",
            "password": "test-password",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    user = db.exec(select(User).where(User.username == "default-role")).one()
    assert user.role == "graduate"

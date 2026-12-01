from fastapi import FastAPI

from app.dependencies.roles import EmployerDep, GraduateDep


def _login(client, username: str, password: str) -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200


def test_role_dependencies_reject_the_other_role(client) -> None:
    app: FastAPI = client.app

    @app.get("/__test/employer-only")
    async def employer_only(user: EmployerDep):
        return {"username": user.username}

    @app.get("/__test/graduate-only")
    async def graduate_only(user: GraduateDep):
        return {"username": user.username}

    _login(client, "grad.dcit", "grad-dev")
    assert client.get("/__test/employer-only").status_code == 401

    _login(client, "employer", "employer-dev")
    assert client.get("/__test/graduate-only").status_code == 401


def test_admin_navigation_appears_on_admin_home(client) -> None:
    _login(client, "admin", "admin-dev")

    response = client.get("/admin")

    assert response.status_code == 200
    assert 'href="/admin/listings"' in response.text
    assert "Listings" in response.text


def test_graduate_navigation_appears_on_app_home(client) -> None:
    _login(client, "grad.dcit", "grad-dev")

    response = client.get("/app")

    assert response.status_code == 200
    assert 'href="/app/jobs"' in response.text
    assert 'href="/app/applications"' in response.text
    assert 'href="/app/notifications"' in response.text

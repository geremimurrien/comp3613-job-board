def _login_as_admin(client):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "admin-dev"},
    )
    assert response.status_code == 200


def test_admin_listings_without_view_shows_both_sections(client):
    _login_as_admin(client)

    response = client.get("/admin/listings")

    assert response.status_code == 200
    assert 'id="pending-listings"' in response.text
    assert 'id="published-listings"' in response.text
    assert "Review listings" in response.text


def test_admin_listings_pending_view_shows_only_pending_section(client):
    _login_as_admin(client)

    response = client.get("/admin/listings?view=pending")

    assert response.status_code == 200
    assert 'id="pending-listings"' in response.text
    assert 'id="published-listings"' not in response.text
    assert "Pending review" in response.text
    assert 'href="/admin/listings">View all listings</a>' in response.text


def test_admin_listings_published_view_shows_only_published_section(client):
    _login_as_admin(client)

    response = client.get("/admin/listings?view=published")

    assert response.status_code == 200
    assert 'id="pending-listings"' not in response.text
    assert 'id="published-listings"' in response.text
    assert "Published listings" in response.text
    assert 'href="/admin/listings">View all listings</a>' in response.text


def test_admin_listings_invalid_view_shows_both_sections(client):
    _login_as_admin(client)

    response = client.get("/admin/listings?view=other")

    assert response.status_code == 200
    assert 'id="pending-listings"' in response.text
    assert 'id="published-listings"' in response.text
    assert "Review listings" in response.text
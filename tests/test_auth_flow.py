import pytest


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def login(client, email: str, password: str) -> dict:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def refresh(client, refresh_token: str):
    return await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )


@pytest.mark.anyio
async def test_bootstrap_admin_can_login_without_password_change(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@company.com", "password": "admin123"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["user"]["role"] == "ADMIN"
    assert payload["user"]["must_change_password"] is False


@pytest.mark.anyio
async def test_admin_creates_analyst_and_viewer_with_forced_password_change(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    headers = auth_headers(admin_login["access_token"])

    analyst_response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "name": "Jane Analyst",
            "email": "jane@company.com",
            "password": "TempPass123!",
            "role": "ANALYST",
        },
    )
    viewer_response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "name": "Vikram Viewer",
            "email": "vikram@company.com",
            "password": "TempPass123!",
            "role": "VIEWER",
        },
    )

    assert analyst_response.status_code == 201, analyst_response.text
    assert viewer_response.status_code == 201, viewer_response.text
    assert analyst_response.json()["must_change_password"] is True
    assert viewer_response.json()["must_change_password"] is True


@pytest.mark.anyio
async def test_analyst_must_change_password_before_accessing_dashboard(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    admin_headers = auth_headers(admin_login["access_token"])

    create_response = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "Jane Analyst",
            "email": "jane@company.com",
            "password": "TempPass123!",
            "role": "ANALYST",
        },
    )
    assert create_response.status_code == 201, create_response.text

    analyst_login = await login(client, "jane@company.com", "TempPass123!")
    assert analyst_login["user"]["must_change_password"] is True
    analyst_headers = auth_headers(analyst_login["access_token"])

    blocked_response = await client.get(
        "/api/v1/dashboard/summary",
        headers=analyst_headers,
    )
    assert blocked_response.status_code == 403
    assert "Password change required" in blocked_response.json()["detail"]

    password_change_response = await client.put(
        "/api/v1/auth/change-password",
        headers=analyst_headers,
        json={
            "current_password": "TempPass123!",
            "new_password": "NewSecurePass123!",
        },
    )
    assert password_change_response.status_code == 200, password_change_response.text
    assert password_change_response.json()["must_change_password"] is False

    # Token version was incremented on password change; re-login to get a fresh token.
    post_change_login = await login(client, "jane@company.com", "NewSecurePass123!")
    new_analyst_headers = auth_headers(post_change_login["access_token"])

    allowed_response = await client.get(
        "/api/v1/dashboard/summary",
        headers=new_analyst_headers,
    )
    assert allowed_response.status_code == 200, allowed_response.text
    assert allowed_response.json()["role"] == "ANALYST"


@pytest.mark.anyio
async def test_password_reset_invalidates_existing_sessions(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    admin_headers = auth_headers(admin_login["access_token"])

    create_response = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "Nina Analyst",
            "email": "nina@company.com",
            "password": "TempPass123!",
            "role": "ANALYST",
        },
    )
    assert create_response.status_code == 201, create_response.text

    analyst_login = await login(client, "nina@company.com", "TempPass123!")
    analyst_headers = auth_headers(analyst_login["access_token"])

    password_change_response = await client.put(
        "/api/v1/auth/change-password",
        headers=analyst_headers,
        json={
            "current_password": "TempPass123!",
            "new_password": "AnalystPass123!",
        },
    )
    assert password_change_response.status_code == 200, password_change_response.text

    post_change_login = await login(client, "nina@company.com", "AnalystPass123!")
    stale_access_headers = auth_headers(post_change_login["access_token"])
    stale_refresh_token = post_change_login["refresh_token"]
    user_id = post_change_login["user"]["id"]

    reset_response = await client.post(
        f"/api/v1/users/{user_id}/reset-password",
        headers=admin_headers,
        json={"temporary_password": "ResetPass123!"},
    )
    assert reset_response.status_code == 200, reset_response.text

    stale_access_response = await client.get(
        "/api/v1/auth/me",
        headers=stale_access_headers,
    )
    assert stale_access_response.status_code == 401

    stale_refresh_response = await refresh(client, stale_refresh_token)
    assert stale_refresh_response.status_code == 401
    assert stale_refresh_response.json()["detail"] == "Refresh token has been invalidated."


@pytest.mark.anyio
async def test_inactive_users_cannot_refresh_tokens(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    admin_headers = auth_headers(admin_login["access_token"])

    create_response = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "Ravi Viewer",
            "email": "ravi@company.com",
            "password": "TempPass123!",
            "role": "VIEWER",
        },
    )
    assert create_response.status_code == 201, create_response.text

    viewer_login = await login(client, "ravi@company.com", "TempPass123!")
    viewer_headers = auth_headers(viewer_login["access_token"])

    password_change_response = await client.put(
        "/api/v1/auth/change-password",
        headers=viewer_headers,
        json={
            "current_password": "TempPass123!",
            "new_password": "ViewerPass123!",
        },
    )
    assert password_change_response.status_code == 200, password_change_response.text

    refreshed_login = await login(client, "ravi@company.com", "ViewerPass123!")
    user_id = refreshed_login["user"]["id"]

    deactivate_response = await client.patch(
        f"/api/v1/users/{user_id}/status",
        headers=admin_headers,
        json={"status": "INACTIVE"},
    )
    assert deactivate_response.status_code == 200, deactivate_response.text

    refresh_response = await refresh(client, refreshed_login["refresh_token"])
    assert refresh_response.status_code == 403
    assert refresh_response.json()["detail"] == "Account is inactive."

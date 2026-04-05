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


@pytest.mark.anyio
async def test_admin_can_crud_records_and_dashboard_updates(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    headers = auth_headers(admin_login["access_token"])

    create_income = await client.post(
        "/api/v1/records",
        headers=headers,
        json={
            "amount": "125000.00",
            "type": "INCOME",
            "category": "Enterprise Sales",
            "date": "2026-04-01",
            "description": "Annual contract",
        },
    )
    create_expense = await client.post(
        "/api/v1/records",
        headers=headers,
        json={
            "amount": "43000.00",
            "type": "EXPENSE",
            "category": "Operations",
            "date": "2026-04-02",
            "description": "Platform and staffing",
        },
    )

    assert create_income.status_code == 201, create_income.text
    assert create_expense.status_code == 201, create_expense.text

    income_id = create_income.json()["id"]
    update_response = await client.put(
        f"/api/v1/records/{income_id}",
        headers=headers,
        json={
            "amount": "130000.00",
            "type": "INCOME",
            "category": "Enterprise Sales",
            "date": "2026-04-01",
            "description": "Expanded annual contract",
        },
    )
    assert update_response.status_code == 200, update_response.text
    assert update_response.json()["amount"] in (130000, "130000.00")

    list_response = await client.get("/api/v1/records?sort_by=amount&sort_order=desc", headers=headers)
    assert list_response.status_code == 200, list_response.text
    list_payload = list_response.json()
    assert list_payload["total"] == 2
    assert len(list_payload["items"]) == 2

    dashboard_response = await client.get("/api/v1/dashboard/summary", headers=headers)
    assert dashboard_response.status_code == 200, dashboard_response.text
    summary = dashboard_response.json()
    assert summary["record_count"] == 2
    assert summary["total_income"] in (130000, "130000.00")
    assert summary["total_expense"] in (43000, "43000.00")

    delete_response = await client.delete(f"/api/v1/records/{income_id}", headers=headers)
    assert delete_response.status_code == 204, delete_response.text

    list_after_delete = await client.get("/api/v1/records", headers=headers)
    assert list_after_delete.status_code == 200, list_after_delete.text
    assert list_after_delete.json()["total"] == 1


@pytest.mark.anyio
async def test_analyst_can_view_records_but_cannot_create_them(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    admin_headers = auth_headers(admin_login["access_token"])

    create_user = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "Asha Analyst",
            "email": "asha@company.com",
            "password": "TempPass123!",
            "role": "ANALYST",
        },
    )
    assert create_user.status_code == 201, create_user.text

    analyst_login = await login(client, "asha@company.com", "TempPass123!")
    analyst_headers = auth_headers(analyst_login["access_token"])

    password_change = await client.put(
        "/api/v1/auth/change-password",
        headers=analyst_headers,
        json={
            "current_password": "TempPass123!",
            "new_password": "AnalystPass123!",
        },
    )
    assert password_change.status_code == 200, password_change.text

    # Token version was incremented on password change; re-login to get a fresh token.
    post_change_login = await login(client, "asha@company.com", "AnalystPass123!")
    analyst_headers = auth_headers(post_change_login["access_token"])
    create_record = await client.post(
        "/api/v1/records",
        headers=analyst_headers,
        json={
            "amount": "2000.00",
            "type": "EXPENSE",
            "category": "Travel",
            "date": "2026-04-03",
            "description": "Field visit",
        },
    )
    assert create_record.status_code == 403

    list_response = await client.get("/api/v1/records", headers=analyst_headers)
    assert list_response.status_code == 200, list_response.text


@pytest.mark.anyio
async def test_record_filters_support_type_category_description_and_dates(client):
    admin_login = await login(client, "admin@company.com", "admin123")
    headers = auth_headers(admin_login["access_token"])

    seed_payloads = [
        {
            "amount": "1200.00",
            "type": "EXPENSE",
            "category": "Marketing",
            "date": "2026-04-03",
            "description": "Google search campaign",
        },
        {
            "amount": "2200.00",
            "type": "EXPENSE",
            "category": "Operations",
            "date": "2026-04-05",
            "description": "Travel booking for audit review",
        },
        {
            "amount": "9800.00",
            "type": "INCOME",
            "category": "Consulting",
            "date": "2026-04-05",
            "description": "Treasury consulting sprint",
        },
    ]

    for payload in seed_payloads:
        response = await client.post("/api/v1/records", headers=headers, json=payload)
        assert response.status_code == 201, response.text

    filtered = await client.get(
        "/api/v1/records?type=EXPENSE&category=Marketing&description=google&date_from=2026-04-01&date_to=2026-04-04",
        headers=headers,
    )
    assert filtered.status_code == 200, filtered.text
    filtered_items = filtered.json()["items"]
    assert len(filtered_items) == 1
    assert filtered_items[0]["category"] == "Marketing"

    particular_date = await client.get(
        "/api/v1/records?date_from=2026-04-05&date_to=2026-04-05",
        headers=headers,
    )
    assert particular_date.status_code == 200, particular_date.text
    particular_items = particular_date.json()["items"]
    assert len(particular_items) == 2

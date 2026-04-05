import pytest


@pytest.mark.anyio
async def test_root_serves_frontend(client):
    response = await client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Finance Dashboard" in response.text
    assert "Change your temporary password" in response.text


@pytest.mark.anyio
async def test_static_assets_are_served(client):
    css_response = await client.get("/static/styles.css")
    js_response = await client.get("/static/app.js")

    assert css_response.status_code == 200
    assert "text/css" in css_response.headers["content-type"]
    assert "--bg" in css_response.text

    assert js_response.status_code == 200
    assert "application/javascript" in js_response.headers["content-type"]
    assert "generatePassword" in js_response.text

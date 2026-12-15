import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

API = "/api/v1/auth"
USER = {"email": "nueva@example.com", "name": "Nueva", "password": "secreta123"}


@pytest.fixture
def client():
    with TestClient(create_app()) as c:
        yield c


def login(client, email=USER["email"], password=USER["password"]):
    return client.post(f"{API}/login", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def request_code(client, email=USER["email"]):
    client.post(f"{API}/password-reset/request", json={"email": email})
    return client.app.state.mailer.outbox[-1].body


def confirm(client, code, password="cambiada123"):
    return client.post(f"{API}/password-reset/confirm",
                       json={"email": USER["email"], "code": code, "password": password})


def test_register_login_me_logout(client):
    created = client.post(f"{API}/register", json=USER)
    assert created.status_code == 201 and created.json()["role"] == "client"
    assert "password" not in created.text
    token = login(client).json()["access_token"]
    assert client.get(f"{API}/me", headers=bearer(token)).json()["email"] == USER["email"]
    assert client.post(f"{API}/logout", headers=bearer(token)).status_code == 204
    assert client.get(f"{API}/me", headers=bearer(token)).status_code == 401


def test_rejections(client):
    client.post(f"{API}/register", json=USER)
    assert client.post(f"{API}/register", json=USER | {"email": "NUEVA@example.com"}).status_code == 409
    assert client.post(f"{API}/register", json=USER | {"password": "corta"}).status_code == 422
    assert login(client, password="incorrecta").status_code == 401
    assert login(client, email="nadie@example.com").status_code == 401
    assert client.get(f"{API}/me").status_code == 401


def test_fixtures_loaded(client):
    assert login(client, "admin@example.com", "Demo1234!").status_code == 200


def test_expired_token_and_code():
    with TestClient(create_app(Settings(token_ttl_minutes=-1, reset_ttl_minutes=-1))) as c:
        c.post(f"{API}/register", json=USER)
        token = login(c).json()["access_token"]
        assert c.get(f"{API}/me", headers=bearer(token)).status_code == 401
        assert confirm(c, request_code(c)).status_code == 400


def test_reset_is_single_use_and_revokes_sessions(client):
    client.post(f"{API}/register", json=USER)
    token = login(client).json()["access_token"]
    old = request_code(client)
    code = request_code(client)
    assert confirm(client, old).status_code == 400
    assert confirm(client, code).status_code == 204
    assert confirm(client, code).status_code == 400
    assert client.get(f"{API}/me", headers=bearer(token)).status_code == 401
    assert login(client).status_code == 401
    assert login(client, password="cambiada123").status_code == 200


def test_unknown_email_sends_nothing(client):
    response = client.post(f"{API}/password-reset/request", json={"email": "nadie@example.com"})
    assert response.status_code == 202 and client.app.state.mailer.outbox == []


def test_web_flow(client):
    for page in ("register", "login", "recover", "reset"):
        assert client.get(f"/app/{page}").status_code == 200
    client.post("/app/register", data=USER)
    home = client.post("/app/login", data=USER)
    assert home.url.path == "/app" and USER["email"] in home.text
    assert client.post("/app/logout").url.path == "/app/login"
    assert client.get("/app").url.path == "/app/login"
    client.post("/app/recover", data=USER)
    code = client.app.state.mailer.outbox[-1].body
    done = client.post("/app/reset", data=USER | {"code": code, "password": "cambiada123"})
    assert done.url.path == "/app/login"
    assert client.post("/app/login", data=USER).status_code == 401

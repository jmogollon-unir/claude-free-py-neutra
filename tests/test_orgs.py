from test_auth import API, bearer, client, login  # noqa: F401

V1 = "/api/v1"


def auth(client, who):
    return bearer(login(client, f"{who}@example.com", "Demo1234!").json()["access_token"])


def invite(client, headers, email="nuevo@example.com", role="agent", org=1):
    return client.post(f"{V1}/organizations/{org}/invitations", headers=headers,
                       json={"email": email, "role": role})


def token_sent(client):
    return client.app.state.mailer.outbox[-1].body.split("token=")[1]


def accept(client, token, password="secreta123"):
    return client.post(f"{V1}/invitations/accept",
                       json={"token": token, "name": "Nuevo", "password": password})


def test_only_global_admin_manages_organizations(client):
    admin, manager = auth(client, "admin"), auth(client, "orgadmin")
    assert client.get(f"{V1}/organizations", headers=manager).status_code == 403
    assert client.post(f"{V1}/organizations", headers=manager, json={"name": "X"}).status_code == 403
    created = client.post(f"{V1}/organizations", headers=admin, json={"name": "Initech"})
    assert created.status_code == 201
    assert client.post(f"{V1}/organizations", headers=admin, json={"name": "Initech"}).status_code == 409
    assert len(client.get(f"{V1}/organizations", headers=admin).json()) == 3


def test_isolation_and_permissions(client):
    manager = auth(client, "orgadmin")
    assert client.get(f"{V1}/organizations/1/users", headers=manager).status_code == 200
    assert client.get(f"{V1}/organizations/2/users", headers=manager).status_code == 404
    assert invite(client, manager, org=2).status_code == 404
    assert invite(client, manager, role="admin").status_code == 422
    for who in ("agente", "cliente"):
        assert client.get(f"{V1}/organizations/1/users", headers=auth(client, who)).status_code == 403


def test_invitation_is_single_use(client):
    manager = auth(client, "orgadmin")
    assert invite(client, manager).status_code == 202
    old = token_sent(client)
    invite(client, manager)
    token = token_sent(client)
    assert accept(client, old).status_code == 400
    created = accept(client, token)
    assert created.json()["role"] == "agent" and created.json()["organization_id"] == 1
    assert accept(client, token).status_code == 400


def test_existing_account_needs_its_password(client):
    client.post(f"{API}/register", json={"email": "libre@example.com", "name": "L", "password": "secreta123"})
    invite(client, auth(client, "orgadmin"), "libre@example.com")
    token = token_sent(client)
    assert accept(client, token, "otra-clave-1").status_code == 401
    assert accept(client, token).json()["organization_id"] == 1


def test_role_change_deactivation_and_reactivation(client):
    manager, old = auth(client, "orgadmin"), auth(client, "cliente")
    user_id = client.get(f"{API}/me", headers=old).json()["id"]
    base = f"{V1}/organizations/1/users/{user_id}"
    assert client.patch(f"{base}/role", headers=manager, json={"role": "agent"}).json()["role"] == "agent"
    assert client.post(f"{base}/deactivate", headers=manager).json()["active"] is False
    assert login(client, "cliente@example.com", "Demo1234!").status_code == 403
    assert client.post(f"{base}/reactivate", headers=manager).status_code == 200
    assert client.get(f"{API}/me", headers=old).status_code == 401
    assert login(client, "cliente@example.com", "Demo1234!").status_code == 200
    me = client.get(f"{API}/me", headers=manager).json()["id"]
    assert client.post(f"{V1}/organizations/1/users/{me}/deactivate", headers=manager).status_code == 409


def test_deactivated_organization_blocks_users(client):
    admin, manager = auth(client, "admin"), auth(client, "orgadmin")
    invite(client, manager)
    client.post(f"{V1}/organizations/1/deactivate", headers=admin)
    assert client.get(f"{API}/me", headers=manager).status_code == 401
    assert login(client, "orgadmin@example.com", "Demo1234!").status_code == 403
    assert accept(client, token_sent(client)).status_code == 400


def test_web_list_invite_and_accept(client):
    client.post("/app/login", data={"email": "orgadmin@example.com", "password": "Demo1234!"})
    assert "cliente@example.com" in client.get("/app/users").text
    assert client.get("/app/users?org=2").status_code == 404
    sent = client.post("/app/users", data={"email": "web@example.com", "role": "client"})
    assert "Invitación enviada" in sent.text
    done = client.post(f"/app/invite?token={token_sent(client)}", data={"name": "W", "password": "secreta123"})
    assert done.url.path == "/app/login"

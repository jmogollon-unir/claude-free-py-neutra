import io
import json
import logging

from app.logs import JsonFormatter, logger
from test_auth import API, client, login  # noqa: F401
from test_orgs import accept, auth, invite, token_sent
from test_tickets import T

V1 = "/api/v1"


def audit(client, who="admin", **params):
    return client.get(f"{V1}/audit", headers=auth(client, who), params={"size": 100} | params).json()["items"]


def mail(client):
    return [(m.to, m.subject) for m in client.app.state.mailer.outbox]


def test_session_and_export_actions_are_audited(client):
    login(client, "cliente@example.com", "incorrecta")
    headers = auth(client, "cliente")
    client.get(f"{V1}/exports/tickets", headers=headers)
    client.post(f"{API}/logout", headers=headers)
    actions = {e["action"] for e in audit(client)}
    assert {"auth.login_failed", "auth.login", "export.tickets", "auth.logout"} <= actions


def test_ticket_changes_and_notifications(client):
    manager = auth(client, "orgadmin")
    client.patch(f"{T}/2/assignee", headers=manager, json={"assignee_id": 3})
    client.patch(f"{T}/2/status", headers=manager, json={"status": "waiting"})
    client.patch(f"{T}/2/status", headers=manager, json={"status": "waiting"})
    client.patch(f"{T}/2", headers=manager, json={"title": "Otro título"})
    assert [to for to, _ in mail(client)].count("agente@example.com") == 2
    assert [to for to, _ in mail(client)].count("cliente@example.com") == 1
    assert len(audit(client, action="ticket.status_changed")) == 1
    change = audit(client, action="ticket.update")[0]
    assert change["actor_email"] == "orgadmin@example.com" and change["data"]["title"]["to"] == "Otro título"
    mine = client.get(f"{V1}/notifications", headers=auth(client, "cliente")).json()
    assert len(mine) == 1 and "#2" in mine[0]["subject"]
    assert client.get(f"{V1}/notifications", headers=manager).json() == []


def test_invitation_and_role_change(client):
    manager = auth(client, "orgadmin")
    invite(client, manager)
    token = token_sent(client)
    new_id = accept(client, token).json()["id"]
    client.patch(f"{V1}/organizations/1/users/{new_id}/role", headers=manager, json={"role": "client"})
    change = audit(client, action="user.role_changed")[0]
    assert change["data"] == {"from": "agent", "to": "client"}
    everything = json.dumps(audit(client))
    assert token not in everything and "secreta123" not in everything


def test_audit_permissions_and_isolation(client):
    for who in ("agente", "cliente"):
        assert client.get(f"{V1}/audit", headers=auth(client, who)).status_code == 403
    auth(client, "orgadmin2")
    assert {e["organization_id"] for e in audit(client, "orgadmin")} == {1}


def test_structured_log_omits_query_string(client):
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    try:
        client.get("/app/invite?token=secreto")
    finally:
        logger.removeHandler(handler)
    entry = json.loads(stream.getvalue().splitlines()[-1])
    assert entry["path"] == "/app/invite" and entry["status"] == 200 and "secreto" not in stream.getvalue()


def test_web_audit(client):
    client.post("/app/login", data={"email": "admin@example.com", "password": "Demo1234!"})
    assert "auth.login" in client.get("/app/audit?action=&user_id=").text
    client.post("/app/login", data={"email": "cliente@example.com", "password": "Demo1234!"})
    assert client.get("/app/audit").status_code == 403

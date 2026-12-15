from test_auth import client  # noqa: F401
from test_orgs import auth

BIG = 10**20


def test_huge_ids_are_not_found(client):
    headers = auth(client, "admin")
    for url in (f"/api/v1/tickets/{BIG}", f"/api/v1/organizations/{BIG}"):
        assert client.get(url, headers=headers).status_code == 404
    client.post("/app/login", data={"email": "admin@example.com", "password": "Demo1234!"})
    for url in (f"/app/tickets/{BIG}/edit", f"/app/users?org={BIG}"):
        assert client.get(url).status_code == 404


def test_web_line_breaks_are_not_a_change(client):
    customer, admin = auth(client, "cliente"), auth(client, "admin")
    new = {"title": "t", "description": "uno\ndos", "category": "c"}
    ticket = client.post("/api/v1/tickets", headers=customer, json=new).json()
    client.post("/app/login", data={"email": "cliente@example.com", "password": "Demo1234!"})
    form = new | {"description": "uno\r\ndos", "tags": "", "priority": "medium"}
    client.post(f"/app/tickets/{ticket['id']}/edit", data=form)
    audit = client.get("/api/v1/audit?action=ticket.update", headers=admin).json()
    assert audit["total"] == 0

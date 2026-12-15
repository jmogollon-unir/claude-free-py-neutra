import pytest

from test_auth import client  # noqa: F401
from test_orgs import auth

T = "/api/v1/tickets"
NEW = {"title": "Teclado roto", "description": "No escribe", "category": "Hardware", "tags": ["USB", "usb"]}


def ids(client, who="agente", **params):
    response = client.get(T, headers=auth(client, who), params=params)
    assert response.status_code == 200, response.text
    return [t["id"] for t in response.json()["items"]]


def test_visibility(client):
    assert ids(client, "admin", sort="id", dir="asc") == [1, 2, 3, 4]
    assert ids(client, sort="id", dir="asc") == [1, 2, 3]
    assert ids(client, "cliente", sort="id", dir="asc") == [1, 2]
    assert client.get(f"{T}/3", headers=auth(client, "cliente")).status_code == 404
    assert client.get(f"{T}/4", headers=auth(client, "agente")).status_code == 404
    assert client.get(T).status_code == 401


@pytest.mark.parametrize("params, expected", [
    ({"q": "SESIÓN"}, [2]), ({"q": "%"}, []), ({"status": "open"}, [1]),
    ({"priority": "low", "category": "software"}, [3]), ({"tag": "red"}, [1]),
    ({"assignee_id": 3, "status": "resolved"}, [3]),
    ({"created_from": "2026-11-15", "created_to": "2026-11-15"}, [2]),
    ({"sort": "priority", "dir": "desc"}, [2, 1, 3]),
        ({"sort": "status", "dir": "desc"}, [3, 2, 1]),
    ({"sort": "title", "dir": "asc", "size": 1, "page": 2}, [2]),
])
def test_search_filters_and_sort(client, params, expected):
    assert ids(client, **params) == expected


def test_invalid_query_and_every_sort_field(client):
    headers = auth(client, "agente")
    for bad in ({"sort": "password_hash"}, {"sort": "id;drop"}, {"dir": "up"}, {"size": 1000}):
        assert client.get(T, headers=headers, params=bad).status_code == 422
    for field in ("id", "organization_id", "title", "description", "priority", "status", "category",
                  "tags", "creator_id", "assignee_id", "created_at", "updated_at"):
        assert len(client.get(T, headers=headers, params={"sort": field}).json()["items"]) == 3


def test_lifecycle(client):
    customer, agent, manager = (auth(client, w) for w in ("cliente", "agente", "orgadmin"))
    created = client.post(T, headers=customer, json=NEW).json()
    assert created["tags"] == ["usb"] and created["status"] == "open"
    url = f"{T}/{created['id']}"
    updated = client.patch(url, headers=customer, json={"title": "Nuevo", "tags": ["usb", "pc"]}).json()
    assert updated["title"] == "Nuevo" and updated["tags"] == ["pc", "usb"]
    assert client.patch(f"{url}/status", headers=customer, json={"status": "closed"}).status_code == 403
    assert client.patch(f"{url}/assignee", headers=agent, json={"assignee_id": 5}).status_code == 422
    assert client.patch(f"{url}/assignee", headers=agent, json={"assignee_id": 3}).json()["assignee_id"] == 3
    assert client.patch(f"{url}/status", headers=agent, json={"status": "closed"}).status_code == 200
    assert client.patch(url, headers=customer, json={"title": "X"}).status_code == 409
    assert client.delete(url, headers=agent).status_code == 403
    assert client.delete(url, headers=manager).status_code == 204
    assert client.get(url, headers=manager).status_code == 404
    assert client.post(T, headers=customer, json=NEW | {"organization_id": 2}).status_code == 403


def test_stats(client):
    stats = client.get(f"{T}/stats/by-status", headers=auth(client, "agente")).json()
    assert stats == {"open": 1, "in_progress": 1, "waiting": 0, "resolved": 1, "closed": 0}


def test_web(client):
    client.post("/app/login", data={"email": "agente@example.com", "password": "Demo1234!"})
    listing = client.get("/app/tickets?q=impresora&status=&sort=id&dir=asc")
    assert "Impresora" in listing.text and "antivirus" not in listing.text
    form = {"title": "Desde web", "description": "d", "category": "c", "tags": "a, b", "priority": "low"}
    assert client.post("/app/tickets/new", data=form).url.path == "/app/tickets"
    assert client.get("/app/tickets/1/edit").status_code == 200
    saved = client.post("/app/tickets/1/edit", data=form | {"status": "waiting", "assignee_id": ""})
    assert "En espera" in saved.text
    assert client.get("/app/tickets/4/edit").status_code == 404

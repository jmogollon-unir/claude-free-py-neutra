import csv
import io
import zipfile

from pypdf import PdfReader

from test_auth import client  # noqa: F401
from test_orgs import auth
from test_tickets import NEW, T

EXPORT, REPORT = "/api/v1/exports/tickets", "/api/v1/reports/monthly"


def get(client, who, url=EXPORT, **params):
    return client.get(url, headers=auth(client, who), params=params)


def rows(content):
    return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))


def pdf_text(content):
    return "".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages)


def test_csv_respects_filters_and_visibility(client):
    assert [r["id"] for r in rows(get(client, "cliente", sort="id", dir="asc", size=1).content)] == ["1", "2"]
    assert [r["id"] for r in rows(get(client, "agente", status="open").content)] == ["1"]
    assert [r["id"] for r in rows(get(client, "orgadmin2").content)] == ["4"]
    assert client.get(EXPORT).status_code == 401


def test_csv_neutralizes_formulas(client):
    client.post(T, headers=auth(client, "cliente"), json=NEW | {"title": "=1+1"})
    assert "'=1+1" in [r["title"] for r in rows(get(client, "cliente").content)]


def test_pdf_and_zip(client):
    client.post(T, headers=auth(client, "cliente"), json=NEW | {"title": "<b>Menú & más"})
    pdf = get(client, "cliente", format="pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    assert "<b>Menú & más" in pdf_text(pdf.content) and "VPN" not in pdf_text(pdf.content)
    packed = get(client, "agente", format="zip", filename="Mis tickets")
    assert 'filename="Mis tickets.zip"' in packed.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(packed.content)) as archive:
        assert archive.namelist() == ["Mis tickets.csv", "Mis tickets.pdf"]


def test_rejects_bad_parameters(client):
    for bad in ({"filename": "../x"}, {"filename": 'a"b'}, {"filename": ""}, {"format": "exe"}):
        assert get(client, "agente", **bad).status_code == 422
    assert get(client, "agente", REPORT, month="2026-13").status_code == 422


def test_monthly_report(client):
    november = get(client, "agente", REPORT, month="2026-11").json()
    assert {r["agent"]: (r["opened"], r["closed"]) for r in november} == {
        "Andrés Agente": (1, 0), "Sin asignar": (1, 0)}
    headers = auth(client, "agente")
    closed = client.patch(f"{T}/1/status", headers=headers, json={"status": "closed"}).json()
    month = closed["closed_at"][:7]
    report = get(client, "agente", REPORT, month=month).json()
    assert sum(r["closed"] for r in report) == 1
    exported = get(client, "agente", f"{REPORT}/export", month=month, format="pdf")
    assert "Andrés Agente" in pdf_text(exported.content)
    client.patch(f"{T}/1/status", headers=headers, json={"status": "open"})
    assert sum(r["closed"] for r in get(client, "agente", REPORT, month=month).json()) == 0
    assert get(client, "cliente", REPORT, month=month).status_code == 403
    assert get(client, "orgadmin2", REPORT, month="2026-11").json() == []


def test_web_export(client):
    client.post("/app/login", data={"email": "agente@example.com", "password": "Demo1234!"})
    assert "Informe mensual" in client.get("/app/export").text
    done = client.get("/app/export/tickets?q=&status=&format=zip&filename=salida")
    assert done.headers["content-type"] == "application/zip"
    assert client.get("/app/export/report?month=2026-11&format=csv&filename=r").status_code == 200
    assert client.get("/app/export/tickets?filename=..").status_code == 422

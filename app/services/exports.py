import csv
import io
import zipfile
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table

from app.models import Ticket

MEDIA_TYPES = {"csv": "text/csv; charset=utf-8", "pdf": "application/pdf", "zip": "application/zip"}
LABELS = {"open": "Abierto", "in_progress": "En progreso", "waiting": "En espera", "resolved": "Resuelto",
          "closed": "Cerrado", "low": "Baja", "medium": "Media", "high": "Alta", "urgent": "Urgente"}
TICKET_COLUMNS = ["id", "organization_id", "title", "description", "status", "priority", "category",
                  "tags", "creator_id", "assignee_id", "created_at", "updated_at", "closed_at"]


def _safe(value) -> str:
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def to_csv(header: list, rows: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows([_safe(value) for value in row] for row in rows)
    return buffer.getvalue().encode("utf-8-sig")


def to_pdf(title: str, header: list, rows: list[list], widths: list[int]) -> bytes:
    styles = getSampleStyleSheet()
    cells = [[Paragraph(escape(str(value)), styles["BodyText"]) for value in row] for row in [header, *rows]]
    table = Table(cells, colWidths=widths, repeatRows=1)
    table.setStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)])
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, title=title)
    document.build([Paragraph(escape(title), styles["Title"]),
                    Paragraph(f"Registros: {len(rows)}", styles["BodyText"]), table])
    return buffer.getvalue()


def _package(kind: str, name: str, make_csv, make_pdf) -> bytes:
    if kind == "csv":
        return make_csv()
    if kind == "pdf":
        return make_pdf()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f"{name}.csv", make_csv())
        archive.writestr(f"{name}.pdf", make_pdf())
    return buffer.getvalue()


def export_tickets(tickets: list[Ticket], kind: str, name: str) -> bytes:
    def make_csv():
        rows = [[", ".join(t.tags) if c == "tags" else getattr(t, c) for c in TICKET_COLUMNS] for t in tickets]
        return to_csv(TICKET_COLUMNS, rows)

    def make_pdf():
        rows = [[t.title, LABELS[t.status], LABELS[t.priority], t.created_at.strftime("%d/%m/%Y")]
                for t in tickets]
        return to_pdf("Resumen de tickets", ["Título", "Estado", "Prioridad", "Fecha"], rows, [235, 80, 70, 70])

    return _package(kind, name, make_csv, make_pdf)


def export_report(report: list[dict], month: str, kind: str, name: str) -> bytes:
    header = ["Id de agente", "Agente", "Abiertos", "Cerrados"]
    rows = [[r["agent_id"] or "", r["agent"], r["opened"], r["closed"]] for r in report]
    return _package(kind, name, lambda: to_csv(header, rows),
                    lambda: to_pdf(f"Informe mensual {month}", header, rows, [80, 215, 80, 80]))

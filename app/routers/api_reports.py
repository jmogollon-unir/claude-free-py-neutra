from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.deps import Tickets
from app.routers.api_orgs import Actor
from app.schemas import AgentRow, ExportQuery, ReportExportQuery, ReportQuery
from app.services.exports import MEDIA_TYPES, export_report, export_tickets

router = APIRouter(prefix="/api/v1", tags=["reports"])


def download(content: bytes, kind: str, name: str) -> Response:
    # `name` ya está validado por el esquema, así que es seguro en la cabecera.
    headers = {"Content-Disposition": f'attachment; filename="{name}.{kind}"', "Cache-Control": "no-store"}
    return Response(content, media_type=MEDIA_TYPES[kind], headers=headers)


@router.get("/exports/tickets")
async def tickets_export(query: Annotated[ExportQuery, Query()], actor: Actor, tickets: Tickets):
    content = export_tickets(tickets.export(actor, query), query.format, query.filename)
    tickets.log_export(actor, "tickets", query.model_dump(mode="json", exclude_none=True, exclude={"page", "size"}))
    return download(content, query.format, query.filename)


@router.get("/reports/monthly", response_model=list[AgentRow])
async def monthly(query: Annotated[ReportQuery, Query()], actor: Actor, tickets: Tickets):
    return tickets.monthly_report(actor, query.month)


@router.get("/reports/monthly/export")
async def monthly_export(query: Annotated[ReportExportQuery, Query()], actor: Actor, tickets: Tickets):
    report = tickets.monthly_report(actor, query.month)
    content = export_report(report, query.month, query.format, query.filename)
    tickets.log_export(actor, "report", query.model_dump())
    return download(content, query.format, query.filename)

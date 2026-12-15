from typing import get_args

from fastapi import APIRouter, Request
from pydantic import ValidationError

from app.deps import Service, Tickets
from app.models import Role
from app.routers.api_reports import download
from app.routers.web_auth import redirect
from app.routers.web_tickets import current, page
from app.schemas import ExportQuery, ReportExportQuery, SortField, TicketQuery
from app.services.auth import AppError
from app.services.exports import export_report, export_tickets

router = APIRouter(prefix="/app/export", include_in_schema=False)


def form(request: Request, actor, error: str = "", status: int = 200):
    return page(request, "export.html", status, title="Exportar", error=error,
                params=dict(request.query_params), query=TicketQuery(), sorts=get_args(SortField),
                report=actor.role != Role.CLIENT)


@router.get("")
async def show(request: Request, auth: Service):
    if not (actor := current(request, auth)):
        return redirect("login")
    return form(request, actor)


@router.get("/{kind}")
async def export(request: Request, kind: str, auth: Service, tickets: Tickets):
    if not (actor := current(request, auth)):
        return redirect("login")
    params = {k: v for k, v in request.query_params.items() if v}
    try:
        if kind == "report":
            query = ReportExportQuery.model_validate(params)
            content = export_report(tickets.monthly_report(actor, query.month), query.month,
                                    query.format, query.filename)
        else:
            query = ExportQuery.model_validate(params)
            content = export_tickets(tickets.export(actor, query), query.format, query.filename)
    except ValidationError:
        return form(request, actor, "Revisa el nombre del archivo, el mes y los filtros.", 422)
    except AppError as exc:
        return form(request, actor, str(exc), exc.status)
    tickets.log_export(actor, "report" if kind == "report" else "tickets",
                       query.model_dump(mode="json", exclude_none=True, exclude={"page", "size"}))
    return download(content, query.format, query.filename)

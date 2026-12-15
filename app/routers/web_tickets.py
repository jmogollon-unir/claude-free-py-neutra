from typing import get_args
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from pydantic import ValidationError

from app.deps import Orgs, Service, Tickets
from app.models import Priority, Role, Status
from app.routers.web_auth import COOKIE, redirect, templates
from app.schemas import AssignIn, SortField, StatusIn, TicketIn, TicketQuery, TicketUpdate
from app.services.auth import AppError

router = APIRouter(prefix="/app/tickets", include_in_schema=False)
LABELS = {"open": "Abierto", "in_progress": "En progreso", "waiting": "En espera", "resolved": "Resuelto",
          "closed": "Cerrado", "low": "Baja", "medium": "Media", "high": "Alta", "urgent": "Urgente"}


def page(request: Request, name: str, status: int = 200, **context):
    context |= {"labels": LABELS, "statuses": list(Status), "priorities": list(Priority)}
    return templates.TemplateResponse(request, name, context, status_code=status)


def current(request: Request, auth):
    try:
        return auth.user_for_token(request.cookies.get(COOKIE))
    except AppError:
        return None


@router.get("")
async def listing(request: Request, auth: Service, tickets: Tickets):
    if not (actor := current(request, auth)):
        return redirect("login")
    params = {k: v for k, v in request.query_params.items() if v}
    query, items, total, error, status = TicketQuery(), [], 0, "", 200
    try:
        query = TicketQuery.model_validate(params)
        items, total = tickets.search(actor, query)
    except ValidationError:
        error, status = "Algún filtro no es válido.", 422
    except AppError as exc:
        error, status = str(exc), exc.status

    def link(number: int) -> str:
        return "/app/tickets?" + urlencode(params | {"page": number})

    return page(request, "tickets.html", status, title="Tickets", items=items, total=total, error=error,
                params=params, query=query, sorts=get_args(SortField),
                previous=link(query.page - 1) if query.page > 1 else None,
                following=link(query.page + 1) if query.page * query.size < total else None)


@router.api_route("/new", methods=["GET", "POST"])
@router.api_route("/{ticket_id}/edit", methods=["GET", "POST"])
async def edit(request: Request, auth: Service, tickets: Tickets, orgs: Orgs, ticket_id: int | None = None):
    if not (actor := current(request, auth)):
        return redirect("login")
    error, status, ticket, values = "", 200, None, {}
    try:
        tickets.scope(actor)
        if ticket_id is not None:
            ticket = tickets.get(actor, ticket_id)
        if request.method == "POST":
            # El navegador envía CRLF; la API y la base de datos usan LF.
            values = {k: v.replace("\r\n", "\n") for k, v in (await request.form()).items()}
            raw = values | {"tags": [t for t in values.get("tags", "").split(",") if t.strip()],
                            "organization_id": values.get("organization_id") or None}
            if ticket is None:
                tickets.create(actor, TicketIn.model_validate(raw))
            else:
                # Se valida todo antes de guardar nada.
                data = TicketUpdate.model_validate(raw)
                new_status = StatusIn.model_validate(values).status if "status" in values else None
                assignee = (AssignIn(assignee_id=values["assignee_id"] or None)
                            if "assignee_id" in values else None)
                tickets.update(actor, ticket_id, data)
                if new_status and new_status != ticket.status:
                    tickets.change_status(actor, ticket_id, new_status)
                if assignee and assignee.assignee_id != ticket.assignee_id:
                    tickets.assign(actor, ticket_id, assignee.assignee_id)
            return redirect("tickets")
    except ValidationError:
        error, status = "Completa título, descripción y categoría dentro de los límites.", 422
    except AppError as exc:
        error, status = str(exc), exc.status
    if not values and ticket:
        values = {n: getattr(ticket, n) for n in ("title", "description", "category", "priority", "status")}
        values |= {"tags": ", ".join(ticket.tags), "assignee_id": ticket.assignee_id}
    organizations = orgs.organizations(actor) if actor.role == Role.ADMIN and not ticket_id else []
    staff = actor.role != Role.CLIENT and ticket is not None
    return page(request, "ticket_form.html", status, title="Editar ticket" if ticket_id else "Nuevo ticket",
                values=values, error=error, staff=staff, organizations=organizations,
                agents=tickets.assignees(ticket.organization_id) if staff else [],
                show_form=status not in (403, 404))

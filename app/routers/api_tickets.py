from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import Tickets
from app.models import Status
from app.routers.api_orgs import Actor
from app.schemas import AssignIn, StatusIn, TicketIn, TicketOut, TicketPage, TicketQuery, TicketUpdate

router = APIRouter(prefix="/api/v1/tickets", tags=["tickets"])


@router.post("", status_code=201, response_model=TicketOut)
async def create(data: TicketIn, actor: Actor, tickets: Tickets):
    return tickets.create(actor, data)


@router.get("", response_model=TicketPage)
async def search(query: Annotated[TicketQuery, Query()], actor: Actor, tickets: Tickets):
    items, total = tickets.search(actor, query)
    return {"items": items, "total": total, "page": query.page, "size": query.size}


@router.get("/stats/by-status", response_model=dict[Status, int])
async def stats(actor: Actor, tickets: Tickets):
    return tickets.stats(actor)


@router.get("/{ticket_id}", response_model=TicketOut)
async def get(ticket_id: int, actor: Actor, tickets: Tickets):
    return tickets.get(actor, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketOut)
async def update(ticket_id: int, data: TicketUpdate, actor: Actor, tickets: Tickets):
    return tickets.update(actor, ticket_id, data)


@router.patch("/{ticket_id}/status", response_model=TicketOut)
async def change_status(ticket_id: int, data: StatusIn, actor: Actor, tickets: Tickets):
    return tickets.change_status(actor, ticket_id, data.status)


@router.patch("/{ticket_id}/assignee", response_model=TicketOut)
async def assign(ticket_id: int, data: AssignIn, actor: Actor, tickets: Tickets):
    return tickets.assign(actor, ticket_id, data.assignee_id)


@router.delete("/{ticket_id}", status_code=204)
async def delete(ticket_id: int, actor: Actor, tickets: Tickets):
    tickets.delete(actor, ticket_id)

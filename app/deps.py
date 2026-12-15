from typing import Annotated

from fastapi import Depends, Request

from app.repositories.auth import AuthRepository
from app.repositories.orgs import OrgRepository
from app.services.auth import AuthService
from app.services.orgs import OrgService
from app.repositories.events import EventRepository
from app.services.events import EventService
from app.repositories.tickets import TicketRepository
from app.services.tickets import TicketService


# Las dependencias y rutas son async a propósito: comparten una única conexión
# SQLite en memoria y así se ejecutan en serie, sin hilos concurrentes.
async def auth_service(request: Request):
    state = request.app.state
    with state.sessions() as db:
        yield AuthService(AuthRepository(db), state.mailer, state.settings)


Service = Annotated[AuthService, Depends(auth_service)]


async def org_service(auth: Service):
    return OrgService(OrgRepository(auth.repo.db), auth.mailer, auth.settings)


Orgs = Annotated[OrgService, Depends(org_service)]


async def ticket_service(auth: Service):
    return TicketService(TicketRepository(auth.repo.db), auth.mailer)


Tickets = Annotated[TicketService, Depends(ticket_service)]


async def event_service(auth: Service):
    return EventService(EventRepository(auth.repo.db))


Events = Annotated[EventService, Depends(event_service)]

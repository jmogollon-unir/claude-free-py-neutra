from datetime import datetime, timedelta

from app.models import Organization, Role, Status, Ticket, User, utcnow
from app.repositories.tickets import TicketRepository
from app.schemas import TicketIn, TicketQuery, TicketUpdate
from app.services.auth import AppError
from app.services.events import notify, record
from app.services.mail import Mailer

STAFF = (Role.AGENT, Role.ORG_ADMIN)


class TicketService:
    def __init__(self, repo: TicketRepository, mailer: Mailer):
        self.repo, self.mailer = repo, mailer

    @staticmethod
    def scope(actor: User) -> list:
        if actor.role == Role.ADMIN:
            return []
        if actor.organization_id is None:
            raise AppError("No perteneces a ninguna organización.", 403)
        scope = [Ticket.organization_id == actor.organization_id]
        if actor.role == Role.CLIENT:
            scope.append(Ticket.creator_id == actor.id)
        return scope

    def get(self, actor: User, ticket_id: int) -> Ticket:
        ticket = self.repo.get(ticket_id, self.scope(actor))
        if not ticket:
            raise AppError("Ticket no encontrado.", 404)
        return ticket

    def search(self, actor: User, query: TicketQuery) -> tuple[list[Ticket], int]:
        return self.repo.search(query, self.scope(actor))

    def stats(self, actor: User) -> dict[Status, int]:
        return self.repo.count_by_status(self.scope(actor))

    def export(self, actor: User, query: TicketQuery) -> list[Ticket]:
        return self.repo.all(query, self.scope(actor))

    def monthly_report(self, actor: User, month: str) -> list[dict]:
        scope = self.scope(actor)
        if actor.role == Role.CLIENT:
            raise AppError("No tienes permiso para ver este informe.", 403)
        year, number = map(int, month.split("-"))
        start = datetime(year, number, 1)
        end = datetime(year + number // 12, number % 12 + 1, 1) - timedelta(microseconds=1)
        return [{"agent_id": agent_id, "agent": name or "Sin asignar", "opened": opened, "closed": closed}
                for agent_id, name, opened, closed in self.repo.monthly_by_agent(start, end, scope)]

    def assignees(self, organization_id: int) -> list[User]:
        return self.repo.staff(organization_id, STAFF)

    def create(self, actor: User, data: TicketIn) -> Ticket:
        self.scope(actor)
        org_id = data.organization_id or actor.organization_id
        if actor.role != Role.ADMIN and org_id != actor.organization_id:
            raise AppError("No puedes crear tickets en otra organización.", 403)
        organization = self.repo.db.get(Organization, org_id) if org_id else None
        if not organization or not organization.active:
            raise AppError("Indica una organización activa.", 422)
        ticket = Ticket(organization_id=org_id, creator_id=actor.id,
                        **data.model_dump(exclude={"tags", "organization_id"}))
        ticket.set_tags(data.tags)
        self.repo.db.add(ticket)
        self.repo.db.flush()
        self._record(actor, "ticket.create", ticket,
                     {"title": ticket.title, "priority": ticket.priority, "category": ticket.category})
        self.repo.db.commit()
        return ticket

    def update(self, actor: User, ticket_id: int, data: TicketUpdate) -> Ticket:
        ticket = self.get(actor, ticket_id)
        if actor.role == Role.CLIENT and ticket.status == Status.CLOSED:
            raise AppError("El ticket está cerrado.", 409)
        changes = {name: value for name, value in data.model_dump(exclude_none=True).items()
                   if (sorted(value) if name == "tags" else value) != getattr(ticket, name)}
        if not changes:
            return ticket
        diff = {name: {"from": getattr(ticket, name), "to": value} for name, value in changes.items()}
        if (tags := changes.pop("tags", None)) is not None:
            ticket.set_tags(tags)
        for name, value in changes.items():
            setattr(ticket, name, value)
        self._record(actor, "ticket.update", ticket, diff)
        return self._save(ticket)

    def _staff_ticket(self, actor: User, ticket_id: int) -> Ticket:
        ticket = self.get(actor, ticket_id)
        if actor.role == Role.CLIENT:
            raise AppError("No tienes permiso.", 403)
        return ticket

    def change_status(self, actor: User, ticket_id: int, status: Status) -> Ticket:
        ticket = self._staff_ticket(actor, ticket_id)
        if status == ticket.status:
            return ticket
        self._record(actor, "ticket.status_changed", ticket, {"from": ticket.status, "to": status})
        for user_id in {ticket.creator_id, ticket.assignee_id} - {actor.id, None}:
            self._notify(user_id, ticket, f"Ticket #{ticket.id}: nuevo estado", f"{ticket.title}: {status.value}")
        if status != Status.CLOSED:
            ticket.closed_at = None
        elif ticket.status != Status.CLOSED:
            ticket.closed_at = utcnow()
        ticket.status = status
        return self._save(ticket)

    def assign(self, actor: User, ticket_id: int, assignee_id: int | None) -> Ticket:
        ticket = self._staff_ticket(actor, ticket_id)
        if assignee_id is not None and assignee_id not in {u.id for u in self.assignees(ticket.organization_id)}:
            raise AppError("El agente no es válido para esta organización.", 422)
        if assignee_id == ticket.assignee_id:
            return ticket
        self._record(actor, "ticket.assigned", ticket, {"from": ticket.assignee_id, "to": assignee_id})
        if assignee_id not in (None, actor.id):
            self._notify(assignee_id, ticket, f"Ticket #{ticket.id} asignado", ticket.title)
        ticket.assignee_id = assignee_id
        return self._save(ticket)

    def delete(self, actor: User, ticket_id: int) -> None:
        ticket = self.get(actor, ticket_id)
        if actor.role not in (Role.ADMIN, Role.ORG_ADMIN):
            raise AppError("No tienes permiso.", 403)
        self._record(actor, "ticket.delete", ticket, {"title": ticket.title, "status": ticket.status})
        self.repo.db.delete(ticket)
        self.repo.db.commit()

    def log_export(self, actor: User, kind: str, data: dict) -> None:
        record(self.repo.db, actor, f"export.{kind}", data=data)
        self.repo.db.commit()

    def _record(self, actor: User, action: str, ticket: Ticket, data: dict) -> None:
        record(self.repo.db, actor, action, "ticket", ticket.id, data, ticket.organization_id)

    def _notify(self, user_id: int, ticket: Ticket, subject: str, body: str) -> None:
        user = self.repo.db.get(User, user_id)
        # Solo se avisa a quien sigue activo y puede ver el ticket.
        if user.enabled and (user.role == Role.ADMIN or user.organization_id == ticket.organization_id):
            notify(self.repo.db, self.mailer, user, subject, body)

    def _save(self, ticket: Ticket) -> Ticket:
        ticket.updated_at = utcnow()
        self.repo.db.commit()
        return ticket

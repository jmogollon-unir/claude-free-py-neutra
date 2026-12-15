from datetime import datetime, time, timedelta

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.models import Priority, Status, Ticket, TicketTag, User
from app.schemas import TicketQuery

# Lista cerrada de expresiones: el texto del cliente nunca llega al SQL.
SORTABLE = {name: getattr(Ticket, name) for name in (
    "id", "organization_id", "title", "description", "category", "creator_id",
    "assignee_id", "created_at", "updated_at", "closed_at")}
SORTABLE["priority"] = case(*((Ticket.priority == p, i) for i, p in enumerate(Priority)))
SORTABLE["status"] = case(*((Ticket.status == s, i) for i, s in enumerate(Status)))
SORTABLE["tags"] = select(func.min(TicketTag.name)).where(TicketTag.ticket_id == Ticket.id).scalar_subquery()


class TicketRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, ticket_id: int, scope: list) -> Ticket | None:
        return self.db.scalar(select(Ticket).where(Ticket.id == ticket_id, *scope))

    def search(self, query: TicketQuery, scope: list) -> tuple[list[Ticket], int]:
        where = self._filters(query, scope)
        items = self.db.scalars(self._select(query, where).offset((query.page - 1) * query.size).limit(query.size))
        return list(items), self.db.scalar(select(func.count()).select_from(Ticket).where(*where))

    def all(self, query: TicketQuery, scope: list) -> list[Ticket]:
        return list(self.db.scalars(self._select(query, self._filters(query, scope))))

    @staticmethod
    def _select(query: TicketQuery, where: list):
        column = SORTABLE[query.sort]
        order = column.asc() if query.dir == "asc" else column.desc()
        return select(Ticket).where(*where).order_by(order, Ticket.id)

    def _filters(self, query: TicketQuery, scope: list) -> list:
        where = list(scope)
        if query.q:
            text = query.q.casefold()
            where.append(or_(*(func.casefold(column).contains(text, autoescape=True)
                               for column in (Ticket.title, Ticket.description))))
        for name in ("status", "priority", "category", "assignee_id"):
            if (value := getattr(query, name)) is not None:
                where.append(getattr(Ticket, name) == value)
        if query.tag:
            where.append(Ticket.tag_rows.any(TicketTag.name == query.tag))
        if query.created_from:
            where.append(Ticket.created_at >= datetime.combine(query.created_from, time.min))
        if query.created_to and query.created_to < query.created_to.max:
            where.append(Ticket.created_at < datetime.combine(query.created_to + timedelta(days=1), time.min))
        return where

    def count_by_status(self, scope: list) -> dict[Status, int]:
        rows = self.db.execute(select(Ticket.status, func.count()).where(*scope).group_by(Ticket.status))
        return {status: 0 for status in Status} | dict(rows.all())

    def staff(self, organization_id: int, roles: tuple) -> list[User]:
        return list(self.db.scalars(select(User).where(
            User.organization_id == organization_id, User.role.in_(roles), User.active)))

    def monthly_by_agent(self, start: datetime, end: datetime, scope: list) -> list[tuple]:
        opened = Ticket.created_at.between(start, end)
        closed = Ticket.closed_at.between(start, end)
        return self.db.execute(
            select(Ticket.assignee_id, User.name,
                   func.count().filter(opened), func.count().filter(closed))
            .outerjoin(User, User.id == Ticket.assignee_id)
            .where(*scope, or_(opened, closed))
            .group_by(Ticket.assignee_id, User.name)
            .order_by(User.name, Ticket.assignee_id)).all()

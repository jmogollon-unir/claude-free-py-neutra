from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import AuditEntry, Notification
from app.schemas import AuditQuery, PageQuery


class EventRepository:
    def __init__(self, db: Session):
        self.db = db

    def audit(self, query: AuditQuery, organization_id: int | None) -> tuple[list[AuditEntry], int]:
        where = []
        if organization_id is not None:
            where.append(AuditEntry.organization_id == organization_id)
        if query.action:
            where.append(AuditEntry.action == query.action)
        if query.user_id:
            where.append(AuditEntry.actor_id == query.user_id)
        items = self.db.scalars(
            select(AuditEntry).where(*where).options(selectinload(AuditEntry.actor))
            .order_by(AuditEntry.id.desc()).offset((query.page - 1) * query.size).limit(query.size))
        return list(items), self.db.scalar(select(func.count()).select_from(AuditEntry).where(*where))

    def notifications(self, user_id: int, query: PageQuery) -> list[Notification]:
        return list(self.db.scalars(
            select(Notification).where(Notification.user_id == user_id).order_by(Notification.id.desc())
            .offset((query.page - 1) * query.size).limit(query.size)))

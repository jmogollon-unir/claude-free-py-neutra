from sqlalchemy import event
from sqlalchemy.orm import Session

from app.logs import logger
from app.models import AuditEntry, Notification, Role, User
from app.repositories.events import EventRepository
from app.schemas import AuditQuery, PageQuery
from app.services.mail import Mailer, Message


def record(db: Session, actor: User | None, action: str, entity: str | None = None,
           entity_id: int | None = None, data: dict | None = None, organization_id: int | None = None) -> None:
    """Añade la entrada a la transacción en curso: se guarda junto con el cambio o no se guarda."""
    if organization_id is None and actor:
        organization_id = actor.organization_id
    fields = {"action": action, "actor_id": actor.id if actor else None, "entity": entity, "entity_id": entity_id}
    db.add(AuditEntry(**fields, organization_id=organization_id, data=data or {}))
    db.info.setdefault("logs", []).append(fields)


def notify(db: Session, mailer: Mailer | None, user: User, subject: str, body: str) -> None:
    db.add(Notification(user_id=user.id, subject=subject[:200], body=body[:500]))
    if mailer:
        db.info.setdefault("mail", []).append((mailer, Message(user.email, subject, body)))


@event.listens_for(Session, "after_commit")
def _after_commit(db: Session) -> None:
    for fields in db.info.pop("logs", []):
        logger.info("audit", extra={"fields": fields})
    for mailer, message in db.info.pop("mail", []):
        try:
            mailer.send(message)
        except Exception:
            # El cambio ya está guardado: un fallo de correo no debe convertirlo en error.
            logger.exception("mail_failed", extra={"fields": {"subject": message.subject}})


@event.listens_for(Session, "after_rollback")
def _after_rollback(db: Session) -> None:
    db.info.clear()


class EventService:
    def __init__(self, repo: EventRepository):
        self.repo = repo

    def audit(self, actor: User, query: AuditQuery):
        from app.services.auth import AppError  # evita una importación circular

        if actor.role not in (Role.ADMIN, Role.ORG_ADMIN):
            raise AppError("No tienes permiso.", 403)
        return self.repo.audit(query, None if actor.role == Role.ADMIN else actor.organization_id)

    def notifications(self, actor: User, query: PageQuery):
        return self.repo.notifications(actor.id, query)

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Role(StrEnum):
    ADMIN = "admin"
    ORG_ADMIN = "org_admin"
    AGENT = "agent"
    CLIENT = "client"


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    active: Mapped[bool] = mapped_column(default=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str]
    role: Mapped[Role] = mapped_column(default=Role.CLIENT)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"))
    active: Mapped[bool] = mapped_column(default=True)
    organization: Mapped[Organization | None] = relationship()

    @property
    def enabled(self) -> bool:
        return self.active and (self.organization is None or self.organization.active)


class Secret(Base):
    """Token de sesión ("session") o código de recuperación ("reset"), guardado como hash."""

    __tablename__ = "secrets"
    digest: Mapped[str] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[float]


class Invitation(Base):
    __tablename__ = "invitations"
    digest: Mapped[str] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    role: Mapped[Role]
    expires_at: Mapped[float]


class Status(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class TicketTag(Base):
    __tablename__ = "ticket_tags"
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(30), primary_key=True)


class Ticket(Base):
    __tablename__ = "tickets"
    # AUTOINCREMENT: el id de un ticket eliminado no se reutiliza.
    __table_args__ = {"sqlite_autoincrement": True}
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(String(5000))
    priority: Mapped[Priority] = mapped_column(default=Priority.MEDIUM)
    status: Mapped[Status] = mapped_column(default=Status.OPEN)
    category: Mapped[str] = mapped_column(String(50))
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)
    closed_at: Mapped[datetime | None]
    tag_rows: Mapped[list[TicketTag]] = relationship(cascade="all, delete-orphan", lazy="selectin")

    @property
    def tags(self) -> list[str]:
        return sorted(row.name for row in self.tag_rows)

    def set_tags(self, names: list[str]) -> None:
        current = {row.name: row for row in self.tag_rows}
        self.tag_rows = [current.get(n) or TicketTag(name=n) for n in names]


class AuditEntry(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    organization_id: Mapped[int | None] = mapped_column(index=True)
    action: Mapped[str] = mapped_column(String(50), index=True)
    entity: Mapped[str | None] = mapped_column(String(20))
    entity_id: Mapped[int | None]
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    actor: Mapped[User | None] = relationship()

    @property
    def actor_email(self) -> str | None:
        return self.actor.email if self.actor else None


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500))

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, AfterValidator, EmailStr, Field, StringConstraints

from app.models import Priority, Role, Status

Password = Annotated[str, Field(min_length=8, max_length=128)]


class RegisterIn(BaseModel):
    email: EmailStr
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    password: Password


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ResetRequestIn(BaseModel):
    email: EmailStr


class ResetIn(ResetRequestIn):
    code: str = Field(max_length=64)
    password: Password


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    role: Role
    organization_id: int | None
    active: bool


OrgRole = Literal[Role.ORG_ADMIN, Role.AGENT, Role.CLIENT]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class OrganizationIn(BaseModel):
    name: Name


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    active: bool


class InviteIn(BaseModel):
    email: EmailStr
    role: OrgRole


class RoleIn(BaseModel):
    role: OrgRole


class AcceptIn(BaseModel):
    token: str = Field(max_length=64)
    name: Name
    password: Password


def _unique(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tags))


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=50)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=30)]
Tags = Annotated[list[Tag], Field(max_length=10), AfterValidator(_unique)]
Id = Annotated[int, Field(ge=1, le=2**31)]
SortField = Literal["id", "organization_id", "title", "description", "priority", "status", "category",
                    "tags", "creator_id", "assignee_id", "created_at", "updated_at", "closed_at"]


class TicketIn(BaseModel):
    title: Title
    description: Description
    category: Category
    priority: Priority = Priority.MEDIUM
    tags: Tags = []
    organization_id: Id | None = None


class TicketUpdate(BaseModel):
    title: Title | None = None
    description: Description | None = None
    category: Category | None = None
    priority: Priority | None = None
    tags: Tags | None = None


class StatusIn(BaseModel):
    status: Status


class AssignIn(BaseModel):
    assignee_id: Id | None


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    organization_id: int
    title: str
    description: str
    priority: Priority
    status: Status
    category: str
    tags: list[str]
    creator_id: int
    assignee_id: int | None
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None


class TicketQuery(BaseModel):
    q: str | None = Field(None, max_length=100)
    status: Status | None = None
    priority: Priority | None = None
    category: Category | None = None
    tag: Tag | None = None
    assignee_id: Id | None = None
    created_from: date | None = None
    created_to: date | None = None
    sort: SortField = "created_at"
    dir: Literal["asc", "desc"] = "desc"
    page: int = Field(1, ge=1, le=100000)
    size: int = Field(20, ge=1, le=100)


class TicketPage(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    size: int


Format = Literal["csv", "pdf", "zip"]
FileName = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-][A-Za-z0-9 _-]{0,59}$")]
Month = Annotated[str, StringConstraints(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")]


class ExportQuery(TicketQuery):
    """Filtros y orden del listado; `page` y `size` se ignoran al exportar."""

    format: Format = "csv"
    filename: FileName = "tickets"


class ReportQuery(BaseModel):
    month: Month


class ReportExportQuery(ReportQuery):
    format: Format = "csv"
    filename: FileName = "informe"


class AgentRow(BaseModel):
    agent_id: int | None
    agent: str
    opened: int
    closed: int


class PageQuery(BaseModel):
    page: int = Field(1, ge=1, le=100000)
    size: int = Field(20, ge=1, le=100)


class AuditQuery(PageQuery):
    action: str | None = Field(None, max_length=50)
    user_id: Id | None = None


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    actor_id: int | None
    actor_email: str | None
    organization_id: int | None
    action: str
    entity: str | None
    entity_id: int | None
    data: dict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    subject: str
    body: str

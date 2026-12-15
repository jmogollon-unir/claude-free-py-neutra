from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import Events
from app.routers.api_orgs import Actor
from app.schemas import AuditOut, AuditQuery, NotificationOut, PageQuery

router = APIRouter(prefix="/api/v1", tags=["audit"])


@router.get("/audit")
async def audit(query: Annotated[AuditQuery, Query()], actor: Actor, events: Events):
    items, total = events.audit(actor, query)
    return {"items": [AuditOut.model_validate(i) for i in items], "total": total,
            "page": query.page, "size": query.size}


@router.get("/notifications", response_model=list[NotificationOut])
async def notifications(query: Annotated[PageQuery, Query()], actor: Actor, events: Events):
    return events.notifications(actor, query)

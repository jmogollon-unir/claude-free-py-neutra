from urllib.parse import urlencode

from fastapi import APIRouter, Request
from pydantic import ValidationError

from app.deps import Events, Service
from app.routers.web_auth import redirect
from app.routers.web_tickets import current, page
from app.schemas import AuditQuery
from app.services.auth import AppError

router = APIRouter(prefix="/app/audit", include_in_schema=False)


@router.get("")
async def audit(request: Request, auth: Service, events: Events):
    if not (actor := current(request, auth)):
        return redirect("login")
    params = {k: v for k, v in request.query_params.items() if v}
    query, items, total, error, status = AuditQuery(), [], 0, "", 200
    try:
        query = AuditQuery.model_validate(params)
        items, total = events.audit(actor, query)
    except ValidationError:
        error, status = "Algún filtro no es válido.", 422
    except AppError as exc:
        error, status = str(exc), exc.status

    def link(number: int) -> str:
        return "/app/audit?" + urlencode(params | {"page": number})

    return page(request, "audit.html", status, title="Auditoría", items=items, total=total, error=error,
                params=params, previous=link(query.page - 1) if query.page > 1 else None,
                following=link(query.page + 1) if query.page * query.size < total else None)

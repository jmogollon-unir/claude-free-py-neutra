from fastapi import APIRouter, Request
from pydantic import ValidationError

from app.deps import Orgs, Service
from app.models import Role
from app.routers.web_auth import COOKIE, redirect, templates
from app.schemas import AcceptIn, InviteIn
from app.services.auth import AppError

router = APIRouter(prefix="/app", include_in_schema=False)


def page(request: Request, name: str, status: int = 200, **context):
    return templates.TemplateResponse(request, name, context, status_code=status)


@router.api_route("/users", methods=["GET", "POST"])
async def users(request: Request, auth: Service, orgs: Orgs, org: int | None = None):
    try:
        actor = auth.user_for_token(request.cookies.get(COOKIE))
    except AppError:
        return redirect("login")
    org_id = org or actor.organization_id
    error, notice, status, members, organizations = "", "", 200, [], []
    try:
        if actor.role == Role.ADMIN:
            organizations = orgs.organizations(actor)
            org_id = org_id or (organizations[0].id if organizations else None)
        orgs.users(actor, org_id)
        if request.method == "POST":
            data = InviteIn.model_validate(dict(await request.form()))
            orgs.invite(actor, org_id, data.email, data.role)
            notice = "Invitación enviada."
    except ValidationError:
        error, status = "Revisa el correo y el rol.", 422
    except AppError as exc:
        error, status = str(exc), exc.status
    if status not in (403, 404):
        members = orgs.users(actor, org_id)
    return page(request, "users.html", status, title="Usuarios", org_id=org_id, members=members,
                organizations=organizations, error=error, notice=notice)


@router.api_route("/invite", methods=["GET", "POST"])
async def invite(request: Request, orgs: Orgs, token: str = ""):
    error, status = "", 200
    if request.method == "POST":
        try:
            data = AcceptIn.model_validate({**dict(await request.form()), "token": token})
            orgs.accept(data.token, data.name, data.password)
            return redirect("login?notice=accepted")
        except ValidationError:
            error, status = "Indica tu nombre y una contraseña de 8 caracteres o más.", 422
        except AppError as exc:
            error, status = str(exc), exc.status
    return page(request, "invite.html", status, title="Aceptar invitación", token=token, error=error)

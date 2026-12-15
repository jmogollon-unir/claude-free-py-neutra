from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.deps import Service
from app.schemas import LoginIn, RegisterIn, ResetIn, ResetRequestIn
from app.services.auth import AppError

router = APIRouter(prefix="/app", include_in_schema=False)
templates = Jinja2Templates(Path(__file__).parent.parent / "templates")
COOKIE = "ticketflow_session"

EMAIL = ("email", "Correo", "email")
PAGES = {
    "register": ("Crear cuenta", RegisterIn, [("name", "Nombre", "text"), EMAIL, ("password", "Contraseña (mínimo 8)", "password")]),
    "login": ("Iniciar sesión", LoginIn, [EMAIL, ("password", "Contraseña", "password")]),
    "recover": ("Recuperar contraseña", ResetRequestIn, [EMAIL]),
    "reset": ("Nueva contraseña", ResetIn, [EMAIL, ("code", "Código recibido", "text"), ("password", "Contraseña nueva (mínimo 8)", "password")]),
}
NOTICES = {
    "registered": "Cuenta creada. Ya puedes iniciar sesión.",
    "sent": "Si el correo existe, hemos enviado un código. Introdúcelo aquí.",
    "changed": "Contraseña cambiada. Inicia sesión.",
    "accepted": "Invitación aceptada. Inicia sesión.",
}


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(f"/app/{path}", status_code=303)


def render(request: Request, page: str, error: str = "", values=None, status: int = 200):
    title, _, fields = PAGES[page]
    context = {"title": title, "fields": fields, "page": page, "error": error,
               "values": values or {}, "notice": NOTICES.get(request.query_params.get("notice"), "")}
    return templates.TemplateResponse(request, "form.html", context, status_code=status)


@router.get("")
async def home(request: Request, service: Service):
    try:
        user = service.user_for_token(request.cookies.get(COOKIE))
    except AppError:
        return redirect("login")
    return templates.TemplateResponse(request, "home.html", {"title": "Tu cuenta", "user": user})


@router.post("/logout")
async def logout(request: Request, service: Service):
    if token := request.cookies.get(COOKIE):
        service.logout(token)
    response = redirect("login")
    response.delete_cookie(COOKIE)
    return response


@router.get("/{page}")
async def show(request: Request, page: str):
    if page not in PAGES:
        return redirect("login")
    return render(request, page)


@router.post("/{page}")
async def submit(request: Request, page: str, service: Service):
    if page not in PAGES:
        return redirect("login")
    values = dict(await request.form())
    try:
        data = PAGES[page][1].model_validate(values)
        match page:
            case "register":
                service.register(data.email, data.name, data.password)
                return redirect("login?notice=registered")
            case "login":
                token = service.login(data.email, data.password)
                response = RedirectResponse("/app", status_code=303)
                response.set_cookie(COOKIE, token, httponly=True, samesite="lax",
                                    secure=service.settings.cookie_secure,
                                    max_age=service.settings.token_ttl_minutes * 60)
                return response
            case "recover":
                service.request_reset(data.email)
                return redirect("reset?notice=sent")
            case "reset":
                service.reset_password(data.email, data.code, data.password)
                return redirect("login?notice=changed")
    except ValidationError:
        return render(request, page, "Revisa el correo y la longitud de los campos.", values, 422)
    except AppError as error:
        return render(request, page, str(error), values, error.status)

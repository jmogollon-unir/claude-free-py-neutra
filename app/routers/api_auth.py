from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.deps import Service
from app.schemas import LoginIn, RegisterIn, ResetIn, ResetRequestIn, TokenOut, UserOut

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


@router.post("/register", status_code=201, response_model=UserOut)
async def register(data: RegisterIn, service: Service):
    return service.register(data.email, data.name, data.password)


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, service: Service):
    token = service.login(data.email, data.password)
    return TokenOut(access_token=token, expires_in=service.settings.token_ttl_minutes * 60)


@router.get("/me", response_model=UserOut)
async def me(service: Service, credentials: Bearer):
    return service.user_for_token(credentials and credentials.credentials)


@router.post("/logout", status_code=204)
async def logout(service: Service, credentials: Bearer):
    token = credentials and credentials.credentials
    service.user_for_token(token)
    service.logout(token)


@router.post("/password-reset/request", status_code=202)
async def request_reset(data: ResetRequestIn, service: Service):
    service.request_reset(data.email)
    return {"detail": "Si el correo existe, se ha enviado un código."}


@router.post("/password-reset/confirm", status_code=204)
async def confirm_reset(data: ResetIn, service: Service):
    service.reset_password(data.email, data.code, data.password)

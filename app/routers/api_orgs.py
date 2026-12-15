from typing import Annotated

from fastapi import APIRouter, Depends

from app.deps import Orgs, Service
from app.models import User
from app.routers.api_auth import Bearer
from app.schemas import AcceptIn, InviteIn, OrganizationIn, OrganizationOut, RoleIn, UserOut

router = APIRouter(prefix="/api/v1", tags=["organizations"])


async def current_user(auth: Service, credentials: Bearer) -> User:
    return auth.user_for_token(credentials and credentials.credentials)


Actor = Annotated[User, Depends(current_user)]


@router.get("/organizations", response_model=list[OrganizationOut])
async def list_organizations(actor: Actor, orgs: Orgs):
    return orgs.organizations(actor)


@router.post("/organizations", status_code=201, response_model=OrganizationOut)
async def create_organization(data: OrganizationIn, actor: Actor, orgs: Orgs):
    return orgs.create(actor, data.name)


@router.get("/organizations/{org_id}", response_model=OrganizationOut)
async def get_organization(org_id: int, actor: Actor, orgs: Orgs):
    return orgs.organization(actor, org_id)


@router.post("/organizations/{org_id}/deactivate", response_model=OrganizationOut)
async def deactivate_organization(org_id: int, actor: Actor, orgs: Orgs):
    return orgs.deactivate_organization(actor, org_id)


@router.get("/organizations/{org_id}/users", response_model=list[UserOut])
async def list_users(org_id: int, actor: Actor, orgs: Orgs):
    return orgs.users(actor, org_id)


@router.post("/organizations/{org_id}/invitations", status_code=202)
async def invite(org_id: int, data: InviteIn, actor: Actor, orgs: Orgs):
    orgs.invite(actor, org_id, data.email, data.role)
    return {"detail": "Invitación enviada."}


@router.post("/invitations/accept", status_code=201, response_model=UserOut)
async def accept(data: AcceptIn, orgs: Orgs):
    return orgs.accept(data.token, data.name, data.password)


@router.patch("/organizations/{org_id}/users/{user_id}/role", response_model=UserOut)
async def change_role(org_id: int, user_id: int, data: RoleIn, actor: Actor, orgs: Orgs):
    return orgs.change_role(actor, org_id, user_id, data.role)


@router.post("/organizations/{org_id}/users/{user_id}/deactivate", response_model=UserOut)
async def deactivate_user(org_id: int, user_id: int, actor: Actor, orgs: Orgs):
    return orgs.set_active(actor, org_id, user_id, False)


@router.post("/organizations/{org_id}/users/{user_id}/reactivate", response_model=UserOut)
async def reactivate_user(org_id: int, user_id: int, actor: Actor, orgs: Orgs):
    return orgs.set_active(actor, org_id, user_id, True)

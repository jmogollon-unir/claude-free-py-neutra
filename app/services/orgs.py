import secrets
import time

from app.config import Settings
from app.models import Invitation, Organization, Role, User
from app.repositories.auth import AuthRepository
from app.repositories.orgs import OrgRepository
from app.security import digest, hash_password, verify_password
from app.services.auth import AppError
from app.services.events import notify, record
from app.services.mail import Mailer, Message


class OrgService:
    def __init__(self, repo: OrgRepository, mailer: Mailer, settings: Settings):
        self.repo, self.mailer, self.settings = repo, mailer, settings

    @staticmethod
    def require_admin(actor: User) -> None:
        if actor.role != Role.ADMIN:
            raise AppError("No tienes permiso.", 403)

    def _managed(self, actor: User, org_id: int) -> Organization:
        if actor.role not in (Role.ADMIN, Role.ORG_ADMIN):
            raise AppError("No tienes permiso.", 403)
        organization = self.repo.organization(org_id)
        # Una organización ajena responde igual que una inexistente.
        if not organization or (actor.role != Role.ADMIN and actor.organization_id != org_id):
            raise AppError("Organización no encontrada.", 404)
        return organization

    def organizations(self, actor: User) -> list[Organization]:
        self.require_admin(actor)
        return self.repo.organizations()

    def organization(self, actor: User, org_id: int) -> Organization:
        self.require_admin(actor)
        return self._managed(actor, org_id)

    def create(self, actor: User, name: str) -> Organization:
        self.require_admin(actor)
        if self.repo.by_name(name):
            raise AppError("Ya existe una organización con ese nombre.", 409)
        organization = Organization(name=name)
        self.repo.db.add(organization)
        self.repo.db.flush()
        record(self.repo.db, actor, "organization.create", "organization", organization.id,
               {"name": name}, organization.id)
        self.repo.db.commit()
        return organization

    def deactivate_organization(self, actor: User, org_id: int) -> Organization:
        organization = self.organization(actor, org_id)
        organization.active = False
        record(self.repo.db, actor, "organization.deactivate", "organization", org_id, organization_id=org_id)
        self.repo.db.commit()
        return organization

    def users(self, actor: User, org_id: int) -> list[User]:
        self._managed(actor, org_id)
        return self.repo.users(org_id)

    def invite(self, actor: User, org_id: int, email: str, role: Role) -> None:
        organization = self._managed(actor, org_id)
        if not organization.active:
            raise AppError("La organización está desactivada.", 409)
        email = email.lower()
        existing = self._joinable(email)
        record(self.repo.db, actor, "user.invite", "user", existing.id if existing else None,
               {"email": email, "role": role}, org_id)
        if existing:
            notify(self.repo.db, None, existing, f"Invitación a {organization.name}", "Revisa tu correo para aceptarla.")
        token = secrets.token_urlsafe(32)
        self.repo.replace_invitation(Invitation(
            digest=digest(token), email=email, organization_id=org_id, role=role,
            expires_at=time.time() + self.settings.invite_ttl_hours * 3600))
        link = f"{self.settings.base_url.rstrip('/')}/app/invite?token={token}"
        self.mailer.send(Message(email, f"Invitación a {organization.name}", link))

    def _joinable(self, email: str) -> User | None:
        user = AuthRepository(self.repo.db).user_by_email(email)
        if user and (user.role == Role.ADMIN or user.organization_id is not None):
            raise AppError("Ese usuario no se puede invitar.", 409)
        return user

    def accept(self, token: str, name: str, password: str) -> User:
        invitation = self.repo.invitation(token)
        if not invitation or not self.repo.organization(invitation.organization_id).active:
            raise AppError("Invitación no válida o expirada.", 400)
        user = self._joinable(invitation.email)
        if user and not verify_password(password, user.password_hash):
            raise AppError("Ya tienes cuenta: usa tu contraseña actual.", 401)
        if not user:
            user = User(email=invitation.email, name=name, password_hash=hash_password(password))
            self.repo.db.add(user)
        user.organization = self.repo.organization(invitation.organization_id)
        is_new = user.id is None
        user.role = invitation.role
        self.repo.db.flush()
        record(self.repo.db, user, "user.invitation_accepted", "user", user.id,
               {"role": invitation.role}, invitation.organization_id)
        if is_new:
            notify(self.repo.db, None, user, "Invitación aceptada", f"Te has unido a {user.organization.name}.")
        self.repo.db.delete(invitation)
        self.repo.db.commit()
        return user

    def _other_user(self, actor: User, org_id: int, user_id: int) -> User:
        self._managed(actor, org_id)
        user = self.repo.user(org_id, user_id)
        if not user:
            raise AppError("Usuario no encontrado.", 404)
        if user.id == actor.id:
            raise AppError("No puedes modificar tu propio rol o estado.", 409)
        return user

    def change_role(self, actor: User, org_id: int, user_id: int, role: Role) -> User:
        user = self._other_user(actor, org_id, user_id)
        if user.role != role:
            record(self.repo.db, actor, "user.role_changed", "user", user.id,
                   {"from": user.role, "to": role}, org_id)
        user.role = role
        self.repo.db.commit()
        return user

    def set_active(self, actor: User, org_id: int, user_id: int, active: bool) -> User:
        user = self._other_user(actor, org_id, user_id)
        if user.active != active:
            record(self.repo.db, actor, "user.reactivate" if active else "user.deactivate", "user", user.id,
                   organization_id=org_id)
        user.active = active
        if not active:
            # Las sesiones y códigos previos no deben revivir al reactivar.
            auth = AuthRepository(self.repo.db)
            auth.delete_user_secrets(user.id, "session")
            auth.delete_user_secrets(user.id, "reset")
        self.repo.db.commit()
        return user

import time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Invitation, Organization, User
from app.security import digest


class OrgRepository:
    def __init__(self, db: Session):
        self.db = db

    def organizations(self) -> list[Organization]:
        return list(self.db.scalars(select(Organization).order_by(Organization.id)))

    def organization(self, org_id: int) -> Organization | None:
        return self.db.get(Organization, org_id)

    def by_name(self, name: str) -> Organization | None:
        return self.db.scalar(select(Organization).where(Organization.name == name))

    def users(self, org_id: int) -> list[User]:
        return list(self.db.scalars(select(User).where(User.organization_id == org_id).order_by(User.id)))

    def user(self, org_id: int, user_id: int) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id, User.organization_id == org_id))

    def invitation(self, token: str) -> Invitation | None:
        return self.db.scalar(select(Invitation).where(
            Invitation.digest == digest(token), Invitation.expires_at > time.time()))

    def replace_invitation(self, invitation: Invitation) -> None:
        self.db.execute(delete(Invitation).where(
            Invitation.email == invitation.email, Invitation.organization_id == invitation.organization_id))
        self.db.add(invitation)
        self.db.commit()

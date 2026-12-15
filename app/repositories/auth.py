import time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Secret, User
from app.security import digest


class AuthRepository:
    def __init__(self, db: Session):
        self.db = db

    def user_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower()))

    def add_user(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        return user

    def add_secret(self, raw: str, kind: str, user_id: int, ttl_minutes: int) -> None:
        expires = time.time() + ttl_minutes * 60
        self.db.add(Secret(digest=digest(raw), kind=kind, user_id=user_id, expires_at=expires))
        self.db.commit()

    def valid_secret(self, raw: str, kind: str) -> Secret | None:
        return self.db.scalar(select(Secret).where(
            Secret.digest == digest(raw), Secret.kind == kind, Secret.expires_at > time.time()))

    def delete_secret(self, raw: str) -> None:
        self.db.execute(delete(Secret).where(Secret.digest == digest(raw)))
        self.db.commit()

    def delete_user_secrets(self, user_id: int, kind: str) -> None:
        self.db.execute(delete(Secret).where(Secret.user_id == user_id, Secret.kind == kind))
        self.db.commit()

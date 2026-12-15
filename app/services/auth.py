import secrets

from app.config import Settings
from app.models import User
from app.repositories.auth import AuthRepository
from app.security import hash_password, verify_password
from app.services.events import record
from app.services.mail import Mailer, Message

_DUMMY_HASH = hash_password("usuario-inexistente")


class AppError(Exception):
    def __init__(self, message: str, status: int):
        super().__init__(message)
        self.status = status


class AuthService:
    def __init__(self, repo: AuthRepository, mailer: Mailer, settings: Settings):
        self.repo, self.mailer, self.settings = repo, mailer, settings

    def register(self, email: str, name: str, password: str) -> User:
        if self.repo.user_by_email(email):
            raise AppError("Ese correo ya está registrado.", 409)
        user = User(email=email.lower(), name=name, password_hash=hash_password(password))
        self.repo.db.add(user)
        self.repo.db.flush()
        record(self.repo.db, user, "user.register", "user", user.id)
        self.repo.db.commit()
        return user

    def login(self, email: str, password: str) -> str:
        user = self.repo.user_by_email(email)
        # Se verifica siempre un hash para no revelar por tiempo si el correo existe.
        valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
        if not user or not valid or not user.enabled:
            record(self.repo.db, None, "auth.login_failed", "user", user.id if user else None,
                   {"email": email.lower()}, user.organization_id if user else None)
            self.repo.db.commit()
        if not user or not valid:
            raise AppError("Correo o contraseña incorrectos.", 401)
        if not user.enabled:
            raise AppError("La cuenta está desactivada.", 403)
        token = secrets.token_urlsafe(32)
        record(self.repo.db, user, "auth.login", "user", user.id)
        self.repo.add_secret(token, "session", user.id, self.settings.token_ttl_minutes)
        return token

    def user_for_token(self, token: str | None) -> User:
        secret = self.repo.valid_secret(token, "session") if token else None
        if not secret:
            raise AppError("Sesión no válida o expirada.", 401)
        user = self.repo.db.get(User, secret.user_id)
        if not user.enabled:
            raise AppError("Sesión no válida o expirada.", 401)
        return user

    def logout(self, token: str) -> None:
        if secret := self.repo.valid_secret(token, "session"):
            user = self.repo.db.get(User, secret.user_id)
            record(self.repo.db, user, "auth.logout", "user", user.id)
        self.repo.delete_secret(token)

    def request_reset(self, email: str) -> None:
        user = self.repo.user_by_email(email)
        if not user or not user.enabled:
            return
        self.repo.delete_user_secrets(user.id, "reset")
        code = secrets.token_urlsafe(9)
        record(self.repo.db, user, "auth.reset_requested", "user", user.id)
        self.repo.add_secret(code, "reset", user.id, self.settings.reset_ttl_minutes)
        self.mailer.send(Message(user.email, "Recuperación de contraseña", code))

    def reset_password(self, email: str, code: str, password: str) -> None:
        user = self.repo.user_by_email(email)
        secret = self.repo.valid_secret(code, "reset")
        if not user or not user.enabled or not secret or secret.user_id != user.id:
            raise AppError("Código no válido o expirado.", 400)
        user.password_hash = hash_password(password)
        record(self.repo.db, user, "auth.password_changed", "user", user.id)
        self.repo.delete_user_secrets(user.id, "reset")
        self.repo.delete_user_secrets(user.id, "session")

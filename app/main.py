import json
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.logs import log_requests, setup_logging
from app.models import Base, Organization, Ticket, User
from app.routers import api_auth, api_events, api_orgs, api_reports, api_tickets, web_audit, web_auth, web_export, web_tickets, web_users
from app.security import hash_password
from app.services.auth import AppError
from app.services.mail import MemoryMailer


def load_fixtures(sessions: sessionmaker, directory: str) -> None:
    def read(name: str) -> list[dict]:
        return json.loads((Path(directory) / name).read_text(encoding="utf-8"))

    organizations, users = read("organizations.json"), read("users.json")
    tickets = read("tickets.json")
    with sessions.begin() as db:
        db.add_all(Organization(**item) for item in organizations)
        db.flush()
        for item in users:
            password = item.pop("password")
            db.add(User(**item, password_hash=hash_password(password)))
        db.flush()
        for item in tickets:
            tags = item.pop("tags")
            created = datetime.fromisoformat(item.pop("created_at"))
            ticket = Ticket(**item, created_at=created, updated_at=created)
            ticket.set_tags(tags)
            db.add(ticket)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    setup_logging(settings.log_level)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def add_functions(connection, _record):
        # LOWER de SQLite solo entiende ASCII; esto permite buscar "SESIÓN".
        connection.create_function("casefold", 1, str.casefold, deterministic=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(engine)
        load_fixtures(app.state.sessions, settings.fixtures_dir)
        yield
        engine.dispose()

    app = FastAPI(title="TicketFlow", lifespan=lifespan)
    app.state.settings = settings
    app.state.sessions = sessionmaker(engine, expire_on_commit=False)
    app.state.mailer = MemoryMailer()
    app.include_router(api_auth.router)
    app.include_router(api_orgs.router)
    app.include_router(web_users.router)
    app.include_router(api_tickets.router)
    app.include_router(web_tickets.router)
    app.include_router(api_reports.router)
    app.include_router(web_export.router)
    app.include_router(api_events.router)
    app.include_router(web_audit.router)
    app.include_router(web_auth.router)

    app.middleware("http")(log_requests)

    @app.exception_handler(AppError)
    async def on_auth_error(request: Request, error: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if error.status == 401 else None
        return JSONResponse({"detail": str(error)}, error.status, headers)

    @app.exception_handler(OverflowError)
    async def on_huge_id(request: Request, error: OverflowError):
        # Un id que no cabe en un entero de SQLite no puede existir.
        return JSONResponse({"detail": "No encontrado."}, 404)

    return app


app = create_app()

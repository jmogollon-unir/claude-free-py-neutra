import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


@dataclass(frozen=True)
class Settings:
    token_ttl_minutes: int = field(default_factory=lambda: _int("TOKEN_TTL_MINUTES", 60))
    reset_ttl_minutes: int = field(default_factory=lambda: _int("RESET_TTL_MINUTES", 15))
    cookie_secure: bool = field(default_factory=lambda: os.getenv("COOKIE_SECURE", "false").lower() == "true")
    invite_ttl_hours: int = field(default_factory=lambda: _int("INVITE_TTL_HOURS", 48))
    base_url: str = field(default_factory=lambda: os.getenv("BASE_URL", "http://127.0.0.1:8000"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    fixtures_dir: str = field(default_factory=lambda: os.getenv("FIXTURES_DIR", "fixtures"))

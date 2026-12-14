"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path

FIXED_MAX_UPLOAD_BYTES = 10_485_760  # 10 MB


def _load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a .env file without overriding existing env vars."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _parse_int_env(name: str, default: int) -> int:
    """Parse an integer environment variable or raise ValueError on invalid input."""
    raw = os.environ.get(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc


def _parse_cors_origins(raw: str) -> list[str]:
    """Split comma-separated CORS origins into a cleaned list."""
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for the DocuMind backend."""

    ai_provider: str = "openai_compatible"
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: int = 30
    database_path: Path = Path("backend/data/documind.db")
    upload_dir: Path = Path("backend/uploads")
    max_upload_bytes: int = FIXED_MAX_UPLOAD_BYTES
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])

    def __post_init__(self) -> None:
        """Validate numeric configuration invariants at startup."""
        if self.ai_timeout_seconds <= 0 or self.ai_timeout_seconds > 30:
            raise ValueError("AI_TIMEOUT_SECONDS must be between 1 and 30.")
        if self.max_upload_bytes <= 0 or self.max_upload_bytes > FIXED_MAX_UPLOAD_BYTES:
            raise ValueError(
                f"MAX_UPLOAD_BYTES must be between 1 and {FIXED_MAX_UPLOAD_BYTES} (10 MB)."
            )

    @property
    def ai_configured(self) -> bool:
        """Return True when non-empty AI credentials are configured."""
        return bool(self.ai_api_key.strip())


def load_settings(env_file: Path | None = Path(".env")) -> Settings:
    """Load and validate application settings from environment variables."""
    if env_file is not None:
        _load_dotenv(env_file)

    provider = os.environ.get("AI_PROVIDER", "openai_compatible").strip()
    return Settings(
        ai_provider=provider or "openai_compatible",
        ai_api_key=os.environ.get("AI_API_KEY", "").strip(),
        ai_base_url=os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").strip(),
        ai_model=os.environ.get("AI_MODEL", "gpt-4o-mini").strip(),
        ai_timeout_seconds=_parse_int_env("AI_TIMEOUT_SECONDS", 30),
        database_path=Path(os.environ.get("DATABASE_PATH", "backend/data/documind.db").strip()),
        upload_dir=Path(os.environ.get("UPLOAD_DIR", "backend/uploads").strip()),
        max_upload_bytes=_parse_int_env("MAX_UPLOAD_BYTES", FIXED_MAX_UPLOAD_BYTES),
        cors_origins=_parse_cors_origins(
            os.environ.get("CORS_ORIGINS", "http://localhost:5173")
        ),
    )

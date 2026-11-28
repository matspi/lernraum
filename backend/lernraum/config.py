"""Runtime configuration, read from LERNRAUM_* environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LERNRAUM_", env_file=".env", extra="ignore")

    # Everything persistent lives below this directory (SQLite file and content folders).
    data_dir: Path = Path("data")

    # Built frontend (index.html + assets). When unset, only the API is served.
    static_dir: Path | None = None

    # Forward auth: the reverse proxy sets this header after Authelia has authenticated the user.
    user_header: str = "Remote-User"
    # Comma separated user names that may see the administration screens.
    admin_users: str = ""
    # Local development only: user name to assume when the header is missing.
    # Never set this on an instance that is reachable without the proxy.
    dev_user: str | None = None

    # Insert demo subjects into an empty database (local development).
    seed_demo: bool = False

    # Model connection: "fake" or "claude_cli".
    llm_provider: str = "fake"
    llm_timeout_seconds: int = 120
    claude_cli_command: str = "claude"
    claude_cli_model: str | None = None

    @property
    def admin_user_set(self) -> frozenset[str]:
        return frozenset(name.strip() for name in self.admin_users.split(",") if name.strip())

    @property
    def db_path(self) -> Path:
        return self.data_dir / "lernraum.db"

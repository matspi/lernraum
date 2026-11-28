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

    # Process background jobs (reading uploads, writing texts) in a worker thread.
    # Tests switch this off and run jobs explicitly.
    run_worker: bool = True

    # Largest accepted upload per file.
    max_upload_mb: int = 25

    # Model connection used while the settings screen has not chosen one:
    # fake, claude_cli, anthropic or openai_compatible.
    llm_provider: str = "fake"
    llm_timeout_seconds: int = 180

    claude_cli_command: str = "claude"
    claude_cli_model: str | None = None

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    anthropic_base_url: str = "https://api.anthropic.com"

    # Any server that speaks the OpenAI chat completions protocol, e.g. a local inference server.
    openai_base_url: str | None = None
    openai_api_key: str | None = None
    openai_model: str | None = None

    @property
    def admin_user_set(self) -> frozenset[str]:
        return frozenset(name.strip() for name in self.admin_users.split(",") if name.strip())

    @property
    def db_path(self) -> Path:
        return self.data_dir / "lernraum.db"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

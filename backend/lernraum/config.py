"""Runtime configuration, read from LERNRAUM_* environment variables."""

import ipaddress
from functools import cached_property
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LERNRAUM_",
        env_file=".env",
        extra="ignore",
        # Compose files pass every variable as ${NAME:-}; an empty value means "not set".
        env_ignore_empty=True,
    )

    # Everything persistent lives below this directory (SQLite file and content folders).
    data_dir: Path = Path("data")

    # Built frontend (index.html + assets). When unset, only the API is served.
    static_dir: Path | None = None

    # Forward auth: the reverse proxy sets this header after Authelia has authenticated the user.
    user_header: str = "Remote-User"
    # Comma separated user names that may see the administration screens.
    admin_users: str = ""
    # Comma separated addresses or networks (CIDR) of the reverse proxy. When set, every
    # request from another address is refused, except the health check. Needed whenever
    # the port is published, because anyone who reaches it could send any user name.
    trusted_proxies: str = ""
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

    @cached_property
    def trusted_proxy_networks(self) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
        return tuple(
            ipaddress.ip_network(entry.strip(), strict=False)
            for entry in self.trusted_proxies.split(",")
            if entry.strip()
        )

    @property
    def db_path(self) -> Path:
        return self.data_dir / "lernraum.db"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

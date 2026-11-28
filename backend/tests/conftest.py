from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from lernraum.config import Settings
from lernraum.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        dev_user="tester",
        run_worker=False,
        admin_users="tester, parent",
    )


@pytest.fixture
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))

from fastapi.testclient import TestClient

from lernraum import prompting
from lernraum.config import Settings
from lernraum.llm.base import Task

STUDENT = {"Remote-User": "student"}


def test_every_task_has_a_prompt() -> None:
    for task in Task:
        assert prompting.task_prompt(task).strip()


def test_system_prompt_is_base_plus_task(settings: Settings) -> None:
    system = prompting.build_system_prompt(settings.data_dir, Task.EXPLAIN)
    assert system.startswith(prompting.default_base_prompt().strip())
    assert prompting.task_prompt(Task.EXPLAIN).strip() in system


def test_default_base_prompt_is_served(client: TestClient) -> None:
    body = client.get("/api/settings/base-prompt").json()
    assert body["is_default"] is True
    assert body["content"] == prompting.default_base_prompt()


def test_edit_and_reset_base_prompt(client: TestClient, settings: Settings) -> None:
    response = client.put("/api/settings/base-prompt", json={"content": "Antworte knapp."})
    assert response.status_code == 200
    assert response.json() == {"content": "Antworte knapp.", "is_default": False}

    # The edit is a content file on disk and is used for model calls.
    assert prompting.base_prompt_path(settings.data_dir).read_text(encoding="utf-8") == (
        "Antworte knapp."
    )
    system = prompting.build_system_prompt(settings.data_dir, Task.GIVE_FEEDBACK)
    assert system.startswith("Antworte knapp.")

    response = client.delete("/api/settings/base-prompt")
    assert response.json()["is_default"] is True
    assert not prompting.base_prompt_path(settings.data_dir).exists()


def test_empty_or_oversized_base_prompt_is_rejected(client: TestClient) -> None:
    assert client.put("/api/settings/base-prompt", json={"content": "   "}).status_code == 422
    too_long = "x" * (prompting.MAX_BASE_PROMPT_CHARS + 1)
    assert client.put("/api/settings/base-prompt", json={"content": too_long}).status_code == 422


def test_base_prompt_is_admin_only(client: TestClient) -> None:
    assert client.get("/api/settings/base-prompt", headers=STUDENT).status_code == 403
    response = client.put("/api/settings/base-prompt", json={"content": "Hallo"}, headers=STUDENT)
    assert response.status_code == 403
    assert client.delete("/api/settings/base-prompt", headers=STUDENT).status_code == 403
    assert client.get("/api/settings/base-prompt").json()["is_default"] is True

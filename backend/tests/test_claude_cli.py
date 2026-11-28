import json
from pathlib import Path

import pytest

from lernraum.llm import LlmError, LlmRequest, Task
from lernraum.llm.claude_cli import ClaudeCliProvider


def _value_after(command: list[str], flag: str) -> str:
    return command[command.index(flag) + 1]


def test_text_request_runs_without_any_tool() -> None:
    provider = ClaudeCliProvider(model="sonnet")
    request = LlmRequest(task=Task.EXPLAIN, system="You explain.", prompt="Why?")
    command = provider.build_command(request)
    assert command[:2] == ["claude", "-p"]
    assert _value_after(command, "--output-format") == "json"
    assert _value_after(command, "--tools") == ""
    assert _value_after(command, "--disallowedTools") == "mcp__*"
    assert _value_after(command, "--system-prompt") == "You explain."
    assert _value_after(command, "--model") == "sonnet"
    assert "--allowedTools" not in command
    assert provider.build_input(request) == "Why?"


def test_file_request_only_gets_the_read_tool(tmp_path: Path) -> None:
    provider = ClaudeCliProvider()
    request = LlmRequest(
        task=Task.INGEST_MATERIAL,
        system="You transcribe.",
        prompt="Transcribe.",
        files=(tmp_path / "page-1.jpg", tmp_path / "page-2.jpg"),
    )
    command = provider.build_command(request)
    assert _value_after(command, "--tools") == "Read"
    assert _value_after(command, "--allowedTools") == "Read"
    assert "--model" not in command
    assert "- page-1.jpg" in provider.build_input(request)


def test_files_from_different_directories_are_rejected(tmp_path: Path) -> None:
    provider = ClaudeCliProvider()
    request = LlmRequest(
        task=Task.INGEST_MATERIAL,
        system="s",
        prompt="p",
        files=(tmp_path / "a" / "1.jpg", tmp_path / "b" / "2.jpg"),
    )
    with pytest.raises(LlmError, match="same directory"):
        provider.complete(request)


def test_parse_output() -> None:
    ok = json.dumps({"result": "Answer", "is_error": False, "session_id": "x"})
    assert ClaudeCliProvider.parse_output(ok) == "Answer"
    with pytest.raises(LlmError):
        ClaudeCliProvider.parse_output("not json")
    with pytest.raises(LlmError):
        ClaudeCliProvider.parse_output(json.dumps({"result": "x", "is_error": True}))
    with pytest.raises(LlmError):
        ClaudeCliProvider.parse_output(json.dumps({"session_id": "x"}))


def test_missing_binary_is_reported() -> None:
    provider = ClaudeCliProvider(command="definitely-not-installed-lernraum")
    assert provider.is_available() is False
    with pytest.raises(LlmError, match="Command not found"):
        provider.complete(LlmRequest(task=Task.EXPLAIN, system="s", prompt="p"))

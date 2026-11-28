"""Adapter for the Claude Code CLI in non-interactive mode.

One process per request: ``claude -p --output-format json``. The prompt goes in
via stdin. Built-in tools are switched off; only when the request carries files
the read tool is enabled and the process runs inside the directory of those files.
Uploaded material is untrusted input, so the agent gets no shell and no write access.

This adapter is covered by tests for command construction and output parsing.
It has not been exercised against a live CLI from within this repository.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile

from lernraum.llm.base import LlmError, LlmRequest

# With -p the positional argument is the query and stdin is the piped content.
_QUERY = "Follow the instructions given on standard input and answer with the result only."


class ClaudeCliProvider:
    name = "claude_cli"

    def __init__(self, command: str = "claude", model: str | None = None, timeout_seconds: int = 120):
        self.command = command
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        return shutil.which(self.command) is not None

    def build_command(self, request: LlmRequest) -> list[str]:
        command = [
            self.command,
            "-p",
            _QUERY,
            "--output-format",
            "json",
            "--no-session-persistence",
            "--system-prompt",
            request.system,
            "--tools",
            "Read" if request.files else "",
            "--disallowedTools",
            "mcp__*",
        ]
        if request.files:
            command += ["--allowedTools", "Read"]
        if self.model:
            command += ["--model", self.model]
        return command

    def build_input(self, request: LlmRequest) -> str:
        if not request.files:
            return request.prompt
        names = "\n".join(f"- {path.name}" for path in request.files)
        return f"{request.prompt}\n\nRead these files from the current directory:\n{names}\n"

    def complete(self, request: LlmRequest) -> str:
        directories = {path.parent for path in request.files}
        if len(directories) > 1:
            raise LlmError("All files of one request must be in the same directory")
        with tempfile.TemporaryDirectory(prefix="lernraum-llm-") as empty_dir:
            working_dir = directories.pop() if directories else empty_dir
            try:
                # Fixed argument list, no shell.
                process = subprocess.run(
                    self.build_command(request),
                    input=self.build_input(request),
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    cwd=working_dir,
                    # Empty variables from the compose file count as unset, e.g. an empty
                    # ANTHROPIC_API_KEY next to CLAUDE_CODE_OAUTH_TOKEN.
                    env={key: value for key, value in os.environ.items() if value},
                    check=False,
                )
            except FileNotFoundError as error:
                raise LlmError(f"Command not found: {self.command}") from error
            except subprocess.TimeoutExpired as error:
                raise LlmError(f"No answer within {self.timeout_seconds} seconds") from error
        if process.returncode != 0:
            raise LlmError(f"CLI exited with code {process.returncode}: {process.stderr.strip()[:500]}")
        return self.parse_output(process.stdout)

    @staticmethod
    def parse_output(stdout: str) -> str:
        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError as error:
            raise LlmError("CLI did not return JSON") from error
        if not isinstance(payload, dict) or payload.get("is_error"):
            raise LlmError(f"CLI reported an error: {str(payload)[:500]}")
        result = payload.get("result")
        if not isinstance(result, str):
            raise LlmError("CLI JSON has no text result")
        return result

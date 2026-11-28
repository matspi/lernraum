"""System prompts.

Every model call gets three parts, in this order:

1. The base prompt: role, grounding, tone. A default ships with the package. Once
   edited in the settings, the edited text is stored at ``<data_dir>/prompts/base.md``
   and takes precedence. Deleting that file restores the default.
2. The task prompt, one per task (``prompt_templates/tasks``).
3. The operation prompt, one per concrete operation within a task
   (``prompt_templates/operations``). It fixes the output format the code parses.

Task and operation prompts are part of the code and are not editable at runtime.
"""

from __future__ import annotations

from pathlib import Path

from lernraum.llm.base import Task

TEMPLATES_DIR = Path(__file__).parent / "prompt_templates"
MAX_BASE_PROMPT_CHARS = 20_000


def base_prompt_path(data_dir: Path) -> Path:
    return data_dir / "prompts" / "base.md"


def default_base_prompt() -> str:
    return (TEMPLATES_DIR / "base.md").read_text(encoding="utf-8")


def read_base_prompt(data_dir: Path) -> tuple[str, bool]:
    """Return the active base prompt and whether it is the shipped default."""
    path = base_prompt_path(data_dir)
    if path.is_file():
        return path.read_text(encoding="utf-8"), False
    return default_base_prompt(), True


def write_base_prompt(data_dir: Path, content: str) -> None:
    path = base_prompt_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write to a temporary file first so a crash never leaves a half-written prompt.
    temporary = path.with_suffix(".md.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def reset_base_prompt(data_dir: Path) -> None:
    base_prompt_path(data_dir).unlink(missing_ok=True)


def task_prompt(task: Task) -> str:
    return (TEMPLATES_DIR / "tasks" / f"{task.value}.md").read_text(encoding="utf-8")


def operation_prompt(operation: str) -> str:
    path = TEMPLATES_DIR / "operations" / f"{operation}.md"
    if not path.is_file():
        raise KeyError(f"No prompt for operation {operation!r}")
    return path.read_text(encoding="utf-8")


def build_system_prompt(data_dir: Path, task: Task, operation: str | None = None) -> str:
    base, _ = read_base_prompt(data_dir)
    parts = [base.strip(), task_prompt(task).strip()]
    if operation:
        parts.append(operation_prompt(operation).strip())
    return "\n\n".join(parts) + "\n"

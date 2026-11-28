"""Administration: base prompt."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from lernraum import prompting
from lernraum.auth import User, require_admin

router = APIRouter(prefix="/settings")


class BasePrompt(BaseModel):
    content: str
    is_default: bool


class BasePromptUpdate(BaseModel):
    content: str = Field(max_length=prompting.MAX_BASE_PROMPT_CHARS)


def _read(request: Request) -> BasePrompt:
    content, is_default = prompting.read_base_prompt(request.app.state.settings.data_dir)
    return BasePrompt(content=content, is_default=is_default)


@router.get("/base-prompt", response_model=BasePrompt)
def get_base_prompt(request: Request, _: User = Depends(require_admin)) -> BasePrompt:
    return _read(request)


@router.put("/base-prompt", response_model=BasePrompt)
def update_base_prompt(
    update: BasePromptUpdate, request: Request, _: User = Depends(require_admin)
) -> BasePrompt:
    if not update.content.strip():
        raise HTTPException(status_code=422, detail="The base prompt must not be empty")
    prompting.write_base_prompt(request.app.state.settings.data_dir, update.content)
    return _read(request)


@router.delete("/base-prompt", response_model=BasePrompt)
def reset_base_prompt(request: Request, _: User = Depends(require_admin)) -> BasePrompt:
    """Discard the edited prompt and return to the shipped default."""
    prompting.reset_base_prompt(request.app.state.settings.data_dir)
    return _read(request)

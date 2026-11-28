"""Health, current user and model connection status."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from lernraum import __version__
from lernraum.auth import User, current_user
from lernraum.llm.base import Task
from lernraum.llm.service import provider_for

router = APIRouter()


class Health(BaseModel):
    status: str
    version: str


class Me(BaseModel):
    user: str
    is_admin: bool


class LlmStatus(BaseModel):
    provider: str
    available: bool


@router.get("/health", response_model=Health)
def health() -> Health:
    """Unauthenticated on purpose: used by container health checks."""
    return Health(status="ok", version=__version__)


@router.get("/me", response_model=Me)
def me(user: User = Depends(current_user)) -> Me:
    return Me(user=user.name, is_admin=user.is_admin)


@router.get("/llm/status", response_model=LlmStatus)
def llm_status(request: Request, _: User = Depends(current_user)) -> LlmStatus:
    """The connection used for explanations, the task the learner meets most often."""
    provider = provider_for(request.app.state.settings, Task.EXPLAIN)
    return LlmStatus(provider=provider.name, available=provider.is_available())

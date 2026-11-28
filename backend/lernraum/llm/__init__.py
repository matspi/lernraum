"""Model connection.

The app only knows four tasks. Which model answers them is an adapter behind
``LlmProvider`` and can be swapped by configuration.
"""

from lernraum.llm.base import LlmError, LlmProvider, LlmRequest, Task, build_provider

__all__ = ["LlmError", "LlmProvider", "LlmRequest", "Task", "build_provider"]

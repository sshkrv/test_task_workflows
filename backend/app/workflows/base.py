"""Workflow contract and registry.

The contract a new workflow type must fulfill:

1. Subclass ``Workflow`` and set ``type_name``, ``display_name``, and
   ``input_schema`` (a Pydantic model describing the form the user fills in).
2. Implement ``async execute(inputs) -> WorkflowResult``.
3. Decorate the class with ``@register``.

That's it — the API exposes the type and its input schema automatically, and
the runner executes it. In production these workflows would live in a separate
service; this registry is the in-process stand-in for that boundary.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Type

from pydantic import BaseModel


@dataclass
class WorkflowResult:
    """What a workflow hands back to the platform."""

    content: dict  # stored as the asset version's content
    cost_usd: float  # reported by the workflow (e.g. token/image pricing)


class WorkflowError(Exception):
    """Raised by a workflow to signal a failed (retryable) run."""


class Workflow(ABC):
    type_name: ClassVar[str]
    display_name: ClassVar[str]
    input_schema: ClassVar[Type[BaseModel]]

    @abstractmethod
    async def execute(self, inputs: BaseModel) -> WorkflowResult:
        """Run the workflow. Raise WorkflowError on failure."""


_registry: dict[str, Workflow] = {}


def register(cls: Type[Workflow]) -> Type[Workflow]:
    if cls.type_name in _registry:
        raise ValueError(f"Duplicate workflow type: {cls.type_name}")
    _registry[cls.type_name] = cls()
    return cls


def get_workflow(type_name: str) -> Workflow:
    try:
        return _registry[type_name]
    except KeyError:
        raise KeyError(f"Unknown workflow type: {type_name}") from None


def list_workflows() -> list[Workflow]:
    return list(_registry.values())

from .base import (
    Workflow,
    WorkflowError,
    WorkflowResult,
    get_workflow,
    list_workflows,
    register,
)

# Importing a module registers its workflow. Adding a new workflow type is:
# create the module, then import it here.
from . import marketing_copy  # noqa: F401
from . import product_image  # noqa: F401

__all__ = [
    "Workflow",
    "WorkflowError",
    "WorkflowResult",
    "get_workflow",
    "list_workflows",
    "register",
]

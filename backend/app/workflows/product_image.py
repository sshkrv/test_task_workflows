import asyncio
import random
from typing import Literal

from pydantic import BaseModel, Field

from .base import Workflow, WorkflowError, WorkflowResult, register


class ProductImageInputs(BaseModel):
    subject: str = Field(..., min_length=1, description="What to depict")
    style: Literal["photo", "illustration", "3d-render"] = "photo"
    aspect_ratio: Literal["1:1", "16:9", "9:16"] = "1:1"


# Deterministic failure override for tests: None = random, True/False = forced.
FORCE_FAILURE: bool | None = None
FAILURE_RATE = 0.3

# Simulated latency bounds in seconds; tests shrink this to near-zero.
SLEEP_RANGE = (2.0, 5.0)


@register
class ProductImageWorkflow(Workflow):
    """Mocked image generation: sleeps, occasionally fails (like a flaky upstream)."""

    type_name = "product_image"
    display_name = "Generate product image"
    input_schema = ProductImageInputs

    async def execute(self, inputs: ProductImageInputs) -> WorkflowResult:
        await asyncio.sleep(random.uniform(*SLEEP_RANGE))

        should_fail = FORCE_FAILURE if FORCE_FAILURE is not None else random.random() < FAILURE_RATE
        if should_fail:
            raise WorkflowError("Upstream image service returned 503 (simulated flaky failure)")

        seed = random.randint(0, 99999)
        w, h = {"1:1": (600, 600), "16:9": (800, 450), "9:16": (450, 800)}[inputs.aspect_ratio]
        return WorkflowResult(
            content={
                "kind": "image",
                "url": f"https://picsum.photos/seed/{seed}/{w}/{h}",
                "prompt": f"{inputs.style} of {inputs.subject}",
                "aspect_ratio": inputs.aspect_ratio,
            },
            cost_usd=0.04,
        )

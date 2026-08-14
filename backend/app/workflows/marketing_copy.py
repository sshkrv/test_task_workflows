import asyncio
import random
from typing import Literal

from pydantic import BaseModel, Field

from .base import Workflow, WorkflowResult, register


class MarketingCopyInputs(BaseModel):
    topic: str = Field(..., min_length=1, description="What the copy is about")
    tone: Literal["professional", "playful", "urgent"] = "professional"
    length: Literal["short", "medium", "long"] = "short"


TEMPLATES = {
    "professional": "Introducing {topic}: a proven way to deliver results your team can trust.",
    "playful": "Say hello to {topic} — your new favorite thing you didn't know you needed!",
    "urgent": "Don't wait: {topic} is here, and the clock is ticking. Act today.",
}

PARAGRAPH_COUNT = {"short": 1, "medium": 2, "long": 4}

# Simulated latency bounds in seconds; tests shrink this to near-zero.
SLEEP_RANGE = (1.5, 3.5)


@register
class MarketingCopyWorkflow(Workflow):
    """Mocked LLM call: sleeps briefly and returns templated copy."""

    type_name = "marketing_copy"
    display_name = "Generate marketing copy"
    input_schema = MarketingCopyInputs

    async def execute(self, inputs: MarketingCopyInputs) -> WorkflowResult:
        await asyncio.sleep(random.uniform(*SLEEP_RANGE))
        headline = TEMPLATES[inputs.tone].format(topic=inputs.topic)
        body = " ".join(
            f"{headline} (paragraph {i + 1})" for i in range(PARAGRAPH_COUNT[inputs.length])
        )
        # Mock pricing: pretend cost scales with output length.
        cost = round(0.002 * PARAGRAPH_COUNT[inputs.length], 4)
        return WorkflowResult(
            content={"kind": "text", "headline": headline, "body": body},
            cost_usd=cost,
        )

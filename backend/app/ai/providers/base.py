"""The one interface the rest of the code uses to talk to a language model.

A real provider is added in phase 2 by writing a class with this `extract`
method. Nothing outside `app/ai/providers/` should import a model SDK.
"""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    content_type: str


@dataclass(frozen=True)
class ModelResult[T: BaseModel]:
    output: T
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class ModelProvider(Protocol):
    async def extract[T: BaseModel](
        self,
        *,
        instructions: str,
        schema: type[T],
        text: str | None = None,
        images: list[ImageInput] | None = None,
    ) -> ModelResult[T]:
        """Return output validated against `schema`, or raise."""
        ...

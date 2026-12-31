from dataclasses import dataclass, field

from pydantic import BaseModel

from app.ai.providers.base import ImageInput, ModelResult


@dataclass
class FakeProvider:
    """Returns canned outputs keyed by schema type. For tests only: it lets the
    pipeline around the model be tested without calling one."""

    outputs: dict[type[BaseModel], BaseModel] = field(default_factory=dict)
    calls: list[dict] = field(default_factory=list)

    async def extract[T: BaseModel](
        self,
        *,
        instructions: str,
        schema: type[T],
        text: str | None = None,
        images: list[ImageInput] | None = None,
    ) -> ModelResult[T]:
        self.calls.append({"instructions": instructions, "schema": schema, "text": text})
        if schema not in self.outputs:
            raise LookupError(f"FakeProvider has no output registered for {schema.__name__}")
        return ModelResult(output=self.outputs[schema], model="fake")  # type: ignore[arg-type]

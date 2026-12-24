from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field


class Example(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(min_length=1, max_length=80)
    category: str
    partition: str
    inputs: dict[str, Any]
    expected: dict[str, Any]
    answerable: bool
    provenance: str


@dataclass(frozen=True)
class Context:
    application: str
    version: str
    config: dict[str, Any]


@dataclass
class Output:
    status: str = "ok"
    ranked: list[tuple[str, str]] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)
    fields: dict[str, Any] = field(default_factory=dict)
    events: list[dict] = field(default_factory=list)
    answer: str | None = None
    tokens: int | None = None
    cost: float | None = None
    warnings: list[str] = field(default_factory=list)


class Adapter(Protocol):
    def prepare(self, context: Context, trace) -> None: ...
    def execute(self, context: Context, example: Example, trace) -> Output: ...

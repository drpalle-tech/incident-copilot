from typing import Literal, Protocol, TypedDict

Source = Literal["runbook", "incident"]


class Chunk(TypedDict):
    id: str  # stable citation id, e.g. RB-001#2
    source: Source
    title: str
    section: str
    content: str
    score: float


class Retriever(Protocol):
    def search(self, query: str, source: Source, k: int) -> list[Chunk]: ...

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from copilot.retrieval.base import Chunk

Outcome = Literal["answered", "blocked", "out_of_scope", "escalated"]


class CopilotState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]  # conversation memory, kept across turns
    # Everything below is reset at the start of each turn
    question: str
    query: str
    wants_ticket: bool
    documents: list[Chunk]
    retrieval_attempts: int
    answer: str
    citations: list[str]
    feedback: str
    generation_attempts: int
    grounded: bool
    outcome: Outcome | None
    ticket_draft: dict | None
    ticket: dict | None

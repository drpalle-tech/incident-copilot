"""Retrieval subgraph: search both sources in parallel, drop unsafe passages, grade the rest."""

import operator
from typing import Annotated, TypedDict

from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from copilot.config import Settings
from copilot.graph import prompts
from copilot.graph.schemas import Grades
from copilot.retrieval.base import Chunk, Retriever, Source
from copilot.safety.guard import RuleGuard


class RetrievalState(TypedDict, total=False):
    question: str
    query: str
    hits: Annotated[list[Chunk], operator.add]  # both parallel branches append here
    documents: list[Chunk]


def format_passages(chunks: list[Chunk]) -> str:
    return "\n\n".join(f"[{c['id']}] {c['title']} - {c['section']}\n{c['content']}" for c in chunks)


def build_retrieval_graph(
    llm: BaseChatModel, retriever: Retriever, guard: RuleGuard, settings: Settings
):
    grader = llm.with_structured_output(Grades)

    def search(source: Source):
        def node(state: RetrievalState) -> dict:
            return {"hits": retriever.search(state["query"], source, settings.top_k)}

        return node

    def grade(state: RetrievalState) -> dict:
        hits = state.get("hits", [])
        if hits:
            safe = guard.safe_documents([h["content"] for h in hits])
            hits = [h for h, ok in zip(hits, safe, strict=True) if ok]
        if not hits:
            return {"documents": []}
        grades = grader.invoke(
            prompts.GRADE.format(question=state["question"], passages=format_passages(hits))
        )
        keep = {i.strip("[] ") for i in grades.relevant_ids}
        return {"documents": [h for h in hits if h["id"] in keep]}

    retry = RetryPolicy(max_attempts=3)
    graph = StateGraph(RetrievalState)
    graph.add_node("search_runbooks", search("runbook"), retry_policy=retry)
    graph.add_node("search_incidents", search("incident"), retry_policy=retry)
    graph.add_node("grade_documents", grade, retry_policy=retry)
    graph.add_edge(START, "search_runbooks")
    graph.add_edge(START, "search_incidents")
    graph.add_edge(["search_runbooks", "search_incidents"], "grade_documents")
    graph.add_edge("grade_documents", END)
    return graph.compile()

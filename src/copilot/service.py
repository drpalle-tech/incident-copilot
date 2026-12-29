"""Runs the graph and turns its stream into UI events. Used by the API and the evaluator."""

import logging
import time
from collections.abc import Iterator

from langgraph.types import Command
from opentelemetry import trace

from copilot.config import Settings
from copilot.safety.guard import redact

log = logging.getLogger("copilot.service")
tracer = trace.get_tracer("copilot")


class Conflict(Exception):
    """The thread is not in a state that accepts this request."""


class CopilotService:
    def __init__(self, graph, settings: Settings):
        self.graph = graph
        self.settings = settings

    @staticmethod
    def _config(thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}, "recursion_limit": 30}

    def pending_approval(self, thread_id: str) -> dict | None:
        interrupts = self.graph.get_state(self._config(thread_id)).interrupts
        return interrupts[0].value if interrupts else None

    def ask(self, thread_id: str, question: str) -> Iterator[dict]:
        if self.pending_approval(thread_id):
            raise Conflict("A ticket is waiting for approval. Approve or reject it first.")
        return self._run(thread_id, {"question": redact(question)})

    def resume(self, thread_id: str, approved: bool) -> Iterator[dict]:
        if not self.pending_approval(thread_id):
            raise Conflict("Nothing is waiting for approval.")
        return self._run(thread_id, Command(resume={"approved": approved}))

    def _run(self, thread_id: str, payload) -> Iterator[dict]:
        config = self._config(thread_id)
        started = last = time.perf_counter()
        # Not start_as_current_span: this generator resumes on different worker threads, and a
        # context token cannot be detached from a thread other than the one that attached it
        span = tracer.start_span("copilot.run", attributes={"copilot.thread_id": thread_id})
        try:
            for mode, chunk in self.graph.stream(
                payload, config, stream_mode=["updates", "messages"]
            ):
                if mode == "messages":
                    message, meta = chunk
                    if meta.get("langgraph_node") == "generate" and message.text:
                        yield {"type": "token", "text": message.text}
                    continue
                for node, update in chunk.items():
                    if node == "__interrupt__":
                        continue
                    now = time.perf_counter()
                    ms, last = round((now - last) * 1000), now
                    log.info("thread=%s node=%s ms=%d", thread_id, node, ms)
                    span.add_event(node, {"duration_ms": ms})
                    yield {"type": "step", "node": node, "ms": ms, "detail": _detail(node, update)}
            yield self._final(thread_id, round((time.perf_counter() - started) * 1000))
        finally:
            span.end()

    def _final(self, thread_id: str, ms: int) -> dict:
        state = self.graph.get_state(self._config(thread_id))
        values = state.values
        if state.interrupts:
            kind = {"type": "approval_required", "ticket": state.interrupts[0].value["ticket"]}
        else:
            kind = {"type": "done", "ticket": values.get("ticket")}
        cited = set(values.get("citations", []))
        return {
            **kind,
            "answer": values.get("answer", ""),
            "outcome": values.get("outcome"),
            "sources": [d for d in values.get("documents", []) if d["id"] in cited],
            "ms": ms,
        }


def _detail(node: str, update: dict | None) -> str:
    update = update or {}
    if node == "rewrite_query":
        return update.get("query", "")
    if node == "retrieve":
        return ", ".join(d["id"] for d in update.get("documents", [])) or "nothing relevant"
    if node == "verify":
        return "grounded" if update.get("grounded") else update.get("feedback", "")
    return update.get("outcome") or ""


def create_service(settings: Settings) -> CopilotService:
    from copilot.graph.build import build_graph
    from copilot.providers.checkpoint import checkpointer
    from copilot.providers.models import chat_model
    from copilot.retrieval.factory import retriever
    from copilot.safety.guard import guard
    from copilot.tickets import TicketStore

    graph = build_graph(
        chat_model(settings),
        retriever(settings),
        guard(settings),
        TicketStore(settings.state_dir / "tickets.json"),
        settings,
        checkpointer(settings),
    )
    return CopilotService(graph, settings)

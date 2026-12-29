"""The agent workflow. Every branch and loop is explicit and bounded."""

import hashlib
import re

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, interrupt

from copilot.config import Settings
from copilot.graph import prompts
from copilot.graph.retrieval import build_retrieval_graph, format_passages
from copilot.graph.schemas import Triage, Verdict
from copilot.graph.state import CopilotState
from copilot.retrieval.base import Retriever
from copilot.safety.guard import RuleGuard
from copilot.tickets import TicketDraft, TicketStore

CITATION = re.compile(r"\[([A-Z]+-\d+#\d+)\]")


def build_graph(
    llm: BaseChatModel,
    retriever: Retriever,
    guard: RuleGuard,
    tickets: TicketStore,
    settings: Settings,
    checkpointer: BaseCheckpointSaver,
):
    triager = llm.with_structured_output(Triage)
    verifier = llm.with_structured_output(Verdict)
    ticket_llm = llm.bind_tools([TicketDraft])
    retrieval = build_retrieval_graph(llm, retriever, guard, settings)

    def reply(text: str, outcome: str, question: str) -> dict:
        return {
            "answer": text,
            "outcome": outcome,
            "citations": [],
            "messages": [HumanMessage(question), AIMessage(text)],
        }

    def input_guard(state: CopilotState) -> dict:
        fresh = {
            "documents": [],
            "retrieval_attempts": 0,
            "generation_attempts": 0,
            "answer": "",
            "citations": [],
            "feedback": "",
            "grounded": False,
            "outcome": None,
            "wants_ticket": False,
            "ticket_draft": None,
            "ticket": None,
        }
        if guard.is_attack(state["question"]):
            # Deliberately not added to memory, so it cannot influence later turns
            return {**fresh, "answer": prompts.BLOCKED, "outcome": "blocked"}
        return fresh

    def rewrite_query(state: CopilotState) -> dict:
        hint = ""
        if state["retrieval_attempts"]:
            hint = prompts.RETRY_HINT.format(query=state["query"])
        history = state.get("messages", [])[-settings.history_turns * 2 :]
        triage = triager.invoke(
            [
                SystemMessage(prompts.TRIAGE.format(retry_hint=hint)),
                *history,
                HumanMessage(state["question"]),
            ]
        )
        if triage.category == "out_of_scope" and not state["retrieval_attempts"]:
            return reply(prompts.OUT_OF_SCOPE, "out_of_scope", state["question"])
        return {
            "query": triage.search_query or state["question"],
            "wants_ticket": triage.wants_ticket or state["wants_ticket"],
        }

    def retrieve(state: CopilotState) -> dict:
        result = retrieval.invoke({"question": state["query"], "query": state["query"]})
        return {
            "documents": result["documents"],
            "retrieval_attempts": state["retrieval_attempts"] + 1,
        }

    def generate(state: CopilotState) -> dict:
        feedback = ""
        if state["feedback"]:
            feedback = f"Your previous answer was rejected: {state['feedback']}. Fix that."
        history = state.get("messages", [])[-settings.history_turns * 2 :]
        response = llm.invoke(
            [
                SystemMessage(
                    prompts.ANSWER.format(
                        feedback=feedback, passages=format_passages(state["documents"])
                    )
                ),
                *history,
                HumanMessage(state["question"]),
            ]
        )
        return {"answer": response.text, "generation_attempts": state["generation_attempts"] + 1}

    def verify(state: CopilotState) -> dict:
        known = {d["id"] for d in state["documents"]}
        cited = list(dict.fromkeys(CITATION.findall(state["answer"])))
        # Cheap deterministic check first; the model judge only runs if citations are real
        if not cited:
            return {"grounded": False, "feedback": "it cited no passages"}
        if unknown := [c for c in cited if c not in known]:
            return {
                "grounded": False,
                "feedback": f"it cited passages that do not exist: {unknown}",
            }
        verdict = verifier.invoke(
            prompts.VERIFY.format(
                passages=format_passages(state["documents"]), answer=state["answer"]
            )
        )
        return {"grounded": verdict.grounded, "citations": cited, "feedback": verdict.problem}

    def finalize(state: CopilotState) -> dict:
        return {
            "outcome": "answered",
            "messages": [HumanMessage(state["question"]), AIMessage(state["answer"])],
        }

    def escalate(state: CopilotState) -> dict:
        return reply(prompts.ESCALATE, "escalated", state["question"])

    def draft_ticket(state: CopilotState) -> dict:
        response = ticket_llm.invoke(
            prompts.TICKET.format(question=state["question"], answer=state["answer"])
        )
        if response.tool_calls:
            draft = TicketDraft.model_validate(response.tool_calls[0]["args"])
        else:  # some small models answer in text instead of calling the tool
            draft = TicketDraft(
                title=state["question"][:100], severity="sev3", description=state["answer"]
            )
        return {"ticket_draft": draft.model_dump()}

    def approval(state: CopilotState) -> dict:
        # interrupt() checkpoints the run and stops. This node re-runs from the top on resume,
        # so it must have no side effects; the ticket is created in the next node.
        decision = interrupt({"type": "approve_ticket", "ticket": state["ticket_draft"]})
        if decision.get("approved") is True:
            return {}
        return {"ticket_draft": None, "messages": [AIMessage("Ticket creation was declined.")]}

    def create_ticket(state: CopilotState, config: RunnableConfig) -> dict:
        seed = f"{config['configurable']['thread_id']}:{len(state['messages'])}"
        ticket_id = "INC-" + hashlib.sha256(seed.encode()).hexdigest()[:8].upper()
        ticket = tickets.create(ticket_id, TicketDraft.model_validate(state["ticket_draft"]))
        return {"ticket": ticket, "messages": [AIMessage(f"Created ticket {ticket_id}.")]}

    def after_guard(state):
        return END if state["outcome"] == "blocked" else "rewrite_query"

    def after_rewrite(state):
        return END if state.get("outcome") else "retrieve"

    def after_retrieve(state):
        if state["documents"]:
            return "generate"
        if state["retrieval_attempts"] < settings.max_retrieval_attempts:
            return "rewrite_query"
        return "escalate"

    def after_verify(state):
        if state["grounded"]:
            return "finalize"
        if state["generation_attempts"] < settings.max_generation_attempts:
            return "generate"
        return "escalate"

    def after_finalize(state):
        return "draft_ticket" if state["wants_ticket"] else END

    def after_approval(state):
        return "create_ticket" if state["ticket_draft"] else END

    retry = RetryPolicy(max_attempts=3)
    graph = StateGraph(CopilotState)
    graph.add_node("input_guard", input_guard, retry_policy=retry)
    graph.add_node("rewrite_query", rewrite_query, retry_policy=retry)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate, retry_policy=retry)
    graph.add_node("verify", verify, retry_policy=retry)
    graph.add_node("finalize", finalize)
    graph.add_node("escalate", escalate)
    graph.add_node("draft_ticket", draft_ticket, retry_policy=retry)
    graph.add_node("approval", approval)
    graph.add_node("create_ticket", create_ticket)

    graph.add_edge(START, "input_guard")
    graph.add_conditional_edges("input_guard", after_guard, ["rewrite_query", END])
    graph.add_conditional_edges("rewrite_query", after_rewrite, ["retrieve", END])
    graph.add_conditional_edges(
        "retrieve", after_retrieve, ["generate", "rewrite_query", "escalate"]
    )
    graph.add_edge("generate", "verify")
    graph.add_conditional_edges("verify", after_verify, ["finalize", "generate", "escalate"])
    graph.add_conditional_edges("finalize", after_finalize, ["draft_ticket", END])
    graph.add_edge("escalate", END)
    graph.add_edge("draft_ticket", "approval")
    graph.add_conditional_edges("approval", after_approval, ["create_ticket", END])
    graph.add_edge("create_ticket", END)
    return graph.compile(checkpointer=checkpointer)

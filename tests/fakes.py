"""Scripted stand-ins so every graph branch is tested offline and deterministically."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from copilot.graph.schemas import Grades, Triage, Verdict
from copilot.retrieval.base import Chunk

DOC = Chunk(
    id="RB-001#1",
    source="runbook",
    title="Checkout 503",
    section="Remediation",
    content="Shift traffic back to the previous revision.",
    score=1.0,
)
GOOD_ANSWER = "Shift traffic back to the previous revision [RB-001#1]."


class _Scripted:
    def __init__(self, values: list):
        self.values = values
        self.calls = 0

    def invoke(self, *_args, **_kwargs):
        value = self.values[min(self.calls, len(self.values) - 1)]  # last value repeats
        self.calls += 1
        return value


class FakeLLM:
    def __init__(self, triage=None, grades=None, answers=None, verdicts=None, tool_args=None):
        self.scripts = {
            Triage: _Scripted(
                [
                    triage
                    or Triage(
                        category="incident_question",
                        search_query="checkout 503",
                        wants_ticket=False,
                    )
                ]
            ),
            Grades: _Scripted(grades or [Grades(relevant_ids=[DOC["id"]])]),
            Verdict: _Scripted(verdicts or [Verdict(grounded=True)]),
        }
        self.answers = _Scripted([AIMessage(a) for a in (answers or [GOOD_ANSWER])])
        self.tool_args = tool_args

    def with_structured_output(self, schema):
        return self.scripts[schema]

    def bind_tools(self, _tools):
        calls = []
        if self.tool_args:
            calls = [{"name": "TicketDraft", "args": self.tool_args, "id": "call-1"}]
        return _Scripted([AIMessage("", tool_calls=calls)])

    def invoke(self, *args, **kwargs):
        return self.answers.invoke(*args, **kwargs)


class FakeRetriever:
    def __init__(self, docs: list[Chunk] | None = None):
        self.docs = [DOC] if docs is None else docs
        self.queries: list[str] = []

    def search(self, query, source, k):
        self.queries.append(query)
        return [d for d in self.docs if d["source"] == source][:k]


class StreamingFake(FakeLLM):
    """Uses a real LangChain fake chat model for the answer, so token streaming is exercised."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.model = GenericFakeChatModel(messages=iter([AIMessage(GOOD_ANSWER)]))

    def invoke(self, *args, **kwargs):
        return self.model.invoke(*args, **kwargs)

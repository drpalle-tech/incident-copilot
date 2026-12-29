import pytest
from fakes import FakeLLM, FakeRetriever
from langgraph.checkpoint.memory import InMemorySaver

from copilot.config import Settings
from copilot.graph.build import build_graph
from copilot.safety.guard import RuleGuard
from copilot.service import CopilotService
from copilot.tickets import TicketStore


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, profile="local", state_dir=tmp_path, api_key="")


@pytest.fixture
def make_service(settings):
    def make(llm=None, retriever=None):
        graph = build_graph(
            llm or FakeLLM(),
            retriever or FakeRetriever(),
            RuleGuard(),
            TicketStore(settings.state_dir / "tickets.json"),
            settings,
            InMemorySaver(),
        )
        return CopilotService(graph, settings)

    return make

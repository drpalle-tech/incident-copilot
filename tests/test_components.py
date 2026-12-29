from pathlib import Path

import httpx
import pytest
from fakes import DOC, FakeLLM
from fastapi.testclient import TestClient

from copilot.api.app import create_app
from copilot.ingestion.azure_index import document_key, index_definition
from copilot.ingestion.chunking import Document, chunk_document
from copilot.retrieval.azure_search import AzureSearchRetriever
from copilot.retrieval.local import LocalHybridRetriever
from copilot.safety.guard import PromptShieldGuard

ROOT = Path(__file__).parent.parent


class WordEmbeddings:
    words = ["redis", "memory", "certificate", "503"]

    def embed_query(self, text):
        return [float(text.lower().count(w)) for w in self.words]


def test_every_knowledge_file_chunks_with_unique_ids():
    chunks = []
    for path in (ROOT / "data").glob("*/*.md"):
        doc = Document(f"{path.parent.name}/{path.name}", path.read_text(encoding="utf-8"))
        chunks += chunk_document(doc)
    ids = [c["id"] for c in chunks]
    assert len(ids) == len(set(ids)) == 44


def test_hybrid_retrieval_ranks_and_filters(tmp_path):
    import json

    records = []
    for doc_id, source, content in [
        ("RB-1#1", "runbook", "redis memory eviction"),
        ("RB-2#1", "runbook", "certificate renewal"),
        ("INC-1#1", "incident", "redis memory incident"),
    ]:
        records.append(
            {
                "id": doc_id,
                "source": source,
                "title": "t",
                "section": "s",
                "content": content,
                "vector": WordEmbeddings().embed_query(content),
            }
        )
    index = tmp_path / "index.json"
    index.write_text(json.dumps(records))
    hits = LocalHybridRetriever(index, WordEmbeddings()).search("redis memory", "runbook", 2)
    assert [h["id"] for h in hits] == ["RB-1#1", "RB-2#1"]


def test_azure_search_sends_hybrid_semantic_query():
    class Client:
        def search(self, **kwargs):
            self.kwargs = kwargs
            return [
                {
                    "citation_id": DOC["id"],
                    "title": "t",
                    "section": "s",
                    "content": "c",
                    "@search.score": 1.0,
                    "@search.reranker_score": 3.2,
                }
            ]

    client = Client()
    hits = AzureSearchRetriever(client, WordEmbeddings()).search("redis", "incident", 4)
    assert client.kwargs["search_text"] == "redis"
    assert client.kwargs["query_type"] == "semantic"
    assert client.kwargs["filter"] == "source eq 'incident'"
    assert client.kwargs["vector_queries"][0].fields == "vector"
    assert hits[0]["score"] == 3.2


def test_azure_index_definition():
    index = index_definition("kb", 1536)
    assert index.fields[-1].vector_search_dimensions == 1536
    assert "#" not in document_key("RB-001#1")


def test_prompt_shield_detects_and_fails_closed():
    def handler(request):
        assert request.url.path.endswith("/contentsafety/text:shieldPrompt")
        return httpx.Response(200, json={"userPromptAnalysis": {"attackDetected": True}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert PromptShieldGuard("https://x", lambda: "t", client).is_attack("subtle attack")

    broken = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(httpx.HTTPStatusError):
        PromptShieldGuard("https://x", lambda: "t", broken).is_attack("hello")


def test_api_auth_streaming_and_errors(make_service, settings):
    settings.api_key = "k"
    settings.web_dir = ROOT / "web"
    body = {"thread_id": "thread-0001", "message": "503"}
    with TestClient(create_app(settings, make_service(FakeLLM()))) as client:
        assert client.get("/healthz").json()["status"] == "ok"
        assert client.get("/").status_code == 200
        assert client.post("/api/chat", json=body).status_code == 401
        headers = {"X-API-Key": "k"}
        response = client.post("/api/chat", json=body, headers=headers)
        assert '"type": "done"' in response.text
        approve = {"thread_id": "thread-0001", "approved": True}
        assert client.post("/api/approve", json=approve, headers=headers).status_code == 409


def test_azure_profile_refuses_to_start_without_api_key(settings):
    settings.profile = "azure"
    with pytest.raises(RuntimeError):
        create_app(settings)

"""Azure AI Search: keyword (BM25) + vector (HNSW) hybrid query, reranked by the semantic ranker."""

from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from langchain_core.embeddings import Embeddings

from copilot.retrieval.base import Chunk, Source

SEMANTIC_CONFIG = "default"


class AzureSearchRetriever:
    def __init__(self, client: SearchClient, embeddings: Embeddings):
        self.client = client
        self.embeddings = embeddings

    def search(self, query: str, source: Source, k: int) -> list[Chunk]:
        results = self.client.search(
            search_text=query,
            vector_queries=[
                VectorizedQuery(
                    vector=self.embeddings.embed_query(query),
                    k_nearest_neighbors=50,
                    fields="vector",
                )
            ],
            filter=f"source eq '{source}'",  # `source` is a closed Literal, never user text
            query_type="semantic",
            semantic_configuration_name=SEMANTIC_CONFIG,
            select=["citation_id", "title", "section", "content"],
            top=k,
        )
        return [
            Chunk(
                id=r["citation_id"],
                source=source,
                title=r["title"],
                section=r["section"],
                content=r["content"],
                score=r.get("@search.reranker_score") or r["@search.score"],
            )
            for r in results
        ]

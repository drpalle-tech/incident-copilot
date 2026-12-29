"""Offline hybrid search: BM25 + cosine similarity merged with Reciprocal Rank Fusion.

This mirrors what Azure AI Search does for a hybrid query, minus the semantic reranker.
"""

import json
import math
import re
from pathlib import Path

from langchain_core.embeddings import Embeddings
from rank_bm25 import BM25Okapi

from copilot.retrieval.base import Chunk, Source

RRF_K = 60


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class LocalHybridRetriever:
    def __init__(self, index_path: Path, embeddings: Embeddings):
        if not index_path.exists():
            raise FileNotFoundError(f"{index_path} not found. Run: python -m copilot.ingestion")
        self.records = json.loads(index_path.read_text(encoding="utf-8"))
        self.embeddings = embeddings

    def search(self, query: str, source: Source, k: int) -> list[Chunk]:
        pool = [r for r in self.records if r["source"] == source]
        if not pool:
            return []
        bm25 = BM25Okapi([tokenize(f"{r['title']} {r['section']} {r['content']}") for r in pool])
        keyword = bm25.get_scores(tokenize(query))
        query_vector = self.embeddings.embed_query(query)
        vector = [cosine(query_vector, r["vector"]) for r in pool]

        fused = [0.0] * len(pool)
        for scores in (keyword, vector):
            ranked = sorted(range(len(pool)), key=lambda i: scores[i], reverse=True)
            for rank, i in enumerate(ranked):
                fused[i] += 1.0 / (RRF_K + rank + 1)

        best = sorted(range(len(pool)), key=lambda i: fused[i], reverse=True)[:k]
        return [
            Chunk(
                id=pool[i]["id"],
                source=source,
                title=pool[i]["title"],
                section=pool[i]["section"],
                content=pool[i]["content"],
                score=round(fused[i], 5),
            )
            for i in best
        ]

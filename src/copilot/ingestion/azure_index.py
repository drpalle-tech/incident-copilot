"""Create or update the Azure AI Search index and upload chunks."""

import base64

from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchIndex,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    VectorSearch,
    VectorSearchProfile,
)

from copilot.config import Settings
from copilot.retrieval.azure_search import SEMANTIC_CONFIG


def index_definition(name: str, dimensions: int) -> SearchIndex:
    text = "Edm.String"
    fields = [
        SearchField(name="key", type=text, key=True),
        SearchField(name="citation_id", type=text, filterable=True),
        SearchField(name="source", type=text, filterable=True),
        SearchField(name="title", type=text, searchable=True),
        SearchField(name="section", type=text, searchable=True),
        SearchField(name="content", type=text, searchable=True),
        SearchField(
            name="vector",
            type="Collection(Edm.Single)",
            searchable=True,
            vector_search_dimensions=dimensions,
            vector_search_profile_name="hnsw",
        ),
    ]
    return SearchIndex(
        name=name,
        fields=fields,
        vector_search=VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="hnsw-config")],
            profiles=[VectorSearchProfile(name="hnsw", algorithm_configuration_name="hnsw-config")],
        ),
        semantic_search=SemanticSearch(
            configurations=[
                SemanticConfiguration(
                    name=SEMANTIC_CONFIG,
                    prioritized_fields=SemanticPrioritizedFields(
                        title_field=SemanticField(field_name="title"),
                        content_fields=[SemanticField(field_name="content")],
                        keywords_fields=[SemanticField(field_name="section")],
                    ),
                )
            ]
        ),
    )


def document_key(citation_id: str) -> str:
    """Search keys cannot contain '#', so encode the citation id."""
    return base64.urlsafe_b64encode(citation_id.encode()).decode().rstrip("=")


def publish(settings: Settings, records: list[dict]) -> None:
    if not records:
        raise ValueError("No documents to index. Upload them first with --upload.")
    credential = DefaultAzureCredential()
    SearchIndexClient(settings.azure_search_endpoint, credential).create_or_update_index(
        index_definition(settings.azure_search_index, len(records[0]["vector"]))
    )
    documents = [{"key": document_key(r["id"]), "citation_id": r.pop("id"), **r} for r in records]
    results = SearchClient(
        settings.azure_search_endpoint, settings.azure_search_index, credential
    ).merge_or_upload_documents(documents)
    failed = [r.key for r in results if not r.succeeded]
    if failed:
        raise RuntimeError(f"Failed to index: {failed}")

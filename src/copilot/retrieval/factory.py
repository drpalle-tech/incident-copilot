from copilot.config import Settings
from copilot.providers.models import embedding_model
from copilot.retrieval.base import Retriever


def retriever(settings: Settings) -> Retriever:
    embeddings = embedding_model(settings)
    if settings.profile == "azure":
        from azure.identity import DefaultAzureCredential
        from azure.search.documents import SearchClient

        from copilot.retrieval.azure_search import AzureSearchRetriever

        client = SearchClient(
            settings.azure_search_endpoint, settings.azure_search_index, DefaultAzureCredential()
        )
        return AzureSearchRetriever(client, embeddings)

    from copilot.retrieval.local import LocalHybridRetriever

    return LocalHybridRetriever(settings.state_dir / "index.json", embeddings)

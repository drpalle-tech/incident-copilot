"""Chat and embedding models. Both profiles return LangChain interfaces, so the graph is unaware."""

from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from copilot.config import Settings


@lru_cache
def _token_provider():
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider

    return get_bearer_token_provider(
        DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
    )


def _v1_url(settings: Settings) -> str:
    """Azure OpenAI v1 API: the standard OpenAI client, no api-version, Entra ID tokens."""
    return f"{settings.azure_openai_endpoint.rstrip('/')}/openai/v1/"


def chat_model(settings: Settings) -> BaseChatModel:
    if settings.profile == "azure":
        from langchain_openai import ChatOpenAI

        # No temperature: reasoning models such as gpt-5-mini only accept the default
        return ChatOpenAI(
            base_url=_v1_url(settings),
            api_key=_token_provider(),
            model=settings.azure_openai_chat_deployment,
            max_retries=3,  # honours Retry-After on 429 throttling
            timeout=60,
        )
    from langchain_ollama import ChatOllama

    return ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_chat_model,
        temperature=0,
        num_ctx=8192,
    )


def embedding_model(settings: Settings) -> Embeddings:
    if settings.profile == "azure":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(
            base_url=_v1_url(settings),
            api_key=_token_provider(),
            model=settings.azure_openai_embed_deployment,
        )
    from langchain_ollama import OllamaEmbeddings

    return OllamaEmbeddings(base_url=settings.ollama_base_url, model=settings.ollama_embed_model)

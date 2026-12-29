"""All settings come from environment variables (or .env). No secrets in code."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    profile: Literal["local", "azure"] = "local"
    api_key: str = ""

    data_dir: Path = Path("data")
    state_dir: Path = Path(".data")
    web_dir: Path = Path("web")

    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "qwen2.5:7b"
    ollama_embed_model: str = "nomic-embed-text"

    azure_openai_endpoint: str = ""
    azure_openai_chat_deployment: str = ""
    azure_openai_embed_deployment: str = ""
    azure_search_endpoint: str = ""
    azure_search_index: str = "incident-knowledge"
    azure_storage_account_url: str = ""
    azure_storage_container: str = "knowledge"
    cosmosdb_endpoint: str = ""
    cosmosdb_database: str = "copilot"
    cosmosdb_container: str = "checkpoints"
    azure_content_safety_endpoint: str = ""
    applicationinsights_connection_string: str = ""

    # Graph behaviour
    top_k: int = 4
    max_retrieval_attempts: int = 3  # first try plus two query rewrites
    max_generation_attempts: int = 2
    history_turns: int = 6


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Conversation state: memory across turns, and resuming interrupted runs."""

import sqlite3

from langgraph.checkpoint.base import BaseCheckpointSaver

from copilot.config import Settings


def checkpointer(settings: Settings) -> BaseCheckpointSaver:
    if settings.profile == "azure":
        from langchain_azure_cosmosdb import CosmosDBSaverSync

        return CosmosDBSaverSync(
            settings.cosmosdb_database,
            settings.cosmosdb_container,
            endpoint=settings.cosmosdb_endpoint,
        )
    from langgraph.checkpoint.sqlite import SqliteSaver

    settings.state_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.state_dir / "checkpoints.db", check_same_thread=False)
    return SqliteSaver(connection)

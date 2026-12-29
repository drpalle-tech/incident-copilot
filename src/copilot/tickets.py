"""Ticket creation, the only side effect. Swap this for Azure DevOps or ServiceNow in production."""

import json
import threading
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class TicketDraft(BaseModel):
    """Create an incident ticket for the on-call team."""

    title: str = Field(description="Short summary of the problem")
    severity: Literal["sev1", "sev2", "sev3", "sev4"]
    description: str = Field(description="Symptoms, likely cause and suggested next steps")


class TicketStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()

    def create(self, ticket_id: str, draft: TicketDraft) -> dict:
        """Idempotent on ticket_id, so a replayed graph step cannot open a duplicate."""
        with self._lock:
            tickets = json.loads(self.path.read_text("utf-8")) if self.path.exists() else {}
            if ticket_id not in tickets:
                tickets[ticket_id] = {"id": ticket_id, **draft.model_dump()}
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(json.dumps(tickets, indent=2), encoding="utf-8")
            return tickets[ticket_id]

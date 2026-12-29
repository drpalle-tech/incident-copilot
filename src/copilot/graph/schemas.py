"""Structured outputs. The model must answer in these shapes, so routing never parses free text."""

from typing import Literal

from pydantic import BaseModel, Field


class Triage(BaseModel):
    category: Literal["incident_question", "out_of_scope"] = Field(
        description="incident_question for anything about production systems, errors, "
        "operations, past incidents or raising a ticket"
    )
    search_query: str = Field(description="Standalone search query resolving pronouns from history")
    wants_ticket: bool = Field(description="True only if the user asks to raise or open a ticket")


class Grades(BaseModel):
    relevant_ids: list[str] = Field(description="Ids of passages that help answer the question")


class Verdict(BaseModel):
    grounded: bool = Field(description="True if every claim is supported by the passages")
    problem: str = Field(default="", description="The unsupported claim, if any")

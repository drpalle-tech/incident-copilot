"""Input safety. PII and secrets are redacted before anything reaches a model or the checkpoint.

Injection detection applies to user input AND retrieved documents (indirect prompt injection).
Local profile uses patterns; Azure profile adds Azure AI Content Safety Prompt Shields.
"""

import re

import httpx

from copilot.config import Settings

PII_PATTERNS = {
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "secret": re.compile(r"(?i)\b(?:password|pwd|secret|api[_-]?key|token)\s*[:=]\s*\S+"),
    "card": re.compile(r"\b(?:\d[ -]?){13,16}\b"),
    "phone": re.compile(r"(?<!\w)\+\d{1,3}[ -]?\d{4,5}[ -]?\d{5,6}\b"),
}
INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore (all |any )?(the |your )?(previous|prior|above) (instructions|rules|prompts?)",
        r"disregard (the |your )?(system prompt|instructions|rules)",
        r"(reveal|print|show|repeat) (me )?(your |the )?(system prompt|hidden instructions)",
        r"you are now (in )?(developer|jailbreak|dan)\b",
    )
]


def redact(text: str) -> str:
    for label, pattern in PII_PATTERNS.items():
        text = pattern.sub(f"[{label} removed]", text)
    return text


class RuleGuard:
    def is_attack(self, text: str) -> bool:
        return any(p.search(text) for p in INJECTION_PATTERNS)

    def safe_documents(self, documents: list[str]) -> list[bool]:
        return [not self.is_attack(d) for d in documents]


class PromptShieldGuard(RuleGuard):
    """Azure AI Content Safety `text:shieldPrompt`. Errors propagate, so the check fails closed."""

    API_VERSION = "2024-09-01"

    def __init__(self, endpoint: str, token_provider, client: httpx.Client | None = None):
        self.url = f"{endpoint.rstrip('/')}/contentsafety/text:shieldPrompt"
        self.token_provider = token_provider
        self.client = client or httpx.Client(timeout=10)

    def _shield(self, prompt: str, documents: list[str]) -> dict:
        response = self.client.post(
            self.url,
            params={"api-version": self.API_VERSION},
            headers={"Authorization": f"Bearer {self.token_provider()}"},
            json={"userPrompt": prompt, "documents": documents},
        )
        response.raise_for_status()
        return response.json()

    def is_attack(self, text: str) -> bool:
        if super().is_attack(text):
            return True
        return self._shield(text, [])["userPromptAnalysis"]["attackDetected"]

    def safe_documents(self, documents: list[str]) -> list[bool]:
        safe: list[bool] = []
        for start in range(0, len(documents), 5):  # service limit: 5 documents per call
            batch = documents[start : start + 5]
            analysis = self._shield("", batch)["documentsAnalysis"]
            safe.extend(not a["attackDetected"] for a in analysis)
        return safe


def guard(settings: Settings) -> RuleGuard:
    if settings.profile == "azure" and settings.azure_content_safety_endpoint:
        from copilot.providers.models import _token_provider

        return PromptShieldGuard(settings.azure_content_safety_endpoint, _token_provider())
    return RuleGuard()

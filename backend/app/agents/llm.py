"""Provider-agnostic LLM client (Anthropic Claude, OpenAI) with graceful offline fallback.

Every agent works fully offline through its deterministic rule engine. When a provider is
configured, the LLM *augments* the result (better narrative, extraction, routing). Safety-critical
checks (allergies, interactions, triage red flags, critical labs) always run deterministically.
"""
import json
import logging
import re

import httpx

from ..config import settings

log = logging.getLogger("klinexa.llm")

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-4.1"}

CLINICAL_SYSTEM = (
    "You are Klinexa, a clinical assistant embedded in a healthcare ERP used by licensed clinicians "
    "in Serbia and the EU. Be accurate, concise and conservative. Never invent patient data. "
    "Flag uncertainty. Your output supports, and never replaces, clinical judgement."
)


class LLMClient:
    def __init__(self, provider: str | None = None, model: str | None = None):
        self.provider = (provider or settings.LLM_PROVIDER).lower()
        self.model = model or settings.LLM_MODEL or DEFAULT_MODELS.get(self.provider, "")

    @property
    def enabled(self) -> bool:
        if self.provider == "anthropic":
            return bool(settings.ANTHROPIC_API_KEY)
        if self.provider == "openai":
            return bool(settings.OPENAI_API_KEY)
        return False

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}" if self.enabled else "offline"

    def complete(self, prompt: str, system: str = CLINICAL_SYSTEM, max_tokens: int = 1500) -> str | None:
        if not self.enabled:
            return None
        try:
            if self.provider == "anthropic":
                r = httpx.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
                             "content-type": "application/json"},
                    json={"model": self.model, "max_tokens": max_tokens, "system": system,
                          "messages": [{"role": "user", "content": prompt}]},
                    timeout=60,
                )
                r.raise_for_status()
                return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
            if self.provider == "openai":
                r = httpx.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={"model": self.model, "max_tokens": max_tokens,
                          "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
                    timeout=60,
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            log.warning("LLM call failed, falling back to offline engine: %s", exc)
        return None

    def complete_json(self, prompt: str, system: str = CLINICAL_SYSTEM, max_tokens: int = 1500) -> dict | None:
        text = self.complete(prompt + "\n\nRespond with a single valid JSON object only, no prose.", system, max_tokens)
        if not text:
            return None
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None

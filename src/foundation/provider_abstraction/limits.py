"""Output limits that depend on who serves the model (issue #141)."""

from __future__ import annotations

from urllib.parse import urlparse

# Some OpenAI-compatible servers reject a larger value, and some cut the answer
# very short when none is given.
COMPATIBLE_MAX_OUTPUT_TOKENS: int = 8000


def is_openai_endpoint(base_url: str | None) -> bool:
    """True for OpenAI itself, where the model's own output limit should apply."""
    return not base_url or urlparse(base_url).hostname == "api.openai.com"


def openai_output_limit(base_url: str | None, wanted: int = COMPATIBLE_MAX_OUTPUT_TOKENS) -> dict[str, int]:
    """Keyword arguments for chat.completions.create."""
    if is_openai_endpoint(base_url):
        return {}
    return {"max_completion_tokens": min(wanted, COMPATIBLE_MAX_OUTPUT_TOKENS)}

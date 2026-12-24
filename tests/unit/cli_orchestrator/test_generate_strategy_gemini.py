"""Issue #2 — Gemini strategy generation: truncation, reasoning leak, retry."""

from __future__ import annotations

import argparse
from types import SimpleNamespace

import pytest

from src.orchestration.cli import generate_strategy as gs

GOOD = "```python\ndef decide(game_state, player_state, history):\n    return Hold()\n```"
SNIPPET = "Maybe `2.0`? ```python\nelse:\n    fx = 1\n```"


def _install_fake_client(monkeypatch, responses, seen):
    from google import genai

    class _Models:
        async def generate_content(self, *, model, contents, config):
            seen.append(SimpleNamespace(model=model, contents=contents, config=config))
            return responses.pop(0)

    class _Client:
        def __init__(self, api_key):
            self.aio = SimpleNamespace(models=_Models())

    monkeypatch.setattr(genai, "Client", _Client)


def _response(text, finish="STOP", thoughts=0):
    from google.genai import types
    return SimpleNamespace(
        text=text,
        candidates=[SimpleNamespace(finish_reason=types.FinishReason[finish])],
        usage_metadata=SimpleNamespace(
            prompt_token_count=10, candidates_token_count=20, thoughts_token_count=thoughts),
    )


def _args(tmp_path):
    return argparse.Namespace(
        prompt="press high", provider="gemini", model="gemini-3.1-pro-preview",
        data_dir=str(tmp_path), language="python", provider_type=None, base_url=None)


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setattr(gs, "_resolve_api_key", lambda provider, data_dir: "k")


async def test_no_output_cap_is_sent(monkeypatch, tmp_path):
    seen = []
    _install_fake_client(monkeypatch, [_response(GOOD)], seen)
    result = await gs._generate(_args(tmp_path))
    assert result["ok"] is True
    assert seen[0].config.max_output_tokens is None
    assert seen[0].config.automatic_function_calling.disable is True


async def test_truncated_output_names_the_cause(monkeypatch, tmp_path):
    seen = []
    cut = [_response("def dec", "MAX_TOKENS", thoughts=60000) for _ in range(2)]
    _install_fake_client(monkeypatch, cut, seen)
    result = await gs._generate(_args(tmp_path))
    assert result["ok"] is False
    assert "truncated" in result["error"]
    assert "thinking=60000" in result["error"]


async def test_retry_after_reasoning_leak_adds_format_reminder(monkeypatch, tmp_path):
    seen = []
    _install_fake_client(monkeypatch, [_response(SNIPPET), _response(GOOD)], seen)
    result = await gs._generate(_args(tmp_path))
    assert result["ok"] is True
    assert "previous reply" not in seen[0].contents
    assert "previous reply" in seen[1].contents


@pytest.mark.parametrize("bad,reason", [
    ("def decide(game_state, player_state, history):\n    return Hold(", "SyntaxError"),
    ("def decide(game_state, player_state, history):\n    return Move(math.pi, 0.0, 1.0)",
     "name 'math' is not defined"),
])
async def test_rejected_code_is_sent_back_with_the_reason(monkeypatch, tmp_path, bad, reason):
    seen = []
    _install_fake_client(monkeypatch, [_response(f"```python\n{bad}\n```"), _response(GOOD)], seen)
    result = await gs._generate(_args(tmp_path))
    assert result["ok"] is True
    retry = seen[1].contents
    assert retry.startswith(seen[0].contents)          # the rules stay in the prompt
    assert reason in retry and bad in retry


@pytest.mark.asyncio
@pytest.mark.parametrize("base_url, expected", [
    (None, None), ("https://api.openai.com/v1", None), ("http://localhost:11434/v1", 8000),
])
async def test_openai_gets_no_cap_and_compatible_servers_do(monkeypatch, base_url, expected):
    """Issue #141: 8,000 tokens cut detailed strategies short."""
    import types

    import openai
    seen = {}

    async def create(**kwargs):
        seen.update(kwargs)
        message = types.SimpleNamespace(content="half a strat")
        return types.SimpleNamespace(usage=None, choices=[
            types.SimpleNamespace(message=message, finish_reason=seen.get("finish", "length"))])

    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: client)
    with pytest.raises(RuntimeError, match="output limit"):
        await gs._call_openai("prompt", "some-model", "k", base_url=base_url)
    assert seen.get("max_completion_tokens") == expected

"""agent-pitch generate-strategy — standalone strategy generation for the UI.

Spawned as a subprocess by ``POST /api/strategies/generate`` so the HTTP
layer stays isolated from simulation modules (ADR-0006). Returns the
generated, sandbox-validated code on stdout — does NOT write to disk.
The HTTP caller forwards the code to the UI; the user picks a final name
and saves via the existing ``POST /api/strategies`` endpoint.

Output schema (single line on stdout):
    {"ok": true,  "code": str, "template_version": str}
    {"ok": false, "error": str}

Exit code: 0 on success, 1 on any failure (the JSON line carries detail).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Optional

from src.foundation.code_generation_pipeline.extraction import extract_decide_code
from src.foundation.provider_abstraction.limits import openai_output_limit
from src.foundation.sandbox import ExecutionStatus, RestrictedPythonSandbox
from src.foundation.system_prompt_builder import build_generation_prompt, load_templates
from src.secrets_store import get_api_key


# Reasoning models (gpt-5.x, o1, o3) routinely take 1–3 minutes on complex
# prompts. Old chat models return in seconds. We size for the slow case so
# users with newer models don't see spurious timeouts. Retrying after a real
# timeout is pointless (the next attempt will also be slow), so attempts is
# kept low — the retry exists only to catch transient extract/compile errors,
# not slow LLMs.
_MAX_RETRIES = 2
_LLM_TIMEOUT_S = 180.0  # Per-attempt; total subprocess budget ≈ 360s + overhead.

_log = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────
# CLI parsing
# ──────────────────────────────────────────────────────────────────────────


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agent-pitch generate-strategy",
        description="Generate a single strategy via LLM, sandbox-validate, return the code.",
    )
    p.add_argument("--prompt", required=True, help="User intent — natural-language guidance for the LLM")
    p.add_argument("--provider", required=True, help="Provider name (built-in: openai/anthropic/gemini, or custom)")
    p.add_argument("--model", required=True, help="Provider-specific model id (e.g. gpt-4o, claude-sonnet-4-6)")
    p.add_argument("--data-dir", required=True, help="Path to data directory (used to read .secrets.json)")
    p.add_argument("--language", default="python", choices=["python", "javascript", "rust", "tactic"],
                   help="Target language for the generated strategy; tactic: a description in YAML instead of code")
    p.add_argument("--provider-type", default=None, help="Provider type for custom providers (e.g., openai_compatible)")
    p.add_argument("--base-url", default=None, help="Custom API endpoint URL for OpenAI-compatible providers")
    return p


# ──────────────────────────────────────────────────────────────────────────
# Key resolution — env var > <data-dir>/.secrets.json (mirrors ADR-0020)
# ──────────────────────────────────────────────────────────────────────────


def _resolve_api_key(provider: str, data_dir: Path) -> Optional[str]:
    """Thin wrapper over the shared `secrets_store.get_api_key` adding a
    diagnostic log line so failures are debuggable from subprocess stderr.

    Precedence (per ADR-0020): env var > <data-dir>/.secrets.json.
    """
    key = get_api_key(data_dir, provider)
    if key:
        _log.info("generate-strategy: %s key resolved", provider)
    else:
        secrets_path = (data_dir / ".secrets.json").resolve()
        _log.info("generate-strategy: %s key NOT resolved (env unset; checked %s, exists=%s)",
                  provider, secrets_path, secrets_path.exists())
    return key


# ──────────────────────────────────────────────────────────────────────────
# Provider calls — direct SDK use, no PAL (PAL requires MatchConfig)
# ──────────────────────────────────────────────────────────────────────────


# Output limits. A detailed strategy is 7,000-10,000 tokens, and reasoning
# models spend part of the budget on thinking before they write it (issue #141).
# Anthropic requires a limit; its SDK refuses much more without streaming.
_ANTHROPIC_MAX_OUTPUT_TOKENS = 20_000


# Appended to the prompt when the previous attempt had no usable code block.
_FORMAT_REMINDER = (
    "\n\nIMPORTANT: your previous reply did not contain the complete strategy "
    "in one fenced code block. Do not write out your reasoning. Reply with "
    "exactly one fenced code block holding the full source, and nothing else."
)


def _describe(kind: str, result) -> str:
    """One-line reason for a rejected strategy, with the message if there is one."""
    reason = result.error_type or result.status.value
    message = getattr(result, "error_message", None)
    return f"{kind}: {reason}" + (f": {str(message)[:300]}" if message else "")


def _repair_prompt(prompt: str, code: str, error: str) -> str:
    """Ask again with the rejected code and the reason it was rejected.

    The full prompt stays in front: errors such as a forbidden import are only
    understandable together with the sandbox rules.
    """
    return (
        f"{prompt}\n\nIMPORTANT: your previous reply was rejected: {error}\n"
        f"The rejected code:\n\n{code}\n\n"
        "Fix this problem and follow the sandbox rules above. Reply with exactly "
        "one fenced code block holding the full corrected source, and nothing else."
    )


def _smoke_situations() -> list[tuple]:
    """What decide() gets at the kick-off of a real 11v11 match, once per player.

    The input comes from the engine, not from a list kept here: such a list
    missed fields that the prompt promises, so correct strategies were rejected
    (issue #242). The kicker has the ball and must play it; the other 21 do not.
    """
    from src.core.game_state_manager import GameStateManager
    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, TeamConfig
    from src.foundation.formation_and_role_system import compute_anchors

    def team(team_id: str) -> TeamConfig:
        return TeamConfig(team_id=team_id, name=team_id, players=[
            PlayerConfig(player_id=f"{team_id}_{i}", role=role, speed=12, skill=12, strength=12,
                         save=15 if role == "GK" else 0, discipline=12, dribbling=12)
            for i, role in enumerate(["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3)])

    config = MatchConfig(
        match=MatchParams(seed=1, tick_rate=10, duration_minutes=5, field_width=100.0, field_height=60.0, match_id="smoke"),
        output=OutputConfig(log_dir="."), team_a=team("team_a"), team_b=team("team_b"))
    gsm = GameStateManager(config, compute_anchors(config))
    gsm.start_match()
    situations = []
    for player_id in sorted(gsm.build_tick_snapshot()["players"]):
        state = gsm.build_tick_snapshot()
        kicker = state["ball"]["carrier_id"]
        state.update(my_player_id=player_id, my_team=player_id[:6], restart_kicker=kicker,
                     restart={"type": "kick_off", "team": kicker[:6], "spot": state["ball"]["position"], "taker": kicker},
                     substitutions={"left": 5, "used": 0, "windows": 3, "bench": [
                         {"id": f"{player_id[:6]}_{11 + i}", "role": role, "number": 12 + i, **dict.fromkeys(
                             ("speed", "skill", "strength", "save", "discipline", "dribbling", "passing", "shooting", "stamina"), 12)}
                         for i, role in enumerate(["GK", "DEF", "MID", "FWD"])]})
        situations.append((state, gsm.build_player_state(player_id), []))
    return situations


def _smoke_test(sandbox):
    """First result that would also fail in a match, or None.

    Every role is tried, because an error is often in the branch of one role.
    A single slow call may be the computer's fault; many are the strategy's.
    """
    slow = []
    situations = _smoke_situations()
    for situation in situations:
        result = sandbox.execute("standalone", *situation)
        if result.status == ExecutionStatus.TIMEOUT:
            slow.append(result)
        elif result.status != ExecutionStatus.SUCCESS:
            return result
    return slow[0] if len(slow) > len(situations) // 2 else None


_ProviderResult = tuple[str, int, int]  # (text, input_tokens, output_tokens)


def _truncated(model: str) -> str:
    return (f"{model} reached its output limit before the strategy was complete. "
            "Ask for a simpler strategy, or use a model with a larger output limit.")


async def _call_openai(prompt: str, model: str, api_key: str, base_url: str | None = None) -> _ProviderResult:
    """Call OpenAI's chat-completions endpoint (or OpenAI-compatible endpoint).

    Uses ``max_completion_tokens`` (the modern replacement for ``max_tokens``;
    required by gpt-5.x, o1, o3, and other reasoning models — older chat
    models accept it too). No ``temperature`` override: several newer models
    reject anything other than the server default (1.0), and the quality
    delta vs. temperature=0.7 for a one-shot generation is small.

    Args:
        prompt: User prompt to send to the model
        model: Model identifier (e.g., gpt-4o, qwen2.5-coder:7b)
        api_key: API key for authentication
        base_url: Optional custom base URL for OpenAI-compatible APIs (ollama, vllm)
    """
    import openai
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url
    client = openai.AsyncOpenAI(**kwargs)
    resp = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        **openai_output_limit(base_url),
    )
    if not resp.choices:
        raise RuntimeError("OpenAI returned no choices")
    if getattr(resp.choices[0], "finish_reason", None) == "length":
        raise RuntimeError(_truncated(model))
    text = resp.choices[0].message.content or ""
    usage = resp.usage
    input_tokens = usage.prompt_tokens if usage else 0
    output_tokens = usage.completion_tokens if usage else 0
    return text, input_tokens, output_tokens


async def _call_anthropic(prompt: str, model: str, api_key: str) -> _ProviderResult:
    import anthropic
    client = anthropic.AsyncAnthropic(api_key=api_key)
    resp = await client.messages.create(
        model=model,
        max_tokens=_ANTHROPIC_MAX_OUTPUT_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    if getattr(resp, "stop_reason", None) == "max_tokens":
        raise RuntimeError(_truncated(model))
    # `content` is a list of blocks. Newer models may return a mix of
    # TextBlock + ThinkingBlock + ToolUse — we want only the visible text.
    parts = [getattr(b, "text", "") for b in (resp.content or [])]
    text = "".join(parts)
    if not text.strip():
        # Diagnostic: enumerate block types so we can see what we got instead.
        block_types = [getattr(b, "type", type(b).__name__) for b in (resp.content or [])]
        _log.warning("anthropic returned no visible text; block types: %s", block_types)
    usage = resp.usage
    input_tokens = usage.input_tokens if usage else 0
    output_tokens = usage.output_tokens if usage else 0
    return text, input_tokens, output_tokens


async def _call_gemini(prompt: str, model: str, api_key: str) -> _ProviderResult:
    """Call Google Gemini's API via the genai SDK.

    Gemini counts internal thinking against ``max_output_tokens``. With a
    cap sized for the answer a thinking model could burn the budget before
    writing any code and return a fragment (issue #2), so no cap is sent and
    the model's own output limit applies.
    """
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = await client.aio.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        ),
    )
    usage = getattr(response, "usage_metadata", None)
    input_tokens = getattr(usage, "prompt_token_count", 0) or 0
    output_tokens = getattr(usage, "candidates_token_count", 0) or 0
    candidates = getattr(response, "candidates", None) or []
    finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
    if finish_reason == types.FinishReason.MAX_TOKENS:
        thoughts = getattr(usage, "thoughts_token_count", 0) or 0
        raise RuntimeError(
            f"Gemini output truncated at the model's token limit "
            f"(thinking={thoughts}, answer={output_tokens} tokens)"
        )
    if not response.text:
        raise RuntimeError(f"Gemini returned no text (finish_reason={finish_reason})")
    return response.text, input_tokens, output_tokens


async def _call_provider(
    provider: str,
    model: str,
    api_key: str,
    prompt: str,
    provider_type: str | None = None,
    base_url: str | None = None,
) -> _ProviderResult:
    """Route to the appropriate provider SDK.

    For custom providers with provider_type="openai_compatible", uses the
    OpenAI SDK with a custom base_url.
    """
    # Custom providers with explicit type
    if provider_type == "openai_compatible":
        return await _call_openai(prompt, model, api_key, base_url=base_url)

    # Built-in providers
    if provider == "openai":
        return await _call_openai(prompt, model, api_key, base_url=base_url)
    if provider == "anthropic":
        return await _call_anthropic(prompt, model, api_key)
    if provider == "gemini":
        return await _call_gemini(prompt, model, api_key)

    # Fallback: unknown provider but no explicit type — try OpenAI-compatible
    # (allows custom providers without requiring --provider-type)
    if base_url:
        return await _call_openai(prompt, model, api_key, base_url=base_url)

    raise ValueError(f"Unknown provider: {provider} (use --provider-type and --base-url for custom providers)")


# ──────────────────────────────────────────────────────────────────────────
# Generation pipeline
# ──────────────────────────────────────────────────────────────────────────


async def _generate(args: argparse.Namespace) -> dict:
    data_dir = Path(args.data_dir)
    api_key = _resolve_api_key(args.provider, data_dir)
    if not api_key:
        return {"ok": False, "error": f"No API key configured for {args.provider} (set env var or save in UI)"}

    # Build the prompt — load templates first (idempotent).
    load_templates()
    prompt_result = build_generation_prompt(user_intent=args.prompt, language=args.language)

    # Retry loop — same shape as CGP, simpler classification.
    last_err = "no attempts made"
    active_prompt = prompt_result.text
    total_latency_ms: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    for attempt in range(1, _MAX_RETRIES + 1):
        _log.info("generate-strategy: attempt %d/%d (provider=%s model=%s base_url=%s)",
                  attempt, _MAX_RETRIES, args.provider, args.model, args.base_url or "default")
        import time as _time
        _t0 = _time.perf_counter()
        try:
            response_text, input_tokens, output_tokens = await asyncio.wait_for(
                _call_provider(
                    args.provider,
                    args.model,
                    api_key,
                    active_prompt,
                    provider_type=args.provider_type,
                    base_url=args.base_url,
                ),
                timeout=_LLM_TIMEOUT_S,
            )
        except asyncio.TimeoutError:
            last_err = f"LLM call timed out after {_LLM_TIMEOUT_S}s"
            continue
        except Exception as exc:  # noqa: BLE001 — surface any provider error
            last_err = f"{type(exc).__name__}: {exc}"
            continue
        total_latency_ms += (_time.perf_counter() - _t0) * 1000.0
        total_input_tokens += input_tokens
        total_output_tokens += output_tokens

        if not response_text.strip():
            last_err = "LLM returned empty response"
            continue

        if args.language == "javascript":
            from src.foundation.code_generation_pipeline.extraction import extract_decide_code_js
            code, extract_err = extract_decide_code_js(response_text)
        elif args.language == "rust":
            from src.foundation.code_generation_pipeline.extraction import extract_decide_code_rust
            code, extract_err = extract_decide_code_rust(response_text)
        elif args.language == "tactic":
            from src.foundation.code_generation_pipeline.extraction import extract_tactic
            code, extract_err = extract_tactic(response_text)
        else:
            code, extract_err = extract_decide_code(response_text)
        if extract_err is not None or code is None:
            last_err = f"extract_failed: {extract_err}"
            # Re-sending the identical prompt tends to reproduce the same
            # malformed answer — tell the model what was wrong with it.
            active_prompt = prompt_result.text + _FORMAT_REMINDER
            # Log the head + tail of the raw response so subsequent failures
            # are debuggable from the API's stderr passthrough. Truncate
            # generously — full response can be many KB.
            head = response_text[:300].replace("\n", " ")
            tail = response_text[-200:].replace("\n", " ")
            _log.warning("extract_failed: response head=%r ... tail=%r (len=%d)",
                         head, tail, len(response_text))
            continue

        source = code       # what the sandbox runs
        if args.language == "tactic":
            from src.tactic import TacticError, compile_tactic
            try:
                source = compile_tactic(code)
            except TacticError as error:
                last_err = f"the description cannot be used: {error}"
                active_prompt = _repair_prompt(prompt_result.text, code, last_err)
                continue

        if args.language == "javascript":
            from src.foundation.sandbox.quickjs_sandbox import QuickJSSandbox
            sandbox = QuickJSSandbox()
        elif args.language == "rust":
            from src.foundation.sandbox.wasm_sandbox import WasmtimeSandbox
            sandbox = WasmtimeSandbox()
        else:
            sandbox = RestrictedPythonSandbox()
        compile_result = sandbox.compile("standalone", source)
        if compile_result.status != ExecutionStatus.SUCCESS:
            last_err = _describe("compile_error", compile_result)
            active_prompt = _repair_prompt(prompt_result.text, code, last_err)
            continue

        # Run it once per player. Catches runtime issues (e.g., bare
        # `import math`) that compile cleanly under RestrictedPython but blow
        # up on first call — without this check, every tick at match time
        # would silently substitute Hold() and the strategy looks frozen.
        smoke_result = _smoke_test(sandbox)
        if smoke_result is not None:
            last_err = (
                f"{_describe('runtime_error', smoke_result)} in a test call "
                f"(common causes: a field that does not exist, a forbidden import)"
            )
            active_prompt = _repair_prompt(prompt_result.text, code, last_err)
            continue

        # Success — return the code; the API caller decides where to save it.
        return {
            "ok": True,
            "code": code,
            "template_version": prompt_result.template_version,
            "language": args.language,
            "latency_ms": round(total_latency_ms, 1),
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
            "strategy_size_bytes": len(code.encode("utf-8")),
        }

    return {"ok": False, "error": f"Generation failed after {_MAX_RETRIES} attempts. Last: {last_err}"}


# ──────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────


def main() -> None:
    """Console entry point. Reads sys.argv[2:] (the dispatcher already stripped 'generate-strategy')."""
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    parser = _build_parser()
    args = parser.parse_args(sys.argv[2:])
    try:
        result = asyncio.run(_generate(args))
    except Exception as exc:  # noqa: BLE001 — defensive: ensure JSON always emitted
        result = {"ok": False, "error": f"unexpected: {type(exc).__name__}: {exc}"}
    print(json.dumps(result))
    sys.exit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()

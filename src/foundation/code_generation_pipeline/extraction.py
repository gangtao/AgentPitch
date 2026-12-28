"""CGP fenced-block extractor — GDD Rule 7 (Code extraction and normalization)."""

from __future__ import annotations
import re

# Match a fenced code block. Optional language tag (python, py, python3, etc.)
# on the opening fence. DOTALL: . matches newlines so the body can span lines.
_FENCED_BLOCK_RE = re.compile(
    r"```(?:[a-zA-Z0-9_+-]*)[ \t]*\r?\n(.*?)```",
    re.DOTALL,
)

# A bare (unfenced, or never-closed-fence) candidate ends at the next fence line.
_FENCE_LINE_RE = re.compile(r"^```", re.MULTILINE)

# Fallback: locate `def decide(` and grab everything from that line to the
# end of the response. Used when the LLM ignored the "wrap in fences"
# instruction (some Claude / GPT-5 responses do this with reasoning prefaces).
_BARE_DECIDE_RE = re.compile(
    r"^def decide\(.*",  # match start of a line; body extracted via slicing below
    re.MULTILINE,
)

_BARE_JS_DECIDE_RE = re.compile(
    r"^function decide\(",
    re.MULTILINE,
)

# Rust full-source extraction. The strategy is the entire lib.rs (boilerplate
# + decide_logic), so the verification anchor is `fn decide_logic(` (the only
# part the LLM is supposed to author) plus the `decide` no_mangle export.
_BARE_RUST_USE_RE = re.compile(
    r"^use serde::",
    re.MULTILINE,
)


# A described tactic starts one of its lines with an entry like these.
_TACTIC_RE = re.compile(r"^(?:name|style|formation|team|players):", re.MULTILINE)


def _extract(
    response_text: str,
    bare_re: re.Pattern[str],
    anchors: tuple[str, ...],
) -> tuple[str | None, str | None]:
    """Shared extractor: pick the LAST candidate that contains every anchor.

    Reasoning models (issue #2: gemini-3.1-pro) interleave prose with small
    illustrative fenced snippets, so "the last fenced block" is often not the
    strategy. Fenced blocks are preferred; if none of them holds the full
    signature we look for a bare definition at column 0, which also covers an
    opening fence that was never closed. The sandbox compile gate downstream
    rejects a candidate that is not valid code.
    """
    blocks = _FENCED_BLOCK_RE.findall(response_text)
    raw = next((b for b in reversed(blocks) if all(a in b for a in anchors)), None)

    if raw is None:
        m = bare_re.search(response_text)
        if m is not None:
            fence = _FENCE_LINE_RE.search(response_text, m.start())
            candidate = response_text[m.start():fence.start() if fence else None]
            if all(a in candidate for a in anchors):
                raw = candidate
            else:
                return (None, "no_decide_signature")

    if raw is None:
        return (None, "no_decide_signature" if blocks else "no_code_block")

    # Strip surrounding blank lines only — per-line indentation is significant.
    code = raw.rstrip()
    while code.startswith(("\n", "\r")):
        code = code[1:]
    return (code, None)


def extract_decide_code(response_text: str) -> tuple[str | None, str | None]:
    """GDD Rule 7 — extract the last block that defines `def decide(`.

    Returns:
        (code_str, None)        on success
        (None, failure_reason)  reason in {"no_code_block", "no_decide_signature"}
    """
    return _extract(response_text, _BARE_DECIDE_RE, ("def decide(",))


def extract_decide_code_js(response_text: str) -> tuple[str | None, str | None]:
    """JavaScript variant of extract_decide_code — anchors on `function decide(`."""
    return _extract(response_text, _BARE_JS_DECIDE_RE, ("function decide(",))


def extract_decide_code_rust(response_text: str) -> tuple[str | None, str | None]:
    """Rust variant. The strategy is the whole crate body, so it must contain
    both the LLM-authored `fn decide_logic(` slot and the `decide` ABI export
    the runtime calls.
    """
    return _extract(
        response_text,
        _BARE_RUST_USE_RE,
        ("fn decide_logic(", 'pub extern "C" fn decide('),
    )


def extract_tactic(response_text: str) -> tuple[str | None, str | None]:
    """The described tactic: the last fenced block that reads like one, or an answer without a fence."""
    blocks = _FENCED_BLOCK_RE.findall(response_text)
    found = next((b for b in reversed(blocks) if _TACTIC_RE.search(b)), None)
    if found is None and not blocks:
        start = _TACTIC_RE.search(response_text)
        found = response_text[start.start():] if start else None
    if found is None:
        return (None, "no_tactic" if blocks else "no_code_block")
    return (found.strip("\r\n").rstrip() + "\n", None)

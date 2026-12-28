"""SPB public entry point — build_generation_prompt.

The function is pure given the template cache (loaded by Story 002's
`load_templates()` at process startup). Same arguments produce identical
`result.text` byte-for-byte (per AC-SPB-13).

2026-04-25 cleanup: dropped the long-vestigial `config: MatchConfig` and
`team_id: str` arguments. Generation v2.0+ rendering is fully generic — neither
arg ever influenced the prompt — and `PromptResult.team_id` was never read
downstream. Callers now invoke without those positional args.
"""

from __future__ import annotations

import logging

from src import tactics_library as playbook
from src.foundation.system_prompt_builder.helpers import (
    estimate_tokens,
    warn_if_over_threshold,
)
from src.foundation.system_prompt_builder.templates import get_template
from src.foundation.system_prompt_builder.types import PromptMode, PromptResult
from src.tactic import catalog

_log = logging.getLogger(__name__)


def build_generation_prompt(user_intent: str = "", language: str = "python",
                            tactics: bool = True) -> PromptResult:
    """Build the GENERATION-mode prompt.

    Pure function: same `user_intent` produces identical output. No randomness,
    no I/O beyond the read-only template cache.

    `language` selects the template: "python" uses generation.jinja2,
    "javascript" uses generation-js.jinja2, "rust" uses generation-rust.jinja2,
    "tactic" (a description in YAML instead of code) uses generation-tactic.jinja2.

    `user_intent` (added v2.5) splices natural-language guidance from the UI's
    New Strategy form into SECTION 13 of the prompt. Empty string (the
    default) renders the fallback "no specific user intent" line.

    `tactics` adds the soccer-tactics playbook with the formations, styles and
    roles named in `user_intent` (see src/tactics_library.py).
    """
    if language == "javascript":
        mode = PromptMode.GENERATION_JS
    elif language == "rust":
        mode = PromptMode.GENERATION_RUST
    elif language == "tactic":
        mode = PromptMode.GENERATION_TACTIC
    else:
        mode = PromptMode.GENERATION
    loaded = get_template(mode)
    if language == "tactic":
        # Settings instead of the contract of decide(); of the playbook only what the request names.
        context = {**catalog.for_prompt(), "topics": playbook.details(user_intent) if tactics else ""}
    else:
        context = {"tactics": playbook.for_prompt(user_intent, language) if tactics else ""}
    text = loaded.template.render(user_intent=user_intent, **context)
    estimated = estimate_tokens(text)
    warn_if_over_threshold(estimated)

    return PromptResult(
        text=text,
        mode=mode,
        estimated_tokens=estimated,
        template_version=loaded.version,
    )

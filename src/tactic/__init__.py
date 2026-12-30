"""Tactics as descriptions instead of code (issue #293).

    text = Path("strategies/red_lions.yaml").read_text()
    source = compile_tactic(text)      # a Python strategy for the sandbox

`base.py` is the tactic every description inherits, `settings.py` the list of what
can be described, `presets.py` formations, roles and styles, `compiler.py` puts
them together. Text in, text out, no engine code: the API layer may use it (ADR-0006).
"""
from src.tactic.compiler import SUFFIX, TacticError, check_tactic, compile_tactic, outline, read_tactic, write_tactic

__all__ = ["SUFFIX", "TacticError", "check_tactic", "compile_tactic", "outline", "read_tactic", "write_tactic"]

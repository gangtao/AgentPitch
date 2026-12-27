"""`agent-pitch share-shots` — add the shot-sharing guard to strategies (issue #92).

    agent-pitch share-shots data/strategies/*-morocco.py          # apply
    agent-pitch share-shots --remove data/strategies/*-morocco.py # undo

Only Python strategies are supported. A file is rewritten only after the
guarded code compiles in the sandbox; files that already have the guard are
left alone.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.foundation.sandbox import ExecutionStatus, RestrictedPythonSandbox
from src.strategy.shot_sharing import apply_guard, remove_guard


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent-pitch share-shots",
                                     description="Spread shots across a team's attackers.")
    parser.add_argument("files", nargs="+", metavar="STRATEGY.py")
    parser.add_argument("--remove", action="store_true", help="take the guard out again")
    return parser


def run(args: argparse.Namespace) -> int:
    failed = False
    for name in args.files:
        path = Path(name)
        try:
            source = path.read_text(encoding="utf-8")
            if path.suffix != ".py":
                raise ValueError("only .py strategies are supported")
            updated = remove_guard(source) if args.remove else apply_guard(source)
        except (OSError, ValueError) as exc:
            print(f"[share-shots] {name}: SKIP ({exc})", file=sys.stderr)
            failed = True
            continue
        if updated == source:
            print(f"[share-shots] {name}: unchanged")
            continue
        result = RestrictedPythonSandbox().compile("check", updated)
        if result.status != ExecutionStatus.SUCCESS:
            print(f"[share-shots] {name}: SKIP (does not compile: {result.error_type})",
                  file=sys.stderr)
            failed = True
            continue
        path.write_text(updated, encoding="utf-8")
        print(f"[share-shots] {name}: guard {'removed' if args.remove else 'added'}")
    return 1 if failed else 0


def main() -> None:
    sys.exit(run(_build_parser().parse_args(sys.argv[2:])))

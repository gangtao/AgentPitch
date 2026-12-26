"""Series, cups and leagues whose process has ended without saying so (issue #225).

They would stay "running" for ever. `settle` marks them as failed: at the start
of the server every one that still claims to run (the server ends its processes
when it stops), later those whose process has gone.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

FILES = {"series": "series.json", "cup": "cup.json", "league": "league.json"}


def _fail(path: Path, reason: str) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("status") not in ("running", "pending"):
            return
        data.update(status="errored", completed_iso=datetime.now(timezone.utc).isoformat())
        data.setdefault("error", reason)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except (OSError, ValueError):
        pass  # unreadable or read-only: the list skips it or shows it as it is


def settle_at_start(kind: str, directory: Path) -> None:
    for path in directory.glob(f"{kind}_*/{FILES[kind]}"):
        _fail(path, "The server stopped before it was finished.")


def settle(kind: str, directory: Path, running: dict[str, dict]) -> None:
    for run_id, entry in list(running.items()):
        code = entry["popen"].poll()
        if code is None:
            continue
        running.pop(run_id, None)
        _fail(directory / f"{kind}_{run_id}" / FILES[kind],
              f"The process ended early (exit code {code}). The server log has the details.")

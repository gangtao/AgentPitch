#!/usr/bin/env python3
"""Play with a built standalone program: `python standalone/check.py dist/agentpitch/agentpitch[.exe]`.

Starts it as a user would, in an empty data folder and without Python or anything else on the PATH, looks at the pages,
and plays a match between a described tactic and a JavaScript strategy and a cup. Exits with 1 when something is wrong.
"""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

PORT = 8871
LATE = 10
WEB = urllib.request.build_opener(urllib.request.ProxyHandler({}))
JS = """function decide(game_state, player_state, history) {
  const b = game_state.ball.position, p = player_state.position;
  if (player_state.has_ball) return {type: "Shoot", angle: 0, power: 15};
  return {type: "Move", dx: b[0] - p[0], dy: b[1] - p[1], speed: 0.8};
}
"""


def call(path: str, body: dict | None = None):
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", None if body is None else json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with WEB.open(request, timeout=30) as answer:
        data = answer.read()
        return json.loads(data) if "json" in answer.headers.get("Content-Type", "") else data


def wait(what: str, ready, seconds: float):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            got = ready()
            if got:
                return got
        except (OSError, urllib.error.URLError, json.JSONDecodeError):
            pass
        time.sleep(0.5)
    raise SystemExit(f"FAILED: {what} after {seconds:.0f} s")


def main(program: str) -> None:
    home = Path(tempfile.mkdtemp(prefix="agentpitch-check-"))
    data = home / "data"
    keep = ("SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "WINDIR", "COMSPEC", "NUMBER_OF_PROCESSORS")
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env |= {"HOME": str(home), "PATH": "", "AGENTPITCH_DATA": str(data), "AGENTPITCH_PORT": str(PORT), "AGENTPITCH_NO_BROWSER": "1"}
    program = str(Path(program).resolve())
    print("version:", subprocess.run([program, "--version"], env=env, capture_output=True, text=True, check=True, timeout=120).stdout.strip())
    started = time.monotonic()
    server = subprocess.Popen([program], env=env, cwd=home)
    try:
        health = wait("the server answers", lambda: call("/api/health"), 120)
        print(f"server up after {time.monotonic() - started:.1f} s, version {health['version']}")
        page = call("/").decode("utf-8")
        assert "fonts.googleapis.com" not in page, "the page wants fonts from another server"
        assert call("/static/fonts/jetbrains-mono-latin-wght-normal.woff2")[:4] == b"wOF2"
        assert call("/static/pitch3d.js")

        short = (data / "configs" / "11v11-18min.yaml").read_text(encoding="utf-8").splitlines()
        (data / "configs" / "short.yaml").write_text("\n".join(
            line.split(":")[0] + ": 1" if line.strip().startswith("duration_minutes:") else line for line in short) + "\n", encoding="utf-8")
        call("/api/strategies", {"name": "words", "language": "tactic", "source": "name: Größe Ø\nformation: 4-3-3\nstyle: high_press\n"})
        call("/api/strategies", {"name": "script", "language": "javascript", "source": JS})
        call("/api/matches", {"config_name": "short", "team_a": "red", "strategy_a": "words",
                              "team_b": "blue", "strategy_b": "script", "match_id": "check", "seed_override": 1})
        meta = data / "matches" / "match_check" / "meta.json"
        result = wait("the match ends", lambda: meta.exists() and json.loads(meta.read_text(encoding="utf-8")), 300)
        # A busy machine may stop a decision for its time limit now and then. A sandbox that does not work fails every time.
        failed = result.get("fallback_count")
        assert failed is not None and failed <= LATE, f"{failed} decisions failed"
        if failed:
            print(f"{failed} of about 13,000 decisions failed; up to {LATE} may be late on a busy machine")
        with gzip.open(data / "matches" / "match_check" / "events.jsonl.gz", "rt", encoding="utf-8") as recording:
            ticks = sum(line.startswith('{"tick"') for line in recording)
        assert ticks > 500, f"only {ticks} ticks"
        print(f"match played: {ticks} ticks, score {result.get('final_score')}")

        cup = call("/api/cups", {"name": "Check", "config_name": "short", "bracket_size": 4,
                                 "entrants": [{"team": t, "strategy": s} for t, s in (("red", "words"), ("blue", "script"), ("red", "baseline"), ("blue", "words"))]})
        ends = lambda: (c := call(f"/api/cups/{cup['cup_id']}")).get("status") in ("completed", "complete", "failed") and c  # noqa: E731
        done = wait("the cup ends", ends, 600)
        assert done["status"] != "failed", done
        print("cup played, winner:", done.get("champion") or done.get("winner"))
    finally:
        server.terminate()
        server.wait(20)
    print("OK")


if __name__ == "__main__":
    main(sys.argv[1])

#!/usr/bin/env python3
"""Bundle an AgentPitch match into a self-contained HTML viewer.

Usage:
    python tools/bundle_match.py data/matches/<match_dir>

Output:
    tools/match-viewer-bundled-<match_id>.html
"""
from __future__ import annotations
import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import tactics_pack  # noqa: E402


def parse_match_dir(match_dir: Path) -> dict:
    """Read match_dir and return { meta, ticks, strategies }.

    Raises FileNotFoundError if meta.json or events.jsonl are missing.
    """
    meta_path = match_dir / "meta.json"
    events_path = match_dir / "events.jsonl"

    if not meta_path.exists():
        raise FileNotFoundError(f"meta.json not found in {match_dir}")
    if not events_path.exists():
        raise FileNotFoundError(f"events.jsonl not found in {match_dir}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ticks = [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    strategies: dict[str, str] | None = None
    for path in sorted(match_dir.iterdir()):
        if path.stem == "strategy_team_a":
            strategies = strategies or {}
            strategies["team_a"] = path.read_text(encoding="utf-8")
        elif path.stem == "strategy_team_b":
            strategies = strategies or {}
            strategies["team_b"] = path.read_text(encoding="utf-8")

    names = translated_names(match_dir, meta)
    return {"meta": {**meta, "names": names} if names else meta, "ticks": ticks, "strategies": strategies}


def translated_names(match_dir: Path, meta: dict) -> dict:
    """What the installed packs call the two teams in other languages; the viewer shows it (static/lang.js)."""
    # <data>/matches/<match>, or <data>/cups/<cup>/matches/<match>
    home = next((folder for folder in list(match_dir.resolve().parents)[:4] if (folder / "packs").is_dir()), None)
    return tactics_pack.names_of_match(meta, tactics_pack.names(home)) if home else {}


# Details of a record that only says "he moved" or "he stood still".
_ROUTINE = {"action", "result", "tick", "engine_move"}


def _is_routine(record: dict) -> bool:
    return (record.get("action") in ("Move", "Hold") and record.get("result") == "ok"
            and set(record.get("details") or {}) <= _ROUTINE)


def slim(tick: dict) -> dict:
    """A tick without what the viewer does not show: routine movement, and digits below a centimetre."""
    small = dict(tick)
    small["actions"] = [a for a in tick.get("actions") or [] if not _is_routine(a)]
    if tick.get("ball_position"):
        small["ball_position"] = [round(v, 2) for v in tick["ball_position"]]
    small["player_positions"] = {pid: [round(v, 2) for v in spot]
                                 for pid, spot in (tick.get("player_positions") or {}).items()}
    return small


def bundle_match(viewer_html: str, match_data: dict) -> str:
    """Put the match, compressed, right after the opening <body> tag of viewer_html.

    The strategies stay out: a shared replay must not give away the tactics.
    """
    bundled_json = json.dumps(
        {
            "meta": match_data["meta"],
            "ticks": [slim(tick) for tick in match_data["ticks"]],
        },
        separators=(",", ":"),
        ensure_ascii=False,
    )
    packed = base64.b64encode(gzip.compress(bundled_json.encode("utf-8"), 9, mtime=0)).decode("ascii")
    inject = f'<script type="application/octet-stream" id="bundled-match">{packed}</script>'
    return viewer_html.replace("<body>", f"<body>\n{inject}", 1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bundle an AgentPitch match into a self-contained HTML viewer"
    )
    parser.add_argument("match_dir", help="Path to match directory")
    args = parser.parse_args()

    match_dir = Path(args.match_dir).resolve()
    if not match_dir.is_dir():
        print(f"Error: {match_dir} is not a directory", file=sys.stderr)
        sys.exit(1)

    viewer_path = Path(__file__).parent / "match-viewer.html"
    if not viewer_path.exists():
        print(f"Error: match-viewer.html not found at {viewer_path}", file=sys.stderr)
        sys.exit(1)

    try:
        match_data = parse_match_dir(match_dir)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    viewer_html = viewer_path.read_text(encoding="utf-8")
    output_html = bundle_match(viewer_html, match_data)

    match_id = match_data["meta"].get("match_id", match_dir.name)
    output_path = Path(__file__).parent / f"match-viewer-bundled-{match_id}.html"
    output_path.write_text(output_html, encoding="utf-8")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()

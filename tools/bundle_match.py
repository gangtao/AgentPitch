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
from src.match_recording import find, read_ticks, to_text  # noqa: E402


def parse_match_dir(match_dir: Path) -> dict:
    """Read match_dir and return { meta, ticks, strategies }; routine movement is left out of the ticks.

    Raises FileNotFoundError if meta.json or the recording are missing.
    """
    meta_path = match_dir / "meta.json"

    if not meta_path.exists():
        raise FileNotFoundError(f"meta.json not found in {match_dir}")
    if not find(match_dir):
        raise FileNotFoundError(f"no recording (events.jsonl.gz or events.jsonl) in {match_dir}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ticks = list(read_ticks(match_dir, routine=False))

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


def bundle_match(viewer_html: str, match_data: dict) -> str:
    """Put the match, compressed, right after the opening <body> tag of viewer_html.

    The strategies stay out: a shared replay must not give away the tactics.
    """
    bundled_json = json.dumps(
        {
            "meta": match_data["meta"],
            "recording": to_text({}, match_data["ticks"]),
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

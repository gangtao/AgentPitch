"""Which cup or league a match belongs to, and who met in it.

In a cup or league of teams the two teams meet. A strategy can take part as
well: it plays in the shirts of the match config, so the names in the match
itself would be the same in every match.
"""
from __future__ import annotations

import json
from pathlib import Path

_KINDS = (("cups/cup_*/cup.json", "rounds"), ("leagues/league_*/league.json", "matchdays"))


def contests(data_home: Path) -> dict[str, dict]:
    """{match id: {"name": of the cup or league, "team_a": name, "team_b": name}}"""
    found: dict[str, dict] = {}
    for pattern, stages in _KINDS:
        for path in data_home.glob(pattern):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                names = {t["slot"]: t.get("name") or t.get("strategy_name") for t in data.get("teams") or []}
                for stage in data.get(stages) or []:
                    for match in stage.get("matches") or []:
                        sides = {side: names.get(match.get(f"{side}_slot")) for side in ("team_a", "team_b")}
                        if match.get("match_id") and all(sides.values()):
                            found[match["match_id"]] = {"name": data.get("name") or "", **sides}
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue  # unreadable: its matches show the names they were played with
    return found

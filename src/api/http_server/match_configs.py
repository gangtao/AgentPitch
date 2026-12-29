"""Match configs: the conditions of a match, without teams (issue #328).

A config is `data/configs/<name>.yaml` with players per side, length, tick rate, pitch
and seed. Who plays is chosen when a match, series, cup or league starts. Configs from
before have two teams inside: they still work, and the teams only tell how many players
a side has.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from src import tactics_pack, team_library


def _config(players: int, minutes: int, width: float, height: float) -> dict:
    return {"match": {"players_per_side": players, "duration_minutes": minutes, "tick_rate": 10,
                      "field_width": width, "field_height": height, "seed": 42}}


BUILT_IN = {                                   # the first one is the usual one
    "11v11-18min": _config(11, 18, 105.0, 68.0),
    "11v11-90min": _config(11, 90, 105.0, 68.0),
    "5v5-18min": _config(5, 18, 60.0, 40.0),
}
# What Agent Pitch wrote into new data folders before: name → (minutes, pitch) of its versions.
_BEFORE = {"11v11": {(5, 100, 60), (18, 100, 60)}, "5v5": {(5, 60, 40), (18, 60, 40)}}


def read(path: Path) -> dict | None:
    """The content of a config file, None if it is not one."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("match"), dict) else None


def path_of(data_home: Path, name: str) -> Path:
    return data_home / "configs" / f"{name}.yaml"


def squad_size(data_home: Path, slug: str) -> int | None:
    """How many players a team starts with."""
    try:
        players = team_library.read_team(data_home, slug).get("players")
    except team_library.TeamLibraryError:
        return None
    return len(players) if isinstance(players, list) else None


def players_per_side(data_home: Path, config: dict) -> int | None:
    """The number in the config; in one from before, that of its two teams. None: any."""
    if config["match"].get("players_per_side"):
        return config["match"]["players_per_side"]
    sides = [config.get(side) for side in ("team_a", "team_b")]
    sizes = {squad_size(data_home, side) if isinstance(side, str) else
             len(side.get("players") or []) if isinstance(side, dict) else None for side in sides}
    return next(iter(sizes)) or None if len(sizes) == 1 else None


def summary(data_home: Path, config: dict) -> dict:
    """What the lists show."""
    match = config["match"]
    return {"players": players_per_side(data_home, config), "duration_min": match.get("duration_minutes", 18),
            "tick_rate": match.get("tick_rate", 10), "field_w": match.get("field_width", 100.0),
            "field_h": match.get("field_height", 60.0), "seed": match.get("seed")}


def _conditions(data_home: Path, config: dict) -> tuple:
    """What two configs must have in common to be the same. The seed is not a condition, only the
    number a match starts with if nobody chooses one."""
    values = summary(data_home, config)
    more = {k: v for k, v in config["match"].items()
            if k not in ("players_per_side", "duration_minutes", "tick_rate", "field_width", "field_height", "seed", "match_id")}
    return (*(values[key] for key in ("players", "duration_min", "tick_rate", "field_w", "field_h")),
            repr(sorted(more.items())), repr(config.get("simulation") or {}))


def listed(data_home: Path) -> list[dict]:
    """The configs to choose from: the built-in ones, then the others, newest first.

    Left out, but still there and usable by name, are files the user has not made: those of a
    pack that repeat a built-in config, and those that earlier versions of Agent Pitch wrote.
    """
    found = {path.stem: (path, config) for path in (data_home / "configs").glob("*.yaml") if (config := read(path))}
    built_in = {_conditions(data_home, found[name][1]) for name in BUILT_IN if name in found}
    from_packs = tactics_pack.untouched_configs(data_home)

    def left_out(name: str, config: dict) -> bool:
        if name in BUILT_IN or not built_in:
            return False
        if name in _BEFORE:
            match = config["match"]
            return (match.get("duration_minutes"), match.get("field_width"), match.get("field_height")) in _BEFORE[name]
        return name in from_packs and _conditions(data_home, config) in built_in

    out = [{"name": name, "changed": path.stat().st_mtime, "summary": summary(data_home, config)}
           for name, (path, config) in found.items() if not left_out(name, config)]
    order = {name: i for i, name in enumerate(BUILT_IN)}
    return sorted(out, key=lambda c: (order.get(c["name"], len(order)), -c["changed"], c["name"]))

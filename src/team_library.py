"""Teams and the tactics they bring: a team is players, roles and a strategy (issue #239).

Pure file access without engine code, so the API layer may use it (ADR-0006),
like `strategy_library`.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache
from itertools import count
from pathlib import Path

import yaml

from src.languages import say
from src.strategy_library import library_dir
from src.tactic.compiler import SUFFIX as DESCRIBED

BASELINE = "baseline"          # what a team without tactics of its own plays
EXTENSIONS = (".py", ".js", ".rs", ".yaml")
_SLUG = re.compile(r"^[a-z0-9_-]{1,64}$")


class TeamLibraryError(ValueError):
    """The team or its strategy does not exist."""


def teams_dir(data_home: Path | str) -> Path:
    return Path(data_home) / "configs" / "teams"


def read_team(data_home: Path | str, slug: str) -> dict:
    path = teams_dir(data_home) / f"{slug}.yaml"
    if not _SLUG.match(slug or "") or not path.exists():
        raise TeamLibraryError(say("team.missing", "Team '{name}' not found", name=slug))
    try:
        team = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise TeamLibraryError(say("team.unreadable_why", "Team '{name}' cannot be read: {error}", name=slug, error=error)) from error
    if not isinstance(team, dict):
        raise TeamLibraryError(say("team.unreadable", "Team '{name}' cannot be read", name=slug))
    return team


def strategy_file(data_home: Path | str, name: str) -> Path | None:
    """File of a saved strategy in any language."""
    paths = (library_dir(data_home) / f"{name}{extension}" for extension in EXTENSIONS)
    return next((path for path in paths if path.exists()), None)


def tactics_of(data_home: Path | str, slug: str, team: dict | None = None) -> dict:
    """The strategy a team plays: {"strategy": name or None, "source": why}.

    "team": named in the team file. "name": no strategy named, but one is called
    like the team. "baseline": the team has none of its own. "missing": the
    strategy it names (or the baseline) does not exist.
    """
    team = read_team(data_home, slug) if team is None else team
    own = team.get("strategy")
    if own:
        return {"strategy": own, "source": "team" if strategy_file(data_home, own) else "missing"}
    for name, source in ((slug, "name"), (BASELINE, "baseline")):
        if strategy_file(data_home, name):
            return {"strategy": name, "source": source}
    return {"strategy": None, "source": "missing"}


_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


@lru_cache(maxsize=2048)
def _content(path: Path, _changed: int) -> dict | None:
    """The file of a team or a described tactic; None when it cannot be read. Nobody may change what comes back."""
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_LOADER)
    except (OSError, ValueError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def _contents(folder: Path, ending: str) -> dict[str, dict]:
    """name → content of every file that can be read; a file is read again only when it has changed."""
    out = {}
    for path in sorted(folder.glob(f"*{ending}")):
        try:
            data = _content(path, path.stat().st_mtime_ns)
        except OSError:
            continue
        if data is not None:
            out[path.name.removesuffix(ending)] = data
    return out


def teams(data_home: Path | str) -> dict[str, dict]:
    """slug → team as its file says, for every team."""
    return _contents(teams_dir(data_home), ".yaml")


def described(data_home: Path | str) -> dict[str, dict | None]:
    """name → description of every saved strategy; None for code."""
    code = {path.stem: None for path in sorted(library_dir(data_home).glob("*")) if path.suffix in EXTENSIONS and path.suffix != DESCRIBED}
    return code | _contents(library_dir(data_home), DESCRIBED)


@lru_cache(maxsize=1024)
def _described(path: Path, changed: int) -> dict:
    """What it calls itself, formation and first line of the description of a described tactic."""
    data = _content(path, changed)
    if data is None:
        return {}
    # "auto", like no formation at all, leaves the places to the roles in the squad
    formation, text = str(data.get("formation") or "auto"), str(data.get("description") or "").strip()
    title = " ".join(str(data.get("name") or "").split())[:120]
    return {"formation": formation, "description": text.splitlines()[0][:300] if text else "", **({"title": title} if title else {})}


def strategy_titles(data_home: Path | str) -> dict[str, str]:
    """name → what the tactic calls itself, for all described tactics; people read that instead of the file name."""
    out = {}
    for path in sorted(library_dir(data_home).glob(f"*{DESCRIBED}")):
        try:
            out[path.stem] = _described(path, path.stat().st_mtime_ns).get("title", "")
        except OSError:
            continue
    return {name: title for name, title in out.items() if title}


def strategy_title(data_home: Path | str, name: str) -> str:
    """What a described tactic calls itself; '' for code or without a name."""
    return about_strategy(data_home, name).get("title", "")


@lru_cache(maxsize=1024)
def _squad(path: Path, _changed: int) -> tuple[str, frozenset]:
    try:
        team = yaml.load(path.read_text(encoding="utf-8"), Loader=_LOADER)
        men = [*(team.get("players") or []), *(team.get("bench") or [])]
        return str(team.get("name") or path.stem), frozenset(p["name"] for p in men if isinstance(p, dict) and p.get("name"))
    except (OSError, ValueError, AttributeError, TypeError, yaml.YAMLError):
        return "", frozenset()


def squad_names(data_home: Path | str) -> dict[str, tuple[str, frozenset]]:
    """slug → (name, names of its players) of every team; read again only when a file has changed."""
    out = {}
    for path in sorted(teams_dir(data_home).glob("*.yaml")):
        try:
            out[path.stem] = _squad(path, path.stat().st_mtime_ns)
        except OSError:
            continue
    return out


def about_strategy(data_home: Path | str, name: str | None) -> dict:
    """What people want to know about the strategy of a team before a match: {} for code or
    a missing strategy, {"title", "formation", "description"} for a described tactic."""
    path = strategy_file(data_home, name) if name else None
    if path is None or path.suffix != DESCRIBED:
        return {}
    try:
        return dict(_described(path, path.stat().st_mtime_ns))
    except OSError:
        return {}


def write_team(data_home: Path | str, slug: str, team: dict) -> None:
    """Write the file of a team in one step."""
    path = teams_dir(data_home) / f"{slug}.yaml"
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(team, sort_keys=False, allow_unicode=True), encoding="utf-8")
    os.replace(tmp, path)


def copy_team(data_home: Path | str, slug: str) -> dict:
    """A second team with the same players and the same strategy: {"slug", "name"}.

    To try another tactic with a team, one gives it to the copy.
    """
    team = read_team(data_home, slug)
    # "Red Lions", "Red Lions copy", "Red Lions copy 2"; the copy of a copy counts on
    base_name = re.sub(r" copy( \d+)?$", "", str(team.get("name") or slug))
    base_slug = re.sub(r"_copy(_\d+)?$", "", slug)
    names = set()
    for path in teams_dir(data_home).glob("*.yaml"):
        try:
            names.add(read_team(data_home, path.stem).get("name"))
        except TeamLibraryError:
            continue

    def free(base: str, sep: str, taken) -> str:
        endings = (f"{sep}copy" + (f"{sep}{n}" if n > 1 else "") for n in count(1))
        return next(new for new in (base[:64 - len(end)].rstrip() + end for end in endings) if not taken(new))

    name = free(base_name, " ", names.__contains__)
    new = free(base_slug, "_", lambda s: (teams_dir(data_home) / f"{s}.yaml").exists())
    plays = tactics_of(data_home, slug, team)
    copy = {**team, "team_id": new, "name": name}
    if plays["source"] == "name":      # it plays the strategy that is called like the team; the copy has another name
        copy["strategy"] = plays["strategy"]
    write_team(data_home, new, copy)
    return {"slug": new, "name": name}


def entrant(data_home: Path | str, team: str | None, strategy: str | None) -> dict:
    """Someone who takes part: a team with its tactics, a team with other tactics,
    or a strategy alone, which plays with the squad of the match config.

    Returns {"team", "strategy_name", "name"}; `name` is for people.
    """
    if not team and not strategy:
        raise TeamLibraryError(say("entrant.none", "Choose a team or a strategy"))
    name = strategy
    if team:
        raw = read_team(data_home, team)
        own = tactics_of(data_home, team, raw)
        name = raw.get("name") or team
        if strategy and strategy != own["strategy"]:
            name = f"{name} ({strategy})"
        elif own["source"] == "missing":
            raise TeamLibraryError(say("team.no_strategy", "{team} has no strategy", team=name) if not own["strategy"] else
                                   say("team.strategy_gone", "{team} plays the strategy '{strategy}', which does not exist", team=name, strategy=own["strategy"]))
        strategy = strategy or own["strategy"]
    if not strategy_file(data_home, strategy):
        raise TeamLibraryError(say("strategy.missing", "Strategy '{name}' not found", name=strategy))
    return {"team": team or None, "strategy_name": strategy, "name": name}


def as_entrant(entry: dict | str) -> dict:
    """Entry of the `teams` list: who takes part. A name alone is a strategy."""
    if isinstance(entry, str):
        return {"strategy_name": entry}
    return {key: entry[key] for key in ("strategy_name", "team", "name") if entry.get(key)}


def entrant_name(entry: dict) -> str:
    """Name to show: the team, or the strategy where no team was chosen."""
    return entry.get("name") or entry["strategy_name"]


def _at(data: dict, slot: int | None) -> dict | None:
    return next((entry for entry in data.get("teams", []) if entry["slot"] == slot), None)


def name_at(data: dict, slot: int | None) -> str | None:
    """Name of who plays from this slot of a cup or league."""
    entry = _at(data, slot)
    return entrant_name(entry) if entry else None


def side_options(data: dict, data_home: Path | str, side: str, slot: int | None) -> list[str]:
    """Options of `agent-pitch run` for side "a" or "b" of a cup or league match.

    FileNotFoundError if the strategy does not exist any more.
    """
    entry = _at(data, slot) or {"strategy_name": ""}
    path = strategy_file(data_home, entry["strategy_name"])
    if path is None:
        raise FileNotFoundError(f"Strategy '{entry['strategy_name']}' not found in {library_dir(data_home)}")
    options = [f"--strategy-{side}", str(path)]
    if entry.get("team"):
        options += [f"--team-{side}", entry["team"]]
    return options


_IDENTITY = ("name", "number", "role", "look")      # says nothing about how he plays


def squad_text(data_home: Path | str, slug: str) -> str:
    """The squad for the model that writes the team's strategy, one player a line."""
    team = read_team(data_home, slug)
    players, bench = team.get("players") or [], team.get("bench") or []
    columns = list(dict.fromkeys(k for p in players + bench for k in p if k not in _IDENTITY))

    def line(index: int | str, player: dict) -> str:
        given = ", ".join(f"{k} {player[k]}" for k in columns if player.get(k) is not None)
        return f"{index}{':' if index != '-' else ''} {player.get('role')} {player.get('name') or ''}".rstrip() + (f" ({given})" if given else "")

    text = [f"This strategy is for the team {team.get('name') or slug}. The number before a player is the last "
            "part of his player_id. Give each one a role that suits his attributes (1-20).", "Starting players:",
            *(line(i, p) for i, p in enumerate(players))]
    if bench:
        text += ["Substitutes. Each takes the player_id and the role of the man he replaces, so read the attributes "
                 "from player_state and do not tie them to a number:",
                 *(line("-", p) for p in bench)]
    return "\n".join(text)

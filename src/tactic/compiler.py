"""From a description to a strategy.

Levels, each on top of the one before: base tactic → style → team → role → player.
Whatever a level does not mention stays as it was. `changes` describe the same team
for a part of the match, `code` replaces single decisions.
"""
from __future__ import annotations

import ast
import difflib
from pathlib import Path
from typing import Any

import yaml

from src.languages import Message, say
from src.tactic.presets import FORMATIONS, GROUPS, ROLES, STYLES, USUAL_WITHOUT_BALL, usual_role
from src.tactic.settings import NUMBERS, OPPONENTS, PLAYER, TEAM, Setting

SUFFIX = ".yaml"
MAX_CHARS = 60_000
MAX_CHANGES = 6
BASE = Path(__file__).with_name("base.py")
START, END = "# --- description ---\n", "# --- end of description ---\n"
TAKERS = {"corners": "corner_kick", "free_kicks": "free_kick", "penalties": "penalty", "throw_ins": "throw_in"}
HOOKS = ("position", "on_ball", "support", "defend", "loose_ball", "corner", "restart", "goalkeeper")
SCORES = {"any": (-99, 99), "losing": (-99, -1), "losing_by_two": (-99, -2), "drawing": (0, 0), "winning": (1, 99),
          "winning_by_two": (2, 99), "not_winning": (-99, 0), "not_losing": (0, 99)}
_KEYS = ("name", "description", "style", "formation", "formation_with_ball", "formation_without_ball", "team", "players", "playmakers", "takers", "changes", "tune", "code")
_CHANGE_KEYS = ("when", "style", "formation_with_ball", "formation_without_ball", "team", "players", "tune")


class TacticError(ValueError):
    """The description cannot be used; the message says where and why."""


def _fail(where: str, what: Message) -> None:
    raise TacticError(say("tactic.at", "{where}: {problem}", where=where, problem=what) if where else what)


# What a word in a description can be: `kind` of _known.
KINDS = {word: say(f"tactic.kind.{word}", word) for word in (
    "entry", "setting", "option", "number", "formation", "place", "role", "style", "restart", "condition", "score")}
KINDS["opponent"] = say("tactic.kind.opponent", "opponent (a shirt number also works)")


def _known(value: Any, known, where: str, kind: str) -> str:
    """`value` if it is one of `known`, otherwise an error that names the nearest."""
    if isinstance(value, bool) or not isinstance(value, str) or value not in known:
        near = difflib.get_close_matches(str(value), list(known), 1, 0.5)
        hint = say("tactic.nearest", "did you mean '{name}'?", name=near[0]) if near else say("tactic.choose", "choose from {names}", names=", ".join(known))
        _fail(where, say("tactic.unknown", "unknown {kind} '{value}', {hint}", kind=KINDS[kind], value=value, hint=hint))
    return value


def _mapping(value: Any, where: str) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        _fail(where, say("tactic.list", "must be a list of `name: value` lines"))
    return value


def read_tactic(text: str) -> dict:
    """The description as a dict; the layout is checked, the settings are not yet."""
    if len(text) > MAX_CHARS:
        _fail("", say("tactic.too_long", "the description is longer than {n} characters", n=MAX_CHARS))
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise TacticError(say("tactic.yaml", "not valid YAML: {error}", error=error)) from error
    if data is None:
        data = {}
    if not isinstance(data, dict):
        _fail("", say("tactic.start", "a description starts with lines like `formation: 4-3-3`"))
    for key in data:
        _known(key, _KEYS, "description", "entry")
    return data


# ── settings → numbers ───────────────────────────────────────────────


def _apply(numbers: dict, effect: dict[str, Any]) -> None:
    for key, value in effect.items():
        if key[-1] == "+":
            numbers[key[:-1]] += value
        elif key[-1] == "*":
            numbers[key[:-1]] *= value
        else:
            numbers[key] = value


def _settings(numbers: dict, chosen: dict, table: dict[str, Setting], where: str) -> None:
    for key in chosen:
        _known(key, table, where, "setting")
    # In the order of the table, whatever the order in the file. Mentality comes first: it moves
    # other settings, and what is said about those in words counts more.
    for key in [key for key in table if key in chosen]:
        option = _known(chosen[key], table[key].options, f"{where} → {key}", "option")
        _apply(numbers, table[key].options[option])


def _tune(numbers: dict, tune: dict, where: str) -> None:
    for key, value in tune.items():
        _known(key, NUMBERS, where, "number")
        _, low, high, _ = NUMBERS[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            _fail(f"{where} → {key}", say("tactic.range", "must be a number from {low} to {high}", low=low, high=high))
        numbers[key] = value


def _limit(numbers: dict) -> dict:
    out = {}
    for key, value in numbers.items():
        if key in NUMBERS and value is not None:
            _, low, high, _ = NUMBERS[key]
            value = max(low, min(high, value))
        out[key] = round(value, 5) if isinstance(value, float) else value
    return out


# ── players ──────────────────────────────────────────────────────────


def _formation(value: Any, where: str) -> dict[str, tuple[str, float]] | None:
    if value in (None, "auto"):
        return None
    return {"GK": ("GK", 0.0), **FORMATIONS[_known(value, FORMATIONS, where, "formation")]}


def _players(data: dict, places: dict | None, where: str) -> dict[str, dict]:
    """Settings of every place: those of its groups first, then its own."""
    out: dict[str, dict] = {place: {} for place in places or {}}
    for key in data:
        if key not in GROUPS:
            if places is None:
                _fail(f"{where} → {key}", say("tactic.formation_or_group", "choose a `formation` first, or describe a group: {groups}", groups=", ".join(GROUPS)))
            _known(key, (*places, *GROUPS), where, "place")
        _mapping(data[key], f"{where} → {key}")
    for key in sorted(data, key=lambda k: (k not in GROUPS, -len(GROUPS.get(k, ())))):
        for place, (line, _) in (places or {}).items():
            if place == key or line in GROUPS.get(key, ()):
                out[place] = {**out[place], **(data[key] or {})}
    return out


def _player_numbers(team: dict, entry: dict, line: str, order: list[str], where: str) -> dict:
    numbers, entry = dict(team), dict(entry)
    tune = _mapping(entry.pop("tune", None), f"{where} → tune")
    role = entry.pop("role", None)
    look_for = entry.pop("look_for", None)
    marks = entry.pop("mark", None)
    for key in ("note", "with_ball", "without_ball"):      # for the reader, and for the shapes (see _shape)
        entry.pop(key, None)
    if line != "GK":
        for key in entry:
            if key in PLAYER and PLAYER[key].group == "Goalkeeper":
                _fail(f"{where} → {key}", say("tactic.keeper_only", "is only for the goalkeeper"))
    if role is not None:
        _known(role, ROLES, where, "role")
        if line not in ROLES[role]["lines"]:
            _fail(where, say("tactic.wrong_place", "'{role}' does not play here", role=role))
        entry = {**ROLES[role]["settings"], **entry}
    _settings(numbers, entry, PLAYER, where)
    if look_for is not None:
        names = look_for if isinstance(look_for, list) else [look_for]
        numbers["to"] = {order.index(_known(name, order, f"{where} → look_for", "place")): 1.0 for name in names}
    if marks is not None:
        if isinstance(marks, bool) or not (isinstance(marks, int) and 1 <= marks <= 99):
            _known(marks, OPPONENTS, f"{where} → mark", "opponent")
        numbers["target"] = marks
    _tune(numbers, tune, f"{where} → tune")
    return _limit(numbers)


def _plan(data: dict, places: dict | None, where: str = "") -> list[dict]:
    """The numbers of every player, in roster order; one entry for everybody without a formation."""
    at = f"{where} → " if where else ""
    style = data.get("style") or "balanced"
    team = {**STYLES[_known(style, STYLES, f"{at}style", "style")], **_mapping(data.get("team"), f"{at}team")}
    tune, hub = _mapping(data.get("tune"), f"{at}tune"), {}

    def numbers_of(place: str = "", line: str = "", entry: dict | None = None) -> dict:
        """What the team says, on top of the usual role of a man who has none. His own settings come later."""
        numbers = {key: default for key, (default, *_) in NUMBERS.items()} | {"hub": hub, "to": {}, "target": None, "corner": None}
        role = usual_role(place, line) if entry is not None and entry.get("role") is None else None
        if role:
            _settings(numbers, {key: option for key, option in ROLES[role]["settings"].items() if key not in entry}, PLAYER, at)
            numbers["free"] = 0      # nobody has told him to roam: he only looks around a little more than others
        _settings(numbers, team, TEAM, f"{at}team")
        _tune(numbers, tune, f"{at}tune")
        return numbers

    numbers_of()
    order = list(places or {})
    hubs = data.get("playmakers") or []
    for n, name in enumerate(hubs if isinstance(hubs, list) else [hubs]):
        if places is None:
            _fail("playmakers", say("tactic.formation_first", "choose a `formation` first"))
        hub[order.index(_known(name, order, "playmakers", "place"))] = 0.5 if n else 1.0
    entries = _mapping(data.get("players"), f"{at}players")
    chosen = _players(entries, places, f"{at}players")
    if places is None:
        # the squad decides who plays where: one set of numbers for each line
        lines = ("GK", "CB", "FB", "WB", "DM", "CM", "AM", "WM", "WG", "ST")
        chosen = _players(entries, {line: (line, 0.0) for line in lines}, f"{at}players")
        return [{"place": line, **_player_numbers(numbers_of(line, line, chosen[line]), chosen[line], line, [], f"{at}players → {line}")} for line in lines]
    return [_player_numbers(numbers_of(place, line, chosen[place]), chosen[place], line, order, f"{at}players → {place}") for place, (line, _) in places.items()]


def _shape(data: dict, places: dict | None, phase: str) -> list[tuple[str, float]] | None:
    """Where everybody stands in the formation with or without the ball, in roster order."""
    key = f"formation_{phase}"
    shape = _formation(data.get(key) or (USUAL_WITHOUT_BALL.get(data.get("formation")) if phase == "without_ball" else None), key)
    entries = _mapping(data.get("players"), "players")
    named = {place: entry[phase] for place, entry in entries.items() if isinstance(entry, dict) and entry.get(phase) is not None}
    if not shape:
        if named:
            _fail(f"players → {next(iter(named))} → {phase}", say("tactic.needs", "needs a `{key}` too", key=key))
        return None
    if not places:
        _fail(key, say("tactic.needs", "needs a `{key}` too", key="formation"))
    fixed: dict[int, int] = {}
    for place, there in named.items():
        where = f"players → {place} → {phase}"
        if place not in places:
            _fail(where, say("tactic.one_player", "belongs to one player, not to a group"))
        index = list(shape).index(_known(there, shape, where, "place"))
        if index in fixed.values():
            _fail(where, say("tactic.taken", "{place} is taken already", place=there))
        fixed[list(places).index(place)] = index
    return _pair_up(list(places.values()), list(shape.values()), fixed)


def _pair_up(first: list[tuple[str, float]], second: list[tuple[str, float]], fixed: dict[int, int]) -> list[tuple[str, float]]:
    """Who takes which place of the second formation: those in `fixed` where it says, the others the shortest way."""
    depth = {"GK": -9.0, "CB": 0.0, "FB": 0.05, "WB": 0.1, "DM": 0.25, "CM": 0.3, "WM": 0.36, "AM": 0.42, "WG": 0.5, "ST": 0.6}

    def way(a, b):
        return ((depth[a[0]] - depth[b[0]]) * 1.5) ** 2 + (a[1] - b[1]) ** 2

    rest = iter([slot for n, slot in enumerate(second) if n not in fixed.values()])
    out = [second[fixed[i]] if i in fixed else next(rest) for i in range(len(first))]
    better = True
    while better:
        better = False
        for i in range(len(out)):
            for j in range(i):
                if i not in fixed and j not in fixed and way(first[i], out[j]) + way(first[j], out[i]) < way(first[i], out[i]) + way(first[j], out[j]) - 1e-9:
                    out[i], out[j], better = out[j], out[i], True
    return out


def _takers(value: Any, places: dict | None) -> dict[str, list[int]]:
    """Restart → places in the squad, the first choice first."""
    out = {}
    for key, names in _mapping(value, "takers").items():
        kind = TAKERS[_known(key, TAKERS, "takers", "restart")]
        if places is None:
            _fail("takers", say("tactic.formation_first", "choose a `formation` first"))
        out[kind] = [list(places).index(_known(name, places, f"takers → {key}", "place"))
                     for name in (names if isinstance(names, list) else [names])]
    return out


# ── changes and code ─────────────────────────────────────────────────


def _when(value: Any, where: str) -> tuple[float, float, int, int]:
    when = _mapping(value, where)
    if not when:
        _fail(where, say("tactic.say_when", "say when: `from_minute`, `to_minute` or `score`"))
    for key in when:
        _known(key, ("from_minute", "to_minute", "score"), where, "condition")
    start, end = when.get("from_minute", 0), when.get("to_minute", 999)
    for key, minute in (("from_minute", start), ("to_minute", end)):
        if isinstance(minute, bool) or not isinstance(minute, (int, float)) or minute < 0:
            _fail(f"{where} → {key}", say("tactic.minute", "must be a minute of a 90-minute match"))
    return (start, end, *SCORES[_known(when.get("score", "any"), SCORES, f"{where} → score", "score")])


def _code(value: Any) -> tuple[str, list[str]]:
    """The team's own code and the hooks it defines."""
    if value in (None, ""):
        return "", []
    if not isinstance(value, str):
        _fail("code", say("tactic.code_text", "must be text: `code: |` and the code indented below it"))
    try:
        tree = ast.parse(value)
    except SyntaxError as error:
        raise TacticError(say("tactic.code_line", "code: line {line}: {error}", line=error.lineno, error=error.msg)) from error
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    if "decide" in names:
        _fail("code", say("tactic.no_decide", "decide() belongs to the base tactic; write the hooks {hooks}", hooks=", ".join(HOOKS)))
    taken = {node.name for node in ast.parse(BASE.read_text(encoding="utf-8")).body if isinstance(node, ast.FunctionDef)}
    if taken & set(names):
        _fail("code", say("tactic.name_taken", "the name {name}() is used by the base tactic, choose another", name=sorted(taken & set(names))[0]))
    hooks = [name for name in names if name in HOOKS]
    if not hooks:
        _fail("code", say("tactic.no_hook", "defines none of the hooks {hooks}", hooks=", ".join(HOOKS)))
    return value.rstrip("\n") + "\n", hooks


# ── the strategy ─────────────────────────────────────────────────────


def compile_tactic(text: str) -> str:
    """Source of the Python strategy that plays this description. TacticError says what is wrong with it."""
    data = read_tactic(text)
    places = _formation(data.get("formation"), "formation")
    with_ball, without_ball = _shape(data, places, "with_ball"), _shape(data, places, "without_ball")
    plans = [(None, _plan(data, places), {})]
    changes = data.get("changes") or []
    if not isinstance(changes, list) or len(changes) > MAX_CHANGES:
        _fail("changes", say("tactic.changes", "must be a list of up to {n} entries", n=MAX_CHANGES))
    for n, change in enumerate(changes, 1):
        where = f"changes {n}"
        change = _mapping(change, where)
        for key in change:
            _known(key, _CHANGE_KEYS, where, "entry")
        # the same tactic, with what the change says on top
        players = dict(_mapping(data.get("players"), "players"))
        for place, entry in _mapping(change.get("players"), f"{where} → players").items():
            players[place] = {**(players.get(place) or {}), **_mapping(entry, f"{where} → players → {place}")}
        merged = {**data, "style": change.get("style") or data.get("style"), "players": players,
                  "team": {**(data.get("team") or {}), **_mapping(change.get("team"), f"{where} → team")},
                  "tune": {**(data.get("tune") or {}), **_mapping(change.get("tune"), f"{where} → tune")}}
        # Another shape from now on: who stands where in it says this change, not the description of the usual one.
        shapes = {name: _shape({**data, f"formation_{phase}": change[f"formation_{phase}"], "players": change.get("players")}, places, phase)
                  for name, phase in (("with", "with_ball"), ("back", "without_ball")) if change.get(f"formation_{phase}")}
        plans.append((_when(change.get("when"), f"{where} → when"), _plan(merged, places, where), shapes))
    code, hooks = _code(data.get("code"))

    slots = list(places.values()) if places else None
    lines = [START, f"SLOTS = {slots!r}\n", f"SLOTS_WITH = {with_ball!r}\n", f"SLOTS_BACK = {without_ball!r}\n", "PLANS = [\n"]
    for when, players, shapes in plans:
        shape = "".join(f'"{name}": {slots_!r}, ' for name, slots_ in shapes.items())
        lines.append(f'    {{"when": {when!r}, {shape}"players": [\n')
        lines += [f"        {numbers!r},\n" for numbers in players]
        lines.append("    ]},\n")
    lines += ["]\n", f"TAKERS = {_takers(data.get('takers'), places)!r}\n", END]
    base = BASE.read_text(encoding="utf-8")
    source = base[:base.index(START)] + "".join(lines) + base[base.index(END) + len(END):]
    if code:
        source += "\n\n# ---------- the team's own code ----------\n" + code + "".join(f'HOOKS["{name}"] = {name}\n' for name in hooks)
    return source


# What a line-up on the screen says about the way a team plays.
_SHOWN = ("mentality", "defensive_line", "pressing")


def outline(text: str) -> dict:
    """The tactic in a few words, for the recording: formation, style, the main settings, and the place of every
    starter in roster order as [line, side]. Only what the description names itself."""
    data = read_tactic(text)
    team = _mapping(data.get("team"), "team")
    places = _formation(data.get("formation"), "formation")
    found = {"formation": data.get("formation"), "style": data.get("style"), "settings": {key: team[key] for key in _SHOWN if key in team},
             "places": [list(place) for place in places.values()] if places else None}
    return {key: value for key, value in found.items() if value}


class _Text(yaml.SafeDumper):
    """Writes code as a block, the way people write it."""


class _Line(dict):
    """Written on one line: {role: anchor, risk: safe}."""


class _Row(list):
    """Written on one line: [DM, LCM]."""


_Text.add_representer(_Line, lambda dumper, value: dumper.represent_mapping("tag:yaml.org,2002:map", value.items(), flow_style=True))
_Text.add_representer(_Row, lambda dumper, value: dumper.represent_sequence("tag:yaml.org,2002:seq", value, flow_style=True))
_Text.add_representer(str, lambda dumper, value: dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|" if "\n" in value else None))


def write_tactic(data: dict) -> str:
    """The description as text, in the usual order, without empty parts."""
    def full(value):
        if isinstance(value, dict):
            value = {key: full(part) for key, part in value.items()}
            return {key: part for key, part in value.items() if part not in (None, "", {}, [])}
        return [full(part) for part in value] if isinstance(value, list) else value

    def one_line(part: dict) -> dict:
        """Players, conditions and lists of places read best on one line each."""
        part = dict(part)
        if isinstance(part.get("players"), dict):
            part["players"] = {place: _Line({key: _Row(value) if isinstance(value, list) else value for key, value in entry.items()})
                               if isinstance(entry, dict) else entry for place, entry in part["players"].items()}
        if isinstance(part.get("when"), dict):
            part["when"] = _Line(part["when"])
        if isinstance(part.get("playmakers"), list):
            part["playmakers"] = _Row(part["playmakers"])
        if isinstance(part.get("takers"), dict):
            part["takers"] = _Line({k: _Row(v) if isinstance(v, list) else v for k, v in part["takers"].items()})
        if isinstance(part.get("changes"), list):
            part["changes"] = [one_line(change) if isinstance(change, dict) else change for change in part["changes"]]
        return part

    data = one_line(full(data))
    order = sorted(data, key=lambda key: _KEYS.index(key) if key in _KEYS else len(_KEYS))
    return yaml.dump({key: data[key] for key in order}, Dumper=_Text, sort_keys=False, allow_unicode=True, width=120)


def check_tactic(text: str) -> str | None:
    """What is wrong with a description, or None."""
    try:
        compile_tactic(text)
    except TacticError as error:
        return str(error)            # a Message: the page can translate it
    return None

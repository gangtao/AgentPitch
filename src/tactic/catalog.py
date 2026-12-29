"""What a tactic can be described with, for the editor, the documentation and the prompt."""
from __future__ import annotations

from src.languages import languages
from src.tactic.compiler import SCORES
from src.tactic.presets import FORMATIONS, GROUPS, PLACES, ROLES, STYLES
from src.tactic.settings import NUMBERS, OPPONENTS, PLAYER, TEAM, Setting

HOOK_HELP = {
    "position": "where he stands when nothing else is to be done: return (x, y)",
    "on_ball": "he has the ball in open play",
    "support": "a team-mate has the ball",
    "defend": "an opponent has the ball",
    "loose_ball": "nobody has the ball",
    "corner": "a corner is about to be taken, for us or against us",
    "restart": "any other restart (also corners when there is no `corner`)",
    "goalkeeper": "the goalkeeper, always",
}


def _settings(table: dict[str, Setting]) -> list[dict]:
    return [{"id": s.id, "group": s.group, "label": s.label, "help": s.help, "options": list(s.options), "usual": s.usual}
            for s in table.values()]


def catalog() -> dict:
    return {
        "team": _settings(TEAM),
        "player": _settings(PLAYER),
        "formations": {name: [{"place": "GK", "line": "GK", "side": 0.0}, *({"place": place, "line": line, "side": side}
                       for place, (line, side) in places.items())] for name, places in FORMATIONS.items()},
        "styles": STYLES,
        "roles": {name: {"lines": list(role["lines"]), "settings": role["settings"]} for name, role in ROLES.items()},
        "places": PLACES,
        "groups": {name: list(lines) for name, lines in GROUPS.items()},
        "opponents": OPPONENTS,
        "scores": list(SCORES),
        "numbers": {name: {"usual": usual, "from": low, "to": high, "help": text} for name, (usual, low, high, text) in NUMBERS.items()},
        "hooks": HOOK_HELP,
    }


def _words(name: str) -> str:
    return name.replace("_", " ")


def texts() -> dict[str, str]:
    """Everything a tactic can be described with, in English words: key of a language file → text.

    A language file translates them by these keys (`tools/languages.py` lists what is
    missing). The words in the files, the API and the engine stay the ids.
    """
    out = {}
    for kind, table in (("team", TEAM), ("player", PLAYER)):
        for s in table.values():
            out |= {f"tactic.group.{_slug(s.group)}": s.group, f"tactic.{kind}.{s.id}.label": s.label, f"tactic.{kind}.{s.id}.help": s.help}
            out |= {f"tactic.{kind}.{s.id}.option.{option}": _words(option) for option in s.options}
    for kind, names in (("role", ROLES), ("style", STYLES), ("who", GROUPS), ("score", SCORES), ("hook", HOOK_HELP)):
        out |= {f"tactic.{kind}.{name}": _words(name) for name in names}
    out |= {f"tactic.place.{name}": text for name, text in PLACES.items()}
    out |= {f"tactic.opponent.{name}": text for name, text in OPPONENTS.items()}
    return out | {f"tactic.number.{name}": text for name, (*_, text) in NUMBERS.items()}


def _slug(group: str) -> str:
    return group.lower().replace(" ", "_")


def _options(setting: Setting, words: dict[str, str] | None = None, kind: str = "") -> str:
    def shown(option: str) -> str:
        name = f"{option} {words[f'tactic.{kind}.{setting.id}.option.{option}']}" if words else option
        return f"**{name}**" if option == setting.usual else name

    return (", " if not words else "、").join(map(shown, setting.options))


def for_prompt() -> dict[str, str]:
    """What the prompt for a described tactic needs to know."""
    return {"reference": reference(numbers=False), "groups": ", ".join(f"`{name}`" for name in GROUPS),
            "opponents": ", ".join(f"`{name}`" for name in OPPONENTS), "scores": ", ".join(f"`{name}`" for name in SCORES if name != "any")}


# The headings of `reference` in other languages than English.
HEADINGS = {"zh": {
    "Team settings": "球队设置", "Player settings": "球员设置", "Setting": "设置", "Options": "选项", "What it does": "作用", "Styles": "风格", "Style": "风格",
    "Roles": "角色", "Role": "角色", "Plays as": "能踢的位置", "Formations": "阵型", "Formation": "阵型", "Places": "位置", "none": "无",
    "Numbers for `tune`": "`tune` 里的数值", "Number": "数值", "Usual": "默认", "From": "最小", "To": "最大", "by line": "随位置而定"}}


def reference(numbers: bool = True, language: str = "en") -> str:
    """The settings as Markdown tables (docs/tactics.md); what is in bold is the usual option.
    In another language every id has its name beside it: the files are written with the ids."""
    words = None if language == "en" else texts() | languages()[language]
    h = lambda text: HEADINGS.get(language, {}).get(text, text)  # noqa: E731
    row = lambda *cells: "| " + " | ".join(cells) + " |"  # noqa: E731
    named = lambda kind, name: f"`{name}` {words[f'tactic.{kind}.{name}']}" if words else f"`{name}`"  # noqa: E731
    out = []
    for kind, title, table in (("team", "Team settings", TEAM), ("player", "Player settings", PLAYER)):
        out += [f"### {h(title)}", ""]
        for group in dict.fromkeys(s.group for s in table.values()):
            out += [f"**{words[f'tactic.group.{_slug(group)}'] if words else group}**", "", row(h("Setting"), h("Options"), h("What it does")), "|---|---|---|"]
            out += [row(f"`{s.id}` {words[f'tactic.{kind}.{s.id}.label']}" if words else f"`{s.id}`", _options(s, words, kind),
                        words[f"tactic.{kind}.{s.id}.help"] if words else s.help) for s in table.values() if s.group == group]
            out.append("")
    out += [f"### {h('Styles')}", "", row(h("Style"), h("Team settings")), "|---|---|"]
    out += [row(named("style", name), ", ".join(f"{k}: {v}" for k, v in style.items()) or h("none")) for name, style in STYLES.items()]
    out += ["", f"### {h('Roles')}", "", row(h("Role"), h("Plays as"), h("Player settings")), "|---|---|---|"]
    out += [row(named("role", name), ", ".join(role["lines"]), ", ".join(f"{k}: {v}" for k, v in role["settings"].items()) or h("none"))
            for name, role in ROLES.items()]
    out += ["", f"### {h('Formations')}", "", row(h("Formation"), h("Places")), "|---|---|"]
    out += [row(f"`{name}`", f"GK, {', '.join(places)}") for name, places in FORMATIONS.items()]
    if not numbers:
        return "\n".join(out) + "\n"
    out += ["", f"### {h('Numbers for `tune`')}", "", row(*map(h, ("Number", "Usual", "From", "To", "What it does"))), "|---|---|---|---|---|"]
    out += [row(f"`{name}`", h("by line") if usual is None else str(usual), str(low), str(high), words[f"tactic.number.{name}"] if words else text)
            for name, (usual, low, high, text) in NUMBERS.items()]
    return "\n".join(out) + "\n"

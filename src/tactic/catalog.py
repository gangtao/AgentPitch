"""What a tactic can be described with, for the editor, the documentation and the prompt."""
from __future__ import annotations

from src.tactic.compiler import HOOKS, SCORES
from src.tactic.presets import FORMATIONS, GROUPS, ROLES, STYLES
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
        "groups": {name: list(lines) for name, lines in GROUPS.items()},
        "opponents": OPPONENTS,
        "scores": list(SCORES),
        "numbers": {name: {"usual": usual, "from": low, "to": high, "help": text} for name, (usual, low, high, text) in NUMBERS.items()},
        "hooks": HOOK_HELP,
    }


def _options(setting: Setting) -> str:
    return ", ".join(f"**{option}**" if option == setting.usual else option for option in setting.options)


def for_prompt() -> dict[str, str]:
    """What the prompt for a described tactic needs to know."""
    return {"reference": reference(numbers=False), "groups": ", ".join(f"`{name}`" for name in GROUPS),
            "opponents": ", ".join(f"`{name}`" for name in OPPONENTS), "scores": ", ".join(f"`{name}`" for name in SCORES if name != "any")}


def reference(numbers: bool = True) -> str:
    """The settings as Markdown tables (docs/tactics.md); what is in bold is the usual option."""
    out = []
    for title, table in (("Team settings", TEAM), ("Player settings", PLAYER)):
        out += [f"### {title}", ""]
        for group in dict.fromkeys(s.group for s in table.values()):
            out += [f"**{group}**", "", "| Setting | Options | What it does |", "|---|---|---|"]
            out += [f"| `{s.id}` | {_options(s)} | {s.help} |" for s in table.values() if s.group == group]
            out.append("")
    out += ["### Styles", "", "| Style | Team settings |", "|---|---|"]
    out += [f"| `{name}` | {', '.join(f'{k}: {v}' for k, v in style.items()) or 'none'} |" for name, style in STYLES.items()]
    out += ["", "### Roles", "", "| Role | Plays as | Player settings |", "|---|---|---|"]
    out += [f"| `{name}` | {', '.join(role['lines'])} | {', '.join(f'{k}: {v}' for k, v in role['settings'].items()) or 'none'} |"
            for name, role in ROLES.items()]
    out += ["", "### Formations", "", "| Formation | Places |", "|---|---|"]
    out += [f"| `{name}` | GK, {', '.join(places)} |" for name, places in FORMATIONS.items()]
    if not numbers:
        return "\n".join(out) + "\n"
    out += ["", "### Numbers for `tune`", "", "| Number | Usual | From | To | What it does |", "|---|---|---|---|---|"]
    out += [f"| `{name}` | {'by line' if usual is None else usual} | {low} | {high} | {text} |" for name, (usual, low, high, text) in NUMBERS.items()]
    return "\n".join(out) + "\n"

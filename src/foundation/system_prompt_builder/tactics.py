"""Tactical knowledge for the strategy prompts: the soccer-tactics skill.

The skill in `skills/soccer-tactics/` is an ordinary skill folder (SKILL.md plus
reference files), so assistants that support skills can use it directly. A model
that writes a strategy for a match gets a single prompt and cannot open files.
For it, this module picks what the request is about: the playbook always, plus
the formations, styles, roles and set pieces the user names, in English or
Chinese.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

SKILL_DIR = Path(__file__).parent / "skills" / "soccer-tactics"
# Which references are searched, in order of importance when space is short.
SEARCHED = ("formations", "styles", "roles", "principles", "set-pieces")
MAX_DETAIL_CHARS = 16_000        # about 4,500 tokens of named topics
_CJK = re.compile(r"[\u3400-\u9fff]")


@dataclass(frozen=True)
class Topic:
    """One `## ` section of a reference file."""

    file: str
    title: str
    names: tuple[str, ...]       # title and aliases, lower case
    roles: tuple[str, ...]       # titles of the roles a formation usually has
    text: str


def _field(body: str, name: str) -> list[str]:
    found = re.search(rf"^{name}:\s*(.+)$", body, re.MULTILINE)
    return [part.strip().lower() for part in found[1].split(",") if part.strip()] if found else []


def _sections(name: str) -> list[tuple[str, str]]:
    text = (SKILL_DIR / "references" / f"{name}.md").read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    return [(part.split("\n", 1)[0].strip(), part.split("\n", 1)[1].strip()) for part in parts]


@lru_cache(maxsize=1)
def topics() -> tuple[Topic, ...]:
    out = []
    for file in SEARCHED:
        for title, body in _sections(file):
            shown = re.sub(r"^(Aliases|Roles):.*\n", "", body, flags=re.MULTILINE).strip()
            out.append(Topic(file, title, (title.lower(), *_field(body, "Aliases")),
                             tuple(_field(body, "Roles")), f"### {title}\n{shown}"))
    return tuple(out)


@lru_cache(maxsize=1)
def playbook() -> str:
    """The part of SKILL.md that is useful without the other files."""
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    return text[text.index("### Coordinates"):].strip()


@lru_cache(maxsize=1)
def code_patterns() -> str:
    """Tested Python example with advice on how to adapt it."""
    return "\n\n".join(f"### {title}\n{body}" for title, body in _sections("code-patterns"))


def _pattern(name: str) -> re.Pattern[str]:
    if _CJK.search(name):
        return re.compile(re.escape(name))
    # "4 4 2", "4-4-2" and "false nine", "false-nine" are the same; plurals count.
    loose = r"[\s-]+".join(re.escape(part) for part in re.split(r"[\s-]+", name))
    # Not \w: it includes Chinese characters, which may follow without a space.
    return re.compile(rf"(?<![a-z0-9-]){loose}s?(?![a-z0-9-])")


def find(request: str) -> list[Topic]:
    """Topics named in `request`. The longest name wins: an "inverted full-back"
    is not also a "full-back"."""
    left = request.lower()
    named = sorted(((name, topic) for topic in topics() for name in topic.names),
                   key=lambda pair: -len(pair[0]))
    hits: list[Topic] = []
    for name, topic in named:
        left, count = _pattern(name).subn(" | ", left)
        if count and topic not in hits:
            hits.append(topic)
    order = list(topics())
    return sorted(hits, key=order.index)


def details(request: str, limit: int = MAX_DETAIL_CHARS) -> str:
    """Text of the topics named in `request`, at most `limit` characters.

    A formation brings the roles it usually has, unless the request names roles.
    """
    chosen = find(request)
    if not any(topic.file == "roles" for topic in chosen):
        wanted = [role for topic in chosen for role in topic.roles]
        chosen += [t for role in dict.fromkeys(wanted) for t in topics()
                   if t.file == "roles" and t.title.lower() == role]
    texts, used = [], 0
    for topic in chosen:
        if used + len(topic.text) <= limit:
            texts.append(topic.text)
            used += len(topic.text)
    return "\n\n".join(texts)


def for_prompt(request: str = "", language: str = "python", code: bool = True) -> str:
    """Tactics section of a strategy prompt."""
    parts = [playbook()]
    named = details(request)
    if named:
        parts.append("### Details for this request\n\n" + named)
    if code and language == "python":
        parts.append(code_patterns())
    return "\n\n".join(parts)

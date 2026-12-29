"""Look after the languages of the interface (issue #321).

    python tools/languages.py            what is missing in which language, with the English text
    python tools/languages.py --write    also copy lang.js and the texts of the replay viewer into match-viewer.html

tests/unit/test_languages.py uses the same functions.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.languages import SOURCE, languages  # noqa: E402
from src.tactic.catalog import texts as tactic_texts  # noqa: E402

STATIC = ROOT / "src" / "api" / "http_server" / "static"
VIEWER = ROOT / "tools" / "match-viewer.html"
BEGIN, END = "<!-- languages: written by tools/languages.py -->\n", "<!-- end of languages -->\n"


def api_texts() -> dict[str, str]:
    """`api.<code>` → English, from every say("code", "text") in src."""
    found = {}
    for path in sorted((ROOT / "src").rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        if "say(" not in source or path.name == "languages.py" and "def say" not in source:
            continue
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "say" and isinstance(node.args[0], ast.Constant):
                found.setdefault(f"api.{node.args[0].value}", set()).add(node.args[1].value)
    twice = {code: texts for code, texts in found.items() if len(texts) > 1}
    if twice:
        raise ValueError(f"one code, two texts: {twice}")
    from src.tactic.compiler import KINDS
    return {code: texts.pop() for code, texts in found.items()} | {f"api.{word.code}": str(word) for word in KINDS.values()}


def expected() -> dict[str, str | dict]:
    """Every text a language has to have, with the English one: those of the page, of the API and of the tactics."""
    return languages()[SOURCE] | api_texts() | tactic_texts()


def scripts() -> list[Path]:
    return [path for path in sorted(STATIC.glob("*.js")) if path.name not in ("highlight.min.js", "pitch3d.js")]


def used_in(source: str, keys) -> set[str]:
    """The keys that a page or script names: whole in quotes, or the beginning in `beginning.${…}`."""
    whole = set(re.findall(r"""["'`]([a-z][\w]*(?:\.[\w-]+)+)["'`]""", source))
    begins = tuple(re.findall(r"`([a-z]\w*\.(?:[\w-]+\.)*(?:[\w]+_)?)\$\{", source))
    # `${pass}_to`: a key that is made longer
    longer = {f"{key}{end}" for end in re.findall(r"`\$\{\w+\}(_\w+)`", source) for key in whole}
    return {key for key in keys if key in whole or key in longer or begins and key.startswith(begins)}


def viewer_block() -> str:
    """The languages for match-viewer.html: only the texts it uses."""
    page = VIEWER.read_text(encoding="utf-8")
    page = page[:page.index(BEGIN)] + page[page.index(END):] if BEGIN in page else page
    used = used_in(page, expected()) | {"language.name", "language.locale", "list.semicolon"}
    texts = {code: {key: text for key, text in texts.items() if key in used} for code, texts in languages().items()}
    data = json.dumps(texts, ensure_ascii=False, separators=(",", ":"), sort_keys=True).replace("</", "<\\/")
    return f"{BEGIN}<script>\nvar AP_LANGUAGES = {data};\n</script>\n<script>\n{(STATIC / 'lang.js').read_text(encoding='utf-8')}</script>\n{END}"


def write_viewer() -> None:
    page = VIEWER.read_text(encoding="utf-8")
    if BEGIN in page:
        page = page[:page.index(BEGIN)] + viewer_block() + page[page.index(END) + len(END):]
    else:
        at = page.index("<script>\n'use strict';")
        page = page[:at] + viewer_block() + "\n" + page[at:]
    VIEWER.write_text(page, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="update tools/match-viewer.html")
    args = parser.parse_args()
    wanted = expected()
    for code, texts in languages().items():
        if code == SOURCE:
            continue
        missing, extra = [key for key in wanted if key not in texts], [key for key in texts if key not in wanted]
        print(f"{code}: {len(wanted) - len(missing)} of {len(wanted)} texts")
        for key in missing:
            print(f"  missing {json.dumps(key)}: {json.dumps(wanted[key], ensure_ascii=False)}")
        for key in extra:
            print(f"  not needed {key}")
    if args.write:
        write_viewer()


if __name__ == "__main__":
    main()

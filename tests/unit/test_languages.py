"""Languages of the interface (issue #321): complete, used, and nothing beside them."""
import json
import re
from pathlib import Path

import pytest
import yaml
from pydantic import BaseModel, Field, ValidationError

from src import tactics_library
from src.languages import as_json, invalid, languages, say
from src.tactic.catalog import reference
from tests.lang import speak
from tests.unit.js_strings import html_texts, literals
from tools.languages import BEGIN, END, STATIC, VIEWER, expected, scripts, used_in, viewer_block

LANGUAGES = languages()
OTHERS = sorted(set(LANGUAGES) - {"en"})
INDEX = (STATIC / "index.html").read_text(encoding="utf-8")
_PAGE = VIEWER.read_text(encoding="utf-8")
VIEWER_PAGE = _PAGE[:_PAGE.index(BEGIN)] + _PAGE[_PAGE.index(END):]      # without the texts themselves
SOURCES = {path.name: path.read_text(encoding="utf-8") for path in scripts()} | {"index.html": INDEX, "match-viewer.html": VIEWER_PAGE}
_IN_HTML = re.compile(r'data-t(?:-[\w-]+)?="([^"]+)"')


def _forms(text):
    return list(text.values()) if isinstance(text, dict) else [text]


def _places(text):
    return set(re.findall(r"\{(\w+)\}", " ".join(_forms(text))))


# ── the files ────────────────────────────────────────────────────────


@pytest.mark.parametrize("code", OTHERS)
def test_a_language_has_every_text_and_no_more(code):
    """`python tools/languages.py` lists what is missing, with the English text."""
    wanted = expected()
    assert [key for key in wanted if key not in LANGUAGES[code]] == []
    assert [key for key in LANGUAGES[code] if key not in wanted] == []


@pytest.mark.parametrize("code", OTHERS)
def test_a_translation_has_a_place_for_every_name_and_number(code):
    wanted = expected()
    # a number can be left out where one form means exactly one: "{teams} rests"
    wrong = {key: text for key, text in LANGUAGES[code].items() if _places(text) - {"n"} != _places(wanted[key]) - {"n"}}
    assert wrong == {}


@pytest.mark.parametrize("code", LANGUAGES)
def test_texts_can_stand_in_html(code):
    assert [key for key, text in LANGUAGES[code].items() if re.search(r'[<>&"]', " ".join(_forms(text)))] == []


def test_every_text_is_used():
    keys = LANGUAGES["en"]
    used = set().union(*(used_in(source, keys) | set(_IN_HTML.findall(source)) for source in SOURCES.values()))
    assert [key for key in keys if key not in used and not key.startswith("builtin.")] == []


@pytest.mark.parametrize("name", SOURCES)
def test_every_text_that_is_asked_for_exists(name):
    source = re.sub(r"^\s*//.*$", "", SOURCES[name], flags=re.M)
    asked = set(re.findall(r"""\btr\(['"]([\w.-]+)['"]""", source)) | set(_IN_HTML.findall(source))
    assert [key for key in sorted(asked) if key not in LANGUAGES["en"]] == []


def test_the_names_that_agent_pitch_brings_are_translated_as_they_are_written():
    from src.api.http_server import app
    source = Path(app.__file__).read_text(encoding="utf-8") + "".join(p.read_text(encoding="utf-8") for p in Path("src/strategy").glob("*.*"))
    for key, text in LANGUAGES["en"].items():
        assert not key.startswith("builtin.") or text in source, key


# ── nothing beside them ──────────────────────────────────────────────


@pytest.mark.parametrize("name", ["index.html", "match-viewer.html"])
def test_a_page_has_no_text_of_its_own(name):
    """Every text in the HTML names its key, and is the English one."""
    page = SOURCES[name][SOURCES[name].index("<body"):]
    page = re.sub(r"<!--.*?-->|<script\b.*?</script>|<svg\b.*?</svg>", "", page, flags=re.S)
    english, own = LANGUAGES["en"], []
    for tag, text in re.findall(r"(<[^<>]*>)([^<>]+)", page):
        text = " ".join(text.split())
        key = re.search(r'data-t="([^"]+)"', tag)
        if key and not english[key[1]].startswith(text):          # a text with a link goes on after it
            own.append((key[1], text))
        if not key and re.search(r"[A-Za-z]{2,}", text):
            own.append(text)
    for tag in re.findall(r"<[^<>]*>", page):
        for attribute, text in re.findall(r'\s(title|aria-label|placeholder)="([^"]*)"', tag):
            key = re.search(rf'data-t-{attribute}="([^"]+)"', tag)
            if not key or english[key[1]] != text:
                own.append(text)
    allowed = {"AGENT PITCH", "Agent Pitch", "P AGENT PITCH", "T0000 / 0000", "and give the copy the other strategy."}
    assert [text for text in own if text not in allowed] == []


# scene3d.js is left out: its long texts are programs for the graphics card.
# What scripts write that is the same in every language: names, file names, keys, code, addresses.
_SAME = {"OpenAI", "Anthropic", "Gemini", "Agent Pitch — {}", "Agent Pitch {}", "Python", "JavaScript", "Rust", "URL", "GB", "MB", "KB", "xG", "my-tactic", "my-strategy", "generated-strategy",
         "match_config_name", "new_config_name", "#rrggbb", "https://api.example.com/v1", "&nbsp;", "Formation: {}.", "Style: {}.", "Roles: {}.",
         "Home", "Away", "Tackle", "Pass", "Clear", "Shoot", "Space", "Escape", "Enter", "Tab", "Goalkeeper", "Content-Type",
         "DOMContentLoaded", 'disabled title="{}"', "{}Section", '[lang] no text "{}"', "/Users/username"}
_DATA = re.compile(r"[A-Za-z0-9+/]{60,}=*")       # numbers of clips3d.js, and the signs they are written with
_BEFORE = re.compile(r"(?:console\.\w+|querySelector(?:All)?|closest|matches\?*\.?|new Error|createElement|Selectors =|[cC]lass(?:Name)? =[^;]*|\.font =|run:|open:|method:|===|!==)\s*\(?\s*$")
_TEXT = re.compile(r"[A-Z][a-z]{2,}|[a-z]{2,} [a-z]{2,}|\{\} [a-z]{2,}|[A-Z]{4,}")


@pytest.mark.parametrize("name", [n for n in SOURCES if n not in ("index.html", "scene3d.js")])
def test_a_script_has_no_text_of_its_own(name):
    source = SOURCES[name]
    if name == "match-viewer.html":
        source = "\n".join(script for script in re.findall(r"<script>(.*?)</script>", source, re.S) if not re.search(r"window\.(Pitch|Scene|Motion)3D = ", script))
    own = []
    for kind, text, before in literals(source):
        if re.match(r'\s*(//|"""|use strict)', text):           # code to start from; the directive
            continue
        if _DATA.fullmatch(text):
            continue
        if "<" in text:
            found = html_texts(text)
        else:
            found = [text] if _TEXT.search(text) and not _BEFORE.search(before) else []
        own += [t for t in found if t not in _SAME and not re.fullmatch(r"[a-z][\w./#:-]*", t)]      # not a word: an id, an event
    assert own == []


def test_the_replay_viewer_carries_its_texts():
    """`python tools/languages.py --write` after a change of lang.js, a language or the viewer."""
    page = VIEWER.read_text(encoding="utf-8")
    assert page[page.index(BEGIN):page.index(END) + len(END)] == viewer_block()


# ── the reader's language ────────────────────────────────────────────


def _js(script, language="en", names=None, before=""):
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval(before or "0")
    return json.loads(speak(context, language, names).eval(f"JSON.stringify({script})"))


def test_the_first_visit_follows_the_browser_and_a_choice_is_remembered():
    assert _js("tr('common.save')", "zh-CN") == "保存"
    assert _js("tr('common.save')", "de-DE") == "Save"
    assert _js("tr('common.save')", "en-GB", before="globalThis.localStorage = { getItem: () => 'zh' };") == "保存"
    assert _js("(Lang.choose('zh'), [tr('common.save'), kept])", before="globalThis.kept = ''; globalThis.localStorage = { getItem: () => null, setItem: (k, v) => { kept = v; } };") == ["保存", "zh"]


def test_a_missing_text_is_shown_in_english():
    assert _js("(delete AP_LANGUAGES.zh['common.save'], tr('common.save'))", "zh") == "Save"
    assert _js("Lang.or('tactic.team.new_one.label', 'New one')", "zh") == "New one"


def test_numbers_choose_the_form():
    assert _js("[0, 1, 2].map((n) => tr('count.match', { n }))") == ["0 matches", "1 match", "2 matches"]
    assert _js("[1, 2].map((n) => tr('count.match', { n }))", "zh") == ["1 场比赛", "2 场比赛"]


def test_the_api_says_what_is_wrong_so_that_it_can_be_translated():
    inner = say("tactic.keeper_only", "is only for the goalkeeper")
    message = as_json(say("tactic.at", "{where}: {problem}", where="players → ST", problem=inner))
    assert message["detail"] == "players → ST: is only for the goalkeeper"
    assert _js(f"Lang.message({json.dumps(message)})", "zh") == "players → ST：只适用于门将"
    assert _js(f"Lang.message({json.dumps(message)})") == message["detail"]
    assert _js("[Lang.message({ detail: 'As it is' }), Lang.message(null)]", "zh") == ["As it is", ""]


def test_a_wrong_field_is_named_in_the_readers_language():
    class Form(BaseModel):
        seed: int = Field(ge=0)

    with pytest.raises(ValidationError) as caught:
        Form(seed=-1)
    [error] = caught.value.errors()
    assert _js(f"Lang.message({{ detail: [{json.dumps({'msg': error['msg'], **invalid(error)})}] }})", "zh") == "seed 不能小于 0"
    assert invalid({"type": "never_heard_of", "loc": ("a",)}) == {}


NAMES = {"zh": {"texts": {"River League": "河流联赛"}, "teams": {"River Otters": "河獭队"}, "players": {"River Otters": {"Ola Reed": "奥拉·里德"}},
                "strategies": {"otters": {"name": "急流"}}}}


def test_names_come_from_the_pack_and_stay_as_they_are_without_one():
    say_all = "[Lang.team('River Otters'), Lang.team('River Otters (press)'), Lang.team('Wolves'), Lang.player('Ola Reed', 'River Otters'), Lang.player('Ola Reed', 'Wolves'), Lang.text('River League'), Lang.strategy('press').name || 'press']"
    assert _js(say_all, "zh", NAMES) == ["河獭队", "河獭队 (press)", "Wolves", "奥拉·里德", "Ola Reed", "河流联赛", "press"]
    assert _js(say_all, "en", NAMES)[:4] == ["River Otters", "River Otters (press)", "Wolves", "Ola Reed"]
    assert _js("[Lang.team('Red Lions'), Lang.team('Home'), Lang.team('')]", "zh") == ["红狮队", "主队", ""]


# ── tactics ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("code", [c for c in OTHERS if (tactics_library.TRANSLATIONS / c).exists()])
def test_the_guide_has_the_same_topics_in_every_language(code):
    count = lambda text: [len(re.findall(p, text, re.M)) for p in (r"^\|", r"^- ", r"^\d+\. ", r"^```")]  # noqa: E731
    for english, other in zip(tactics_library.guide(), tactics_library.guide(code), strict=True):
        assert other["title"] != english["title"]
        for one, two in zip(english["topics"], other["topics"], strict=True):
            assert (two["id"], two["name"], two["choice"]) == (one["id"], one["title"], one["choice"])
            assert two["original"] == one["text"] and two["text"] != one["text"], one["title"]
            assert count(two["text"]) == count(one["text"]), one["title"]


def test_an_unknown_language_gets_the_english_guide():
    assert tactics_library.guide("xx") == tactics_library.guide()
    assert tactics_library.guide("../en") == tactics_library.guide()


def test_the_chinese_documentation_is_written_from_the_code():
    """`python tools/tactic_docs.py` writes the tables."""
    assert reference(language="zh") in Path("docs/tactics.zh-CN.md").read_text(encoding="utf-8")


def test_documentation_links_to_its_other_language():
    for english, chinese in (("README.md", "README.zh-CN.md"), ("docs/matches.md", "docs/matches.zh-CN.md"), ("docs/tactics.md", "docs/tactics.zh-CN.md")):
        assert f"({Path(chinese).name})" in Path(english).read_text(encoding="utf-8")
        assert f"({Path(english).name})" in Path(chinese).read_text(encoding="utf-8")


def test_words_in_chinese_stay_off_the_files():
    """What the form writes are the ids."""
    ids = yaml.safe_load("style: high_press\nplayers: {ST: {role: false_nine}}")
    from src.tactic import check_tactic, write_tactic
    assert check_tactic(write_tactic({"formation": "4-3-3", **ids})) is None

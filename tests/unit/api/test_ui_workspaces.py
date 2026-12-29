"""The two workspaces of the UI: Design prepares, Play plays (issue #237)."""
import json
import re
from pathlib import Path

import pytest

STATIC = Path("src/api/http_server/static")
SHELL = (STATIC / "shell.js").read_text(encoding="utf-8")
HTML = (STATIC / "index.html").read_text(encoding="utf-8")

PAGES = {m["id"]: m.groupdict() for m in re.finditer(
    r"\{ id: '(?P<id>\w+)', workspace: '(?P<workspace>\w+)', section: '(?P<section>\w+)'"
    r"(?:, subsection: '(?P<subsection>\w+)')?", SHELL)}
NAV = re.findall(r'id="nav-(\w+)" data-workspace="(\w+)" data-route="([\w/]+)"', HTML)


def test_every_page_has_its_place_in_the_navigation():
    assert {(page["id"], page["workspace"]) for page in PAGES.values()} == {(i, w) for i, w, _ in NAV}


def test_navigation_leads_to_the_page_it_names():
    for page_id, _, route in NAV:
        section, _, subsection = route.partition("/")
        page = PAGES[page_id]
        assert section == page["section"]
        assert page["subsection"] in (None, subsection)
        assert f'id="section-{section}"' in HTML
        assert any(f"window.{section}Section =" in js.read_text(encoding="utf-8") for js in STATIC.glob("*.js"))


def test_teams_strategies_and_models_are_design():
    assert {i for i, w, _ in NAV if w == "design"} >= {"teams", "strategies", "models"}
    assert {i for i, w, _ in NAV if w == "play"} == {"matches", "arena", "cup", "league", "config"}


def test_play_pages_do_not_ask_for_a_model():
    for name in ("matches-start", "arena", "cup", "league", "config-match"):
        assert "/api/config/llm" not in (STATIC / f"{name}.js").read_text(encoding="utf-8")


def _handler(code, start, end, setup, script):
    """Run one handler of the interface with stand-ins for the browser."""
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval(setup)
    body = code[code.index(start):]
    context.eval(body[:body.index(end) + len(end)])
    return json.loads(context.eval(f"JSON.stringify({script})"))


@pytest.mark.parametrize("unsaved, answer, shown, address", [
    (False, True, ["#/matches"], "#/matches"),
    (True, False, [], "#/config/teams/red"),             # stay: the page and its address are as before
    (True, True, ["#/matches"], "#/matches"),
])
def test_a_page_with_changes_is_left_only_after_a_yes(unsaved, answer, shown, address):
    setup = f"""
        let handler, unsaved = {json.dumps(unsaved)}; const shown = [];
        const window = {{
          location: {{ hash: '#/config/teams/red' }},
          addEventListener: (name, f) => {{ handler = f; }},
          configSection: {{ hasUnsaved: () => unsaved, confirmLeave: (leave) => {{ if ({json.dumps(answer)}) {{ unsaved = false; leave(); handler(); }} }} }},
        }};
        const history = {{ replaceState: (a, b, hash) => {{ window.location.hash = hash; }} }};
        const parseRoute = () => ({{}}), activateSection = () => shown.push(window.location.hash);"""
    result = _handler(SHELL, "let shownHash =", "activateSection(route.section, route.subsection);\n  });", setup,
                      "(window.location.hash = '#/matches', handler(), { shown, address: window.location.hash })")
    assert result == {"shown": shown, "address": address}

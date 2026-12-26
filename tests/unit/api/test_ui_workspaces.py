"""The two workspaces of the UI: Design prepares, Play plays (issue #237)."""
import re
from pathlib import Path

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

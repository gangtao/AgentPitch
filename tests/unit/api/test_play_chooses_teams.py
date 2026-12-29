"""In Play one chooses teams; each plays the strategy it has in Design."""
import json
import re
from pathlib import Path

import pytest

from tests.lang import speak

STATIC = Path("src/api/http_server/static")
PLAY = ("matches-start", "arena", "cup", "league", "config-match")

TEAMS = [
    {"slug": "otters", "name": "River Otters", "players": 11, "pack": "",
     "tactics": {"strategy": "press", "source": "team", "formation": "4-3-3", "description": "Win it <high>."}},
    {"slug": "herons", "name": "Herons", "players": 11, "pack": "River League", "tactics": {"strategy": "code", "source": "name"}},
    {"slug": "badgers", "name": "Badgers", "players": 11, "pack": "", "tactics": {"strategy": "baseline", "source": "baseline"}},
    {"slug": "wolves", "name": "Wolves", "players": 5, "pack": "", "tactics": {"strategy": "moon", "source": "missing"}},
]


@pytest.fixture
def run():
    quickjs = pytest.importorskip("quickjs")

    def code(name):
        text = (STATIC / name).read_text(encoding="utf-8")
        return re.sub(r"^export ", "", re.sub(r"^import .*$", "", text, flags=re.M), flags=re.M)

    context = speak(quickjs.Context())
    context.eval(code("list-row.js").split("export function statusPill")[0] + code("entrants.js"))
    context.eval(f"library = {{ teams: {json.dumps(TEAMS)} }};")
    return lambda script: json.loads(context.eval(f"JSON.stringify({script})"))


@pytest.mark.parametrize("page", PLAY)
def test_no_page_in_play_reads_or_sends_a_strategy(page):
    code = (STATIC / f"{page}.js").read_text(encoding="utf-8")
    assert "/api/strategies" not in code
    assert not re.search(r"strategy_[ab]\b|strategy:", code)


def test_what_a_team_plays_stands_beside_it(run):
    html = run("playsHtml('otters')")
    assert "<b>press</b> · 4-3-3" in html and "Win it &lt;high&gt;." in html
    assert 'href="#/config/teams/otters"' in html and "Change in Design" in html
    assert "<b>code</b></span>" in run("playsHtml('herons')")      # code has no formation to show
    assert run("playsHtml('')") == ""


@pytest.mark.parametrize("slug, reason", [("badgers", "it has no strategy"), ("wolves", "its strategy moon does not exist")])
def test_a_team_without_a_strategy_says_so_and_cannot_start(run, slug, reason):
    html = run(f"playsHtml('{slug}')")
    assert reason in html and f'href="#/config/teams/{slug}"' in html and "baseline" not in html
    assert reason in run(f"sideProblem('a', {{ team: '{slug}' }})")


def test_who_can_play(run):
    assert run("sideProblem('a', { team: 'otters' })") == ""
    assert run("sideProblem('a', { team: '' })") == "Choose the home team."
    assert run("['press', 'code', 'baseline', 'moon'].map((s) => teamsWith(s).map((t) => t.slug))") == [["otters"], ["herons"], [], []]


def test_forms_kept_by_older_versions(run):
    assert run("keptTeams(['team:otters', 'strategy:press', 'herons', 'team:gone'])") == ["otters", "", "herons", ""]
    assert run("keptTeams(undefined)") == []


def test_a_new_form_has_a_config(run):
    assert run("[usualConfig(['5v5', '11v11'], 'gone'), usualConfig(['5v5', '11v11'], '5v5'), usualConfig(['cup']), usualConfig([])]") == [
        "11v11", "5v5", "cup", ""]

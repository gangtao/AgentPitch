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
    assert 'href="#/config/teams/otters/edit"' in html and "Change in Design" in html
    assert "<b>code</b></span>" in run("playsHtml('herons')")      # code has no formation to show
    assert run("playsHtml('')") == ""


@pytest.mark.parametrize("slug, reason", [("badgers", "it has no strategy"), ("wolves", "its strategy moon does not exist")])
def test_a_team_without_a_strategy_says_so_and_cannot_start(run, slug, reason):
    html = run(f"playsHtml('{slug}')")
    assert reason in html and f'href="#/config/teams/{slug}/edit"' in html and "baseline" not in html
    assert reason in run(f"sideProblem('a', {{ team: '{slug}' }})")


def test_who_can_play(run):
    assert run("sideProblem('a', { team: 'otters' })") == ""
    assert run("sideProblem('a', { team: '' })") == "Choose the home team."
    assert run("['press', 'code', 'baseline', 'moon'].map((s) => teamsWith(s).map((t) => t.slug))") == [["otters"], ["herons"], [], []]


def test_forms_kept_by_older_versions(run):
    assert run("keptTeams(['team:otters', 'strategy:press', 'herons', 'team:gone'])") == ["otters", "", "herons", ""]
    assert run("keptTeams(undefined)") == []


def test_a_new_form_has_a_config(run):
    assert run("[usualConfig(['5v5', '11v11-18min'], '11v11'), usualConfig(['5v5', '11v11-18min'], '5v5'), usualConfig(['cup']), usualConfig([])]") == [
        "11v11-18min", "5v5", "cup", ""]


def test_only_teams_with_the_players_for_the_config_are_offered(run):
    options = run("[11, 5, 7, null].map((n) => TEAMS_IN(teamOptions('otters', n)))".replace(
        "TEAMS_IN", "((html) => [...html.matchAll(/<option value=.(\\w+)./g)].map((m) => m[1]))"))
    assert options == [["otters", "badgers", "herons"], ["wolves"], [], ["otters", "badgers", "wolves", "herons"]]
    assert "Teams that start with 5 players: 1 of 4." in run("configHelp({ summary: { players: 5, duration_min: 18, field_w: 60, field_h: 40 } })")


SIDES = """(() => {
  const root = (id) => ({ id, select: {}, set innerHTML(html) { this.html = html; this.select = { focus() {} }; }, querySelector() { return this.select; } });
  const roots = { a: root('a'), b: root('b') }, seen = [];
  const sides = sidePickers(roots, %s, () => {});
  const shown = () => Object.values(sides.read()).map((side) => side.team);
  const pick = (side, value) => roots[side].select.onchange({ target: { value } });
  %s
  return seen;
})()"""


def test_teams_follow_the_config_and_come_back(run):
    # nothing chosen: two that can play; five a side: nobody can (wolves have no strategy); and back again
    assert run(SIDES % ("{}", "for (const n of [11, 5, 11]) { sides.setPlayers(n); seen.push(shown()); }")) == [
        ["otters", "herons"], ["", ""], ["otters", "herons"]]
    assert run(SIDES % ("{ a: { team: 'otters' }, b: { team: 'gone' } }",
                        "sides.setPlayers(11); pick('b', 'badgers'); sides.setPlayers(5); seen.push(shown()); sides.setPlayers(11); seen.push(shown());")) == [
        ["", ""], ["otters", "badgers"]]


def test_home_and_away_change_places(run):
    assert run(SIDES % ("{ a: { team: 'otters' }, b: { team: 'badgers' } }", "sides.setPlayers(11); sides.swap(); seen.push(shown()); sides.setPlayers(5); sides.setPlayers(11); seen.push(shown());")) == [
        ["badgers", "otters"], ["badgers", "otters"]]


def test_two_copies_of_a_team_can_be_told_apart(run):
    """After Duplicate both may have the same name: the strategy stands beside it, and a first match has two different teams."""
    names = "(library.teams = ['press', 'low'].map((strategy, i) => ({ slug: `o${i}`, name: 'Otters', players: 11, pack: '', tactics: { strategy, source: 'team' } })).concat(library.teams[1]))"
    assert "Otters, low" in run(f"{names} && teamOptions('', 11)")
    assert run(SIDES % ("{}", "sides.setPlayers(11); seen.push(shown());")) == [["o0", "herons"]]


def test_a_shirt_has_only_a_colour(run):
    assert "#d62839" in run("shirt('#d62839')")
    assert "script" not in run("""shirt('red" onclick="script')""") and "undefined" not in run("shirt(undefined)")


def test_a_new_cup_has_different_teams_from_the_start(run):
    """Only those that can play with this config, what was chosen before stays in its place, and the same name comes last."""
    assert run("suggestTeams(2, 11)") == ["otters", "herons"]
    assert run("suggestTeams(3, 11, ['', 'otters'])") == ["herons", "otters", ""]
    twins = "(library.teams = ['a', 'b', 'c'].map((slug, i) => ({ slug, name: i < 2 ? 'Otters' : 'Herons', players: 11, pack: '', tactics: { strategy: 'x', source: 'team' } })))"
    assert run(f"{twins} && suggestTeams(3, 11)") == ["a", "c", "b"]

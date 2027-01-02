"""Design → Teams: what the pages show and what a change does, run in node with the scripts of the page."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from src.languages import languages
from src.tactic.catalog import catalog

STATIC = Path("src/api/http_server/static")
MODULES = ("charts", "list-row", "squad-editor", "tactic-form", "team-data", "team-pitch", "team-pages")
SHAPE = ["GK", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "FWD", "FWD", "FWD"]        # 4-3-3


def _team(slug, name, skill, **more):
    men = [{"name": f"{name} {i}", "role": role, "skill": skill, "speed": 10 + i % 5} for i, role in enumerate(SHAPE)]
    return {"team_id": slug, "name": name, "color": "#112233", "strategy": slug, "players": men, "bench": [{"name": f"{name} Spare", "role": "FWD"}], **more}


DATA = {
    "teams": {"otters": _team("otters", "Otters", 14), "herons": _team("herons", "Herons", 8), "mine": {**_team("mine", "Mine", 11), "strategy": "code"}},
    "strategies": {
        "otters": {"name": "Rapids", "description": "Forward at once.", "style": "high_press", "formation": "4-3-3", "team": {"tempo": "slow"},
                   "players": {"ST": {"role": "poacher", "note": "Drops <deep>."}}, "playmakers": ["DM"], "takers": {"corners": ["LW", "RW"]},
                   "changes": [{"when": {"from_minute": 70, "score": "losing"}, "team": {"mentality": "attacking"}}]},
        "herons": {"name": "Reeds", "formation": "4-4-2"}, "code": None, "baseline": {"name": "Baseline"}},
    "packs": [{"id": "river", "name": "River League", "kind": "league", "version": "1.0", "teams": ["otters", "herons"],
               "changed": [{"kind": "strategy", "name": "otters"}, {"kind": "team", "name": "otters"}], "can_restore": True}],
}
NAMES = {"zh": {"texts": {"River League": "河流联赛"}, "teams": {"Otters": "河獭队"}, "players": {"Otters": {"Otters 8": "左边锋"}}, "strategies": {}}}
SETUP = """
import { readFileSync } from 'node:fs';
const { languages, names, language, data, catalog } = JSON.parse(readFileSync(new URL('./given.json', import.meta.url), 'utf8'));
Object.assign(globalThis, { AP_LANGUAGES: languages, AP_NAMES: names });
Object.defineProperty(globalThis, 'navigator', { value: { languages: [language] }, configurable: true });
globalThis.fetch = async () => ({ json: async () => catalog });
(0, eval)(readFileSync(new URL('./lang.js', import.meta.url), 'utf8'));
await (await import('./tactic-form.js')).loadCatalog();
const d = await import('./team-data.js'), pages = await import('./team-pages.js'), { pitch } = await import('./team-pitch.js');
const all = { ...data, catalog }, clubs = d.allClubs(all), usual = d.usualRatings(clubs);
const ui = { sort: {}, group: 'all', squad: 'list', view: 'strength', every: false, filter: { role: '', pack: '' }, compare: { players: [], clubs: [] } };
const here = { data: all, clubs, usual, ui };
"""


@pytest.fixture
def run(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("needs node")
    for name in MODULES:
        (tmp_path / f"{name}.js").write_text((STATIC / f"{name}.js").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type": "module"}')
    (tmp_path / "lang.js").write_text((STATIC / "lang.js").read_text(encoding="utf-8"), encoding="utf-8")

    def go(script, language="en"):
        (tmp_path / "given.json").write_text(json.dumps({"languages": languages(), "names": NAMES, "language": language, "data": DATA, "catalog": catalog()}), encoding="utf-8")
        (tmp_path / "run.js").write_text(f"{SETUP}\nconsole.log(JSON.stringify((() => {{ {script} }})()));", encoding="utf-8")
        out = subprocess.run(["node", str(tmp_path / "run.js")], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)
    return go


def _words(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def test_a_player_counts_for_what_his_position_needs(run):
    """A centre-forward who finishes and heads is not worse for dribbling little, and a winger not for heading badly."""
    plain = dict.fromkeys("speed skill strength dribbling stamina passing shooting heading vision decisions composure anticipation off_ball positioning flair".split(), 12)
    striker, winger = {**plain, "shooting": 19, "strength": 19, "heading": 18, "dribbling": 8}, {**plain, "speed": 19, "dribbling": 19, "heading": 5, "strength": 9}
    got = run(f"return [{json.dumps(striker)}, {json.dumps(winger)}, {json.dumps(plain)}].map((p) => d.overall({{ ...p, role: 'FWD' }}));")
    assert got[0] > 14 and got[1] > 14 and got[2] == 12


def test_a_club_has_its_eleven_in_the_places_of_the_shape(run):
    club = run("const c = clubs.get('otters'); return { ...c, squad: c.squad.map(({ club, raw, ...p }) => p) };")
    assert [p["slot"] for p in club["squad"]] == ["GK", "LB", "LCB", "RCB", "RB", "LCM", "DM", "RCM", "LW", "ST", "RW", None]
    assert club["squad"][11]["bench"] and not club["squad"][10]["bench"]
    assert club["squad"][8]["x"] < 0.5 < club["squad"][10]["x"]                        # from the left, as the team sees it
    assert club["pack"] == "river" and sorted(club["changed"]) == ["strategy", "team"]
    # what the coach chose, then the style, then what is usual
    assert (club["settings"]["tempo"], club["settings"]["pressing"], club["settings"]["marking"]) == ("slow", "everywhere", "zonal")
    assert set(club["strength"]) == {"all", "GK", "DEF", "MID", "FWD"}


def test_ratings_are_those_the_engine_uses_and_only_a_keeper_saves(run):
    keeper, striker = run("const c = clubs.get('otters'); return [c.squad[0], c.squad[9]].map((p) => Object.fromEntries(d.RATINGS.map((k, i) => [k, p.r[i]])));")
    assert keeper["save"] == 16 and striker["save"] is None
    assert striker["passing"] == 14 and striker["dribbling"] == 16                     # follows technique; usual for a forward


def test_a_team_without_a_shape_stands_by_its_roles(run):
    men = run("return clubs.get('mine').squad.map((p) => [p.slot, p.line, p.x, p.y]);")
    assert all(slot is None for slot, *_ in men)
    backs = [x for _, line, x, _ in men if line == "DEF"]
    assert backs == sorted(backs) and len(set(backs)) == 4


def test_a_draft_is_drawn_before_it_is_saved(run):
    after = run("""
        const team = structuredClone(data.teams.otters), [a, b] = [team.players[9], team.bench[0]];
        [team.players[9], team.bench[0]] = [b, a]; team.name = 'Renamed';
        const c = d.clubOf('otters', team, all, { tactic: { ...data.strategies.otters, formation: '4-4-2' }, knownAs: 'Otters' });
        return { slots: c.squad.map((p) => p.slot), ninth: c.squad[9].name, wing: c.squad[8].label, lost: d.misplaced(c).map((p) => p.name) };""", "zh")
    assert after["slots"][5:11] == ["LM", "LCM", "RCM", "RM", "LS", "RS"] and after["ninth"] == "Otters Spare"
    assert after["wing"] == "左边锋"                                                     # the translation outlives the new name
    assert after["lost"] == []
    assert run("const t = structuredClone(data.teams.otters); [t.players[2], t.players[9]] = [t.players[9], t.players[2]];"
               "return d.misplaced(d.clubOf('otters', t, all)).map((p) => p.name);") == ["Otters 9", "Otters 2"]


def test_a_club_is_measured_against_its_league(run):
    traits = run("return d.traits(clubs.get('otters'), d.fieldOf(clubs.get('otters'), clubs)).map((t) => [t.key, t.by]);")
    assert dict(traits)["skill"] == pytest.approx(3)                                   # 14 against 14 and 8
    assert run("return d.fieldOf(clubs.get('mine'), clubs).length") == 3


def test_search_finds_both_languages_and_teams_first(run):
    assert run("return d.search('河獭', clubs).map((h) => h.club.id)", "zh") == ["otters"]
    found = run("return d.search('otters', clubs).map((h) => [h.club.id, h.player?.name ?? null])")
    assert found[0] == ["otters", None] and len(found) == 9
    assert run("return d.search('  ', clubs)") == []


@pytest.mark.parametrize("language", ["en", "zh"])
def test_every_page_has_its_words(run, language):
    """No key, no `undefined`, and names cannot bring HTML along."""
    html = run("""
        const c = clubs.get('otters'), mine = clubs.get('mine'), out = {};
        out.pack = pages.packPage(here, all.packs[0]); ui.view = 'style'; out.style = pages.packPage(here, all.packs[0]);
        out.head = pages.clubHead(here, c, { buttons: '' }); out.overview = pages.overviewTab(here, c); out.squad = pages.squadTab(here, c); ui.squad = 'position'; out.position = pages.squadTab(here, c);
        out.tactics = pages.tacticsTab(here, c); ui.every = true; out.every = pages.tacticsTab(here, c); out.code = pages.tacticsTab(here, mine);
        out.player = pages.playerPage(here, c.squad[9]); out.players = pages.playersPage(here);
        ui.compare = { players: [c.squad[9].key, mine.squad[0].key], clubs: ['otters', 'mine'] };
        out.compare = pages.comparePage(here, 'players'); out.clubs = pages.comparePage(here, 'clubs');
        out.pitch = pitch(c, { link: pages.to.player, under: pages.roleName });
        return out;""", language)
    for name, page in html.items():
        words = _words(page)
        assert not re.search(r"undefined|NaN|\[object|\b(?:browse|tactic|squad)\.\w|option\.|\.label|\.help", words), name
        assert "<deep>" not in page, name
    assert "70" in _words(html["tactics"]) and ("河流联赛" if language == "zh" else "River League") in _words(html["pack"])
    assert len(re.findall("<tr data-go", html["pack"])) == 2 and len(re.findall('class="man', html["pitch"])) == 11
    assert "data-act=\"restore\"" in html["head"]


def test_a_pack_without_its_files_says_how_to_get_them(run):
    head = run("all.packs[0].can_restore = false; return pages.clubHead(here, clubs.get('otters'), { buttons: '' });")
    assert "data-act" not in head and "Import the pack again" in head


def test_tables_are_sorted_by_the_chosen_column(run):
    order = "return [...pages.packPage(here, all.packs[0]).matchAll(/<tr data-go=\"[^\"]*\\/(\\w+)\"/g)].map((m) => m[1]);"
    assert run(order) == ["otters", "herons"]                                          # the strongest first
    assert run("ui.sort['pack-strength'] = { by: 'name', down: false };" + order) == ["herons", "otters"]


def test_the_strength_of_a_club_stands_next_to_the_mean_of_its_league(run):
    html, level, middle = run("""
        const c = clubs.get('otters'), rows = pages.overviewTab(here, c).match(/<div class="tc tc-bars.*?<\\/div>/s)[0];
        return [rows, c.strength.MID, d.mean(d.fieldOf(c, clubs).map((x) => x.strength.MID))];""")
    middle_line = next(row for row in html.split("<li>") if "Midfielder" in row)
    assert f"width:{round(level * 5, 1):g}%" in middle_line and f"left:{round(middle * 5, 1):g}%" in middle_line
    assert len(html.split("<li>")) == 6                                                # overall and the four lines


def test_the_squad_by_position_shows_everybody_once(run):
    html = run("ui.squad = 'position'; return pages.squadTab(here, clubs.get('otters'));")
    table = html[html.index("<tbody>"):]
    assert len(re.findall(r"#/config/teams/otters/player/\d+", table)) == 12
    forwards = table.split("</tr>")[3]
    assert forwards.index("Otters 10") < forwards.index("</td>") < forwards.index("Otters Spare")
    assert "nobody" in table.split("</tr>")[0]                                         # one goalkeeper only


def test_settings_with_an_order_get_a_slider(run):
    html = run("return pages.tacticsTab(here, clubs.get('otters'));")
    tempo = next(row for row in html.split("<li>") if "Tempo" in row)
    assert '<i class="me" style="left:0%">' in tempo and tempo.count("<i") == 3        # slow, the first of three
    every = run("ui.every = true; return pages.tacticsTab(here, clubs.get('otters'));")
    corners = next(row for row in every.split("<li>") if "<span>Corners</span>" in row)
    assert "tc-scale" not in corners and "<p>" in corners                              # near or far is no more or less
    options = {s["id"] for s in catalog()["team"]}
    assert set(re.findall(r"'(\w+)'", re.search(r"NO_ORDER = \[(.*?)\]", (STATIC / "team-pages.js").read_text(encoding="utf-8"))[1])) <= options


def test_only_the_pages_of_the_team_that_is_edited_keep_its_changes():
    """The shell asks before it goes anywhere else."""
    quickjs = pytest.importorskip("quickjs")
    code = (STATIC / "config-teams.js").read_text(encoding="utf-8")
    parse = code[code.index("function parse(hash)"):code.index("const where = ()")]
    keeps = re.search(r"keeps: (.*),\n", code)[1]
    context = quickjs.Context()
    context.eval(f"let draft = {{ slug: 'otters' }}; {parse} const keeps = {keeps};")
    stays = {h: context.eval(f"keeps({json.dumps('#/config/teams' + h)})") for h in ("/otters", "/otters/player/3", "/otters/tactics/DM", "/herons", "", "/pack:otters", "/:players", "/new")}
    assert [h for h, yes in stays.items() if yes] == ["/otters", "/otters/player/3", "/otters/tactics/DM"]
    assert context.eval("keeps('#/strategies/otters')") is False
    shell = (STATIC / "config-shell.js").read_text(encoding="utf-8")
    assert "window.configTeamsTab.keeps(wanted)" in shell and "hasUnsaved(wanted)" in (STATIC / "shell.js").read_text(encoding="utf-8")

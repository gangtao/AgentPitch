"""A team brings its tactics (issue #239)."""
import pytest
import yaml

from src.cup_metadata import generate_bracket
from src.league_metadata import compute_standings, generate_schedule
from src import team_library
from src.team_library import TeamLibraryError, about_strategy, copy_team, entrant, name_at, read_team, side_options, squad_text, tactics_of


@pytest.fixture
def home(tmp_path):
    def team(slug, **extra):
        folder = tmp_path / "configs" / "teams"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{slug}.yaml").write_text(yaml.safe_dump({"team_id": slug, "name": slug.title(), "players": [
            {"role": "GK", "name": "Ann", "save": 17}, {"role": "FWD", "name": "Bo", "number": 9, "shooting": 18}],
            "bench": [{"role": "MID", "name": "Cy"}], **extra}))

    (tmp_path / "strategies").mkdir()
    for file in ("press.js", "lions.py", "baseline.py"):
        (tmp_path / "strategies" / file).write_text("code")
    team("sharks", strategy="press")
    team("lions")
    team("newcomers")
    team("lost", strategy="deleted")
    return tmp_path


def test_which_tactics_a_team_plays(home):
    assert tactics_of(home, "sharks") == {"strategy": "press", "source": "team"}
    assert tactics_of(home, "lions") == {"strategy": "lions", "source": "name"}
    assert tactics_of(home, "newcomers") == {"strategy": "baseline", "source": "baseline"}
    assert tactics_of(home, "lost") == {"strategy": "deleted", "source": "missing"}


def test_entrants(home):
    assert entrant(home, "sharks", None) == {"team": "sharks", "strategy_name": "press", "name": "Sharks"}
    assert entrant(home, "sharks", "press")["name"] == "Sharks"
    assert entrant(home, "sharks", "lions") == {"team": "sharks", "strategy_name": "lions", "name": "Sharks (lions)"}
    assert entrant(home, None, "press") == {"team": None, "strategy_name": "press", "name": "press"}
    assert entrant(home, "lost", "press")["strategy_name"] == "press"


@pytest.mark.parametrize("team, strategy, reason", [
    ("ghosts", None, "Team 'ghosts' not found"), ("sharks", "ghost", "Strategy 'ghost' not found"),
    ("lost", None, "plays the strategy 'deleted', which does not exist"), (None, None, "Choose"),
    ("../secret", None, "not found")])
def test_who_cannot_take_part(home, team, strategy, reason):
    with pytest.raises(TeamLibraryError, match=reason):
        entrant(home, team, strategy)


def test_cup_and_league_keep_team_and_tactics(home):
    entrants = [entrant(home, slug, None) for slug in ("sharks", "lions", "newcomers")] + [entrant(home, None, "press")]
    for data in (generate_bracket(4, entrants, "c"), generate_schedule(4, entrants, "l")):
        assert {name_at(data, slot) for slot in (1, 2, 3, 4)} == {"Sharks", "Lions", "Newcomers", "press"}
        slot = next(t["slot"] for t in data["teams"] if t.get("team") == "sharks")
        assert side_options(data, home, "b", slot) == ["--strategy-b", str(home / "strategies" / "press.js"), "--team-b", "sharks"]
        alone = next(t["slot"] for t in data["teams"] if not t.get("team"))
        assert side_options(data, home, "a", alone) == ["--strategy-a", str(home / "strategies" / "press.js")]
        assert name_at(data, None) is None and name_at(data, 9) is None
    assert {row["name"] for row in compute_standings(generate_schedule(4, entrants, "l"))} >= {"Sharks", "press"}


def test_cups_from_before_have_only_strategies(home):
    data = generate_bracket(4, ["press", "lions", "baseline", "press"], "c")
    assert name_at(data, 1) in ("press", "lions", "baseline")
    with pytest.raises(FileNotFoundError):
        side_options({"teams": [{"slot": 1, "strategy_name": "deleted"}]}, home, "a", 1)


def test_what_a_described_tactic_says_about_itself(home):
    def about(text):
        (home / "strategies" / "wide.yaml").write_text(text, encoding="utf-8")
        return about_strategy(home, "wide")

    assert about("formation: 4-3-3\ndescription: |\n  Crosses from both sides.\n  Much more.\n") == {
        "formation": "4-3-3", "description": "Crosses from both sides."}
    assert about("style: high_press\n# changed\n") == {"formation": "auto", "description": ""}
    assert about("formation: [\n") == {}                     # unreadable: the match says why
    assert about_strategy(home, "press") == {}               # code
    assert about_strategy(home, "deleted") == about_strategy(home, None) == {}


def test_a_copy_has_the_same_players_and_strategy(home):
    first, second = copy_team(home, "sharks"), copy_team(home, "sharks")
    assert first == {"slug": "sharks_copy", "name": "Sharks copy"}
    assert second == {"slug": "sharks_copy_2", "name": "Sharks copy 2"}
    assert copy_team(home, "sharks_copy") == {"slug": "sharks_copy_3", "name": "Sharks copy 3"}
    assert read_team(home, "sharks_copy") == {**read_team(home, "sharks"), "team_id": "sharks_copy", "name": "Sharks copy"}
    # the original plays the strategy that is called like it: the copy names that one
    assert tactics_of(home, copy_team(home, "lions")["slug"]) == {"strategy": "lions", "source": "team"}
    assert "strategy" not in read_team(home, copy_team(home, "newcomers")["slug"])
    with pytest.raises(TeamLibraryError):
        copy_team(home, "ghosts")


def test_a_copy_of_a_long_name_still_fits(home):
    long = "a" * 64
    team = {**read_team(home, "sharks"), "team_id": long, "name": "A" * 64}
    (home / "configs" / "teams" / f"{long}.yaml").write_text(yaml.safe_dump(team))
    copies = [copy_team(home, long) for _ in range(2)]
    assert all(len(c["slug"]) <= 64 and len(c["name"]) <= 64 for c in copies) and copies[0] != copies[1]


def test_the_model_gets_the_squad(home):
    text = squad_text(home, "sharks")
    assert "0: GK Ann (save 17)" in text and "1: FWD Bo (shooting 18)" in text
    assert "- MID Cy" in text[text.index("Substitutes"):]   # they take over an id
    path = home / "configs" / "teams" / "sharks.yaml"
    team = yaml.safe_load(path.read_text())
    team["players"][0]["look"] = {"hair": "red"}
    path.write_text(yaml.safe_dump(team))
    assert squad_text(home, "sharks") == text, "how he looks says nothing about how he plays"


def test_a_tactic_is_shown_by_the_name_it_gives_itself(tmp_path):
    folder = team_library.library_dir(tmp_path)
    folder.mkdir(parents=True)
    (folder / "high_press.yaml").write_text("name: High  press\nformation: 4-3-3\n", encoding="utf-8")
    (folder / "nameless.yaml").write_text("formation: 4-4-2\n", encoding="utf-8")
    (folder / "code.py").write_text("name = 1\n", encoding="utf-8")
    assert team_library.strategy_titles(tmp_path) == {"high_press": "High press"}
    assert [team_library.strategy_title(tmp_path, name) for name in ("high_press", "nameless", "code", "gone")] == ["High press", "", "", ""]

"""Tactics packs: teams and tactics as one file (issue #281)."""
import io
import json
import zipfile

import pytest
import yaml
from fastapi.testclient import TestClient

from src import tactics_pack as packs
from src.api.http_server import create_app
from src.api.http_server.pack_cli import main as pack_cli
from src.api.http_server.pack_payload import check_file
from src.team_library import read_team, strategy_file, tactics_of

CODE = "def decide(game_state, player_state, history):\n    return Hold()\n"
INFO = {"id": "river-league", "name": "River League", "version": "1.0.0", "kind": "league"}
CONFIG = {"match": {"seed": 1, "tick_rate": 10, "duration_minutes": 18, "field_width": 105.0, "field_height": 68.0},
          "team_a": "otters", "team_b": "herons"}


def team(slug, **extra):
    return yaml.safe_dump({"team_id": slug, "name": slug.title(), "strategy": slug,
                           "players": [{"name": f"P{i}", "role": "GK" if i == 0 else "DEF"} for i in range(11)], **extra}).encode()


def files(*slugs, code=CODE):
    out = {}
    for slug in slugs:
        out[f"teams/{slug}.yaml"] = team(slug)
        out[f"strategies/{slug}.py"] = code.encode()
    return out


def pack(content=None, **info):
    return packs.pack_bytes({**INFO, **info}, files("otters", "herons") if content is None else content, check_file)


def raw(content, info=None):
    """A file nobody has checked."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in {"pack.yaml": yaml.safe_dump({"format": 1, **INFO, **(info or {})}), **content}.items():
            archive.writestr(name, data)
    return out.getvalue()


def install(home, data, how=None):
    return packs.install(home, packs.read_pack(data, check_file), how)


def tree(home):
    return {str(p.relative_to(home)): p.read_bytes() for p in home.rglob("*") if p.is_file()}


def test_teams_of_a_pack_can_play_at_once(tmp_path):
    done = install(tmp_path, pack({**files("otters", "herons"), "configs/river.yaml": yaml.safe_dump(CONFIG).encode()}))
    assert len(done["added"]) == 5
    assert tactics_of(tmp_path, "otters") == {"strategy": "otters", "source": "team"}
    assert yaml.safe_load((tmp_path / "configs/river.yaml").read_text())["output"]["log_dir"] == str(tmp_path / "matches")
    [entry] = packs.installed(tmp_path)
    assert (entry["name"], entry["teams"], entry["changed"]) == ("River League", ["herons", "otters"], [])


def test_the_same_pack_again_changes_nothing(tmp_path):
    install(tmp_path, pack())
    before = tree(tmp_path / "configs"), tree(tmp_path / "strategies")
    done = install(tmp_path, pack())
    assert not any(done.values()) and before == (tree(tmp_path / "configs"), tree(tmp_path / "strategies"))


def test_a_new_version_updates_and_tidies_up(tmp_path):
    install(tmp_path, pack())
    done = install(tmp_path, pack(files("otters", "beavers", code=CODE + "# 2\n"), version="2.0"))
    assert {i["name"] for i in done["added"]} == {"beavers"}
    assert {i["name"] for i in done["updated"]} == {"otters"}
    assert {i["name"] for i in done["removed"]} == {"herons"}
    assert strategy_file(tmp_path, "herons") is None and "# 2" in strategy_file(tmp_path, "otters").read_text()
    assert packs.installed(tmp_path)[0]["version"] == "2.0"


def test_a_strategy_that_the_new_version_renames_goes(tmp_path):
    install(tmp_path, pack(files("otters")))
    install(tmp_path, pack({"teams/otters.yaml": team("otters", strategy="press"), "strategies/press.js": b"function decide() {}"}, version="2"))
    assert strategy_file(tmp_path, "otters") is None and tactics_of(tmp_path, "otters")["strategy"] == "press"


@pytest.mark.parametrize("how", [None, "keep", "replace"])
def test_the_users_own_files_are_never_overwritten_unasked(tmp_path, how):
    mine = tmp_path / "strategies/otters.js"
    mine.parent.mkdir()
    mine.write_text("// mine")
    before = tree(tmp_path)
    if how is None:
        with pytest.raises(packs.PackConflict) as caught:
            install(tmp_path, pack())
        assert caught.value.items == [{"kind": "strategy", "name": "otters", "why": "your own"}]
        assert tree(tmp_path) == before
        return
    done = install(tmp_path, pack(), how)
    assert mine.exists() == (how == "keep")
    assert strategy_file(tmp_path, "otters").suffix == (".js" if how == "keep" else ".py")
    assert bool(done["kept"]) == (how == "keep")
    packs.remove(tmp_path, "river-league")
    assert mine.exists() == (how == "keep")


def test_changes_of_the_user_survive_update_and_removal(tmp_path):
    install(tmp_path, pack())
    strategy_file(tmp_path, "otters").write_text(CODE + "# my idea\n")
    assert packs.installed(tmp_path)[0]["changed"] == [{"kind": "strategy", "name": "otters"}]
    newer = pack(files("otters", "herons", code=CODE + "# 2\n"), version="2")
    with pytest.raises(packs.PackConflict) as caught:
        install(tmp_path, newer)
    assert caught.value.items[0]["why"] == "changed by you"
    install(tmp_path, newer, "keep")
    assert "# my idea" in strategy_file(tmp_path, "otters").read_text() and "# 2" in strategy_file(tmp_path, "herons").read_text()
    done = packs.remove(tmp_path, "river-league")
    assert done["kept"] == [{"kind": "strategy", "name": "otters"}]
    assert strategy_file(tmp_path, "otters") and not strategy_file(tmp_path, "herons") and not packs.installed(tmp_path)


def test_a_changed_team_keeps_its_strategy_when_the_pack_goes(tmp_path):
    install(tmp_path, pack())
    path = tmp_path / "configs/teams/otters.yaml"
    path.write_bytes(team("otters", name="My Otters"))
    packs.remove(tmp_path, "river-league")
    assert tactics_of(tmp_path, "otters")["source"] == "team"
    assert not (tmp_path / "configs/teams/herons.yaml").exists()


def test_a_pack_in_use_is_not_removed(tmp_path):
    install(tmp_path, pack())
    (tmp_path / "configs/derby.yaml").write_text(yaml.safe_dump(CONFIG))
    before = tree(tmp_path)
    with pytest.raises(packs.PackError, match="team (otters|herons) is still used by the match config derby"):
        packs.remove(tmp_path, "river-league")
    assert tree(tmp_path) == before


def test_two_packs_with_the_same_team(tmp_path):
    install(tmp_path, pack())
    club = pack(files("otters", code=CODE + "# club\n"), id="otters", name="Otters", kind="club")
    with pytest.raises(packs.PackConflict) as caught:
        install(tmp_path, club)
    assert caught.value.items[0]["why"] == "from the pack River League"
    install(tmp_path, club, "replace")
    packs.remove(tmp_path, "river-league")
    assert "# club" in strategy_file(tmp_path, "otters").read_text() and read_team(tmp_path, "otters")
    assert [p["id"] for p in packs.installed(tmp_path)] == ["otters"]


def test_a_team_in_two_packs_stays_until_both_are_gone(tmp_path):
    install(tmp_path, pack())
    install(tmp_path, pack(files("otters"), id="otters", name="Otters", kind="club"))
    packs.remove(tmp_path, "otters")
    assert tactics_of(tmp_path, "otters")["source"] == "team"
    packs.remove(tmp_path, "river-league")
    assert not strategy_file(tmp_path, "otters") and not list((tmp_path / "configs/teams").iterdir())


def test_a_failure_half_way_changes_nothing(tmp_path, monkeypatch):
    install(tmp_path, pack())
    before = tree(tmp_path)
    write, calls = packs._write, []

    def fails(path, data):
        calls.append(path)
        if len(calls) == 2:
            raise OSError("disk full")
        write(path, data)

    monkeypatch.setattr(packs, "_write", fails)
    newer = {**files("otters", "beavers", code=CODE + "# 2\n"), "teams/otters.yaml": team("otters", name="New")}
    with pytest.raises(packs.PackError, match="nothing was changed"):
        install(tmp_path, pack(newer, version="2"))
    assert tree(tmp_path) == before


@pytest.mark.parametrize("content, info, message", [
    ({**files("otters"), "../evil.py": "x"}, {}, "does not belong"),
    ({**files("otters"), "strategies/../../evil.py": "x"}, {}, "does not belong"),
    ({**files("otters"), "strategies/evil.sh": "x"}, {}, "does not belong"),
    ({**files("otters"), "teams/otters.yaml": b"\xff\xfe"}, {}, "cannot be read"),
    ({**files("otters"), "teams/otters.yaml": "- 1"}, {}, "cannot be read"),
    ({**files("otters"), "teams/otters.yaml": team("herons")}, {}, "team_id must be otters"),
    ({"teams/otters.yaml": team("otters")}, {}, "strategy otters is not in the pack"),
    ({**files("otters"), "teams/otters.yaml": team("otters", color="red")}, {}, "color"),
    ({**files("otters"), "configs/c.yaml": yaml.safe_dump(CONFIG)}, {}, "team herons is not in the pack"),
    ({**files("otters"), "strategies/otters.js": "x"}, {}, "two strategies"),
    ({**files("otters"), "strategies/big.py": "x" * 1_000_001}, {}, "too large"),
    ({}, {}, "no teams"),
    (files("otters"), {"format": 2}, "format 2"),
    (files("otters"), {"id": "../x"}, "id needs"),
    (files("otters"), {"version": ""}, "version"),
    (files("otters"), {"kind": "zoo"}, "kind is one of"),
    (files("otters"), {"name": ""}, "name is missing"),
])
def test_a_bad_pack_is_refused(content, info, message):
    with pytest.raises(packs.PackError, match=message):
        packs.read_pack(raw(content, info), check_file)


@pytest.mark.parametrize("data", [b"", b"hello", b"PK\x03\x04broken"])
def test_something_else_than_a_pack(data):
    with pytest.raises(packs.PackError, match="not a tactics pack"):
        packs.read_pack(data)


def test_a_damaged_pack():
    data = bytearray(pack())
    data[60:90] = bytes(30)
    with pytest.raises(packs.PackError):
        packs.read_pack(bytes(data))


def test_files_that_a_mac_adds_do_not_matter():
    assert packs.read_pack(raw({**files("otters"), "__MACOSX/teams/._otters.yaml": "x", "teams/.DS_Store": "x", "README.md": "hi"})).names("team") == ["otters"]


def test_build_takes_a_team_with_the_strategy_it_plays(tmp_path):
    install(tmp_path / "a", pack({**files("otters", "herons"), "configs/river.yaml": yaml.safe_dump(CONFIG).encode()}))
    made = packs.build(tmp_path / "a", INFO, ["otters", "herons"], ["river"], check_file)
    assert made == packs.build(tmp_path / "a", INFO, ["herons", "otters"], ["river"], check_file)
    assert str(tmp_path).encode() not in packs.read_pack(made).files["configs/river.yaml"]
    install(tmp_path / "b", made)
    assert tree(tmp_path / "a/configs/teams") == tree(tmp_path / "b/configs/teams")


def test_command_line(tmp_path, capsys):
    install(tmp_path / "a", pack())
    out = tmp_path / "out" / "otters.pitchpack"
    pack_cli(["build", "otters", "--id", "otters", "--name", "Otters", "--version", "1", "--kind", "club", "--data-dir", str(tmp_path / "a"), "--out", str(out)])
    pack_cli(["install", str(out), "--data-dir", str(tmp_path / "b")])
    pack_cli(["list", "--teams", "--data-dir", str(tmp_path / "b")])
    assert "Otters  (club, 1 teams)" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="Nothing was changed"):
        strategy_file(tmp_path / "b", "otters").write_text("mine")
        pack_cli(["install", str(out), "--data-dir", str(tmp_path / "b")])
    pack_cli(["remove", "otters", "--data-dir", str(tmp_path / "b")])
    with pytest.raises(SystemExit, match="not installed"):
        pack_cli(["remove", "otters", "--data-dir", str(tmp_path / "b")])


def test_http(tmp_path):
    client = TestClient(create_app(log_dir=str(tmp_path)))
    zip_ = {"content-type": "application/zip"}
    assert client.post("/api/packs", content=pack(), headers={"content-type": "text/plain"}).status_code == 415
    assert client.post("/api/packs", content=b"x", headers=zip_).json()["detail"].startswith("This is not a tactics pack")
    assert client.post("/api/packs", content=pack(), headers=zip_).status_code == 201
    [entry] = client.get("/api/packs").json()["packs"]
    assert entry["teams"] == ["herons", "otters"]
    assert client.get("/api/config/teams").json()["tactics"]["otters"]["strategy"] == "otters"
    strategy_file(tmp_path, "otters").write_text("mine")
    refused = client.post("/api/packs", content=pack(files("otters", code="# 2"), version="2"), headers=zip_)
    assert refused.status_code == 409 and refused.json()["conflicts"][0]["name"] == "otters"
    assert client.post("/api/packs?on_conflict=replace", content=pack(files("otters", code="# 2"), version="2"), headers=zip_).status_code == 201
    assert client.delete("/api/packs/river-league").status_code == 200
    assert client.delete("/api/packs/river-league").status_code == 404
    assert json.loads(json.dumps(client.get("/api/packs").json())) == {"packs": []}

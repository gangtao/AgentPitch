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
from src.team_library import copy_team, read_team, strategy_file, tactics_of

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
    (tmp_path / "configs/teams/foxes.yaml").write_bytes(team("foxes", strategy="otters"))
    before = tree(tmp_path)
    with pytest.raises(packs.PackError, match="strategy otters is still used by the team foxes"):
        packs.remove(tmp_path, "river-league")
    assert tree(tmp_path) == before


def test_teams_in_a_config_do_not_keep_a_pack(tmp_path):
    install(tmp_path, pack())
    (tmp_path / "configs/derby.yaml").write_text(yaml.safe_dump(CONFIG))
    packs.remove(tmp_path, "river-league")
    assert (tmp_path / "configs/derby.yaml").exists() and not packs.installed(tmp_path)


def test_a_config_in_a_pack_needs_no_teams(tmp_path):
    config = yaml.safe_dump({"match": CONFIG["match"]}).encode()
    install(tmp_path, pack({**files("otters"), "configs/evening.yaml": config}))
    assert packs.untouched_configs(tmp_path) == {"evening"}
    (tmp_path / "configs/evening.yaml").write_bytes(config)
    assert packs.untouched_configs(tmp_path) == set()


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


# ── other languages (issue #321) ──────────────────────────────────

CHINESE = {"name": "河流联赛", "names": {"Jane Wade": "简·韦德"},
           "teams": {"otters": {"name": "河獭队", "players": {"P0": "门将零"}}},
           "strategies": {"otters": {"name": "急流", "description": "向前打。", "notes": {"ST": "回撤接应。"}}}}


def in_chinese(content=CHINESE, **info):
    return pack({**files("otters", "herons"), "lang/zh.yaml": yaml.safe_dump(content, allow_unicode=True).encode()}, author="Jane Wade", **info)


def test_a_pack_brings_its_names_in_other_languages(tmp_path):
    install(tmp_path, in_chinese())
    assert packs.names(tmp_path) == {"zh": {
        "texts": {"River League": "河流联赛", "Jane Wade": "简·韦德"}, "teams": {"Otters": "河獭队"}, "players": {"Otters": {"P0": "门将零"}},
        "strategies": {"otters": {"name": "急流", "description": "向前打。", "notes": {"ST": "回撤接应。"}}}}}
    assert read_team(tmp_path, "otters")["name"] == "Otters"          # the files stay as they are
    assert packs.installed(tmp_path)[0]["changed"] == []


def test_a_copy_of_a_team_keeps_the_translated_names_of_its_players(tmp_path):
    squad = {"P0": "零", "P1": "一", "P2": "二"}
    install(tmp_path, in_chinese({"teams": {"otters": {"name": "河獭队", "players": squad}}}))
    copy = copy_team(tmp_path, "otters")
    assert packs.names(tmp_path)["zh"]["players"]["Otters copy"] == squad
    # also when it is renamed and somebody has left; not a team that shares one name by chance
    path = tmp_path / f"configs/teams/{copy['slug']}.yaml"
    changed = yaml.safe_load(path.read_text())
    path.write_text(yaml.safe_dump({**changed, "name": "Night Otters", "players": changed["players"][1:]}))
    (tmp_path / "configs/teams/foxes.yaml").write_text(yaml.safe_dump({"team_id": "foxes", "name": "Foxes", "players": [{"name": "P0"}, {"name": "Bo"}]}))
    names = packs.names(tmp_path)["zh"]
    assert names["players"]["Night Otters"] == {"P1": "一", "P2": "二"}
    assert "Foxes" not in names["players"] and "Night Otters" not in names["teams"]
    meta = {"teams": {"team_a": {"name": "Night Otters"}}}
    assert packs.names_of_match(meta, {"zh": names})["zh"]["players"] == {"Night Otters": {"P1": "一", "P2": "二"}}


def test_a_pack_without_languages_works_as_before(tmp_path):
    install(tmp_path, pack())
    assert packs.names(tmp_path) == {}
    assert "languages" not in json.loads((tmp_path / "packs/river-league.json").read_text())


def test_names_go_with_the_pack(tmp_path):
    install(tmp_path, in_chinese())
    install(tmp_path, pack(version="2"))
    assert packs.names(tmp_path) == {}
    install(tmp_path, in_chinese(version="3"))
    packs.remove(tmp_path, "river-league")
    assert packs.names(tmp_path) == {}


@pytest.mark.parametrize("content, problem", [
    ({"teams": {"wolves": {"name": "狼队"}}}, "lang/zh.yaml → teams: there is no 'wolves' in the pack"),
    ({"teams": {"otters": {"players": {"Nobody": "无名"}}}}, "lang/zh.yaml → teams → otters → players: there is no 'Nobody' in the pack"),
    ({"teams": {"otters": {"name": ["x"]}}}, "lang/zh.yaml → teams → otters → name: must be a text"),
    ({"strategies": {"otters": {"name": "长" * 500}}}, "must be a text of up to 120 characters"),
    ({"coach": "?"}, "there is no 'coach' in the pack"),
])
def test_a_wrong_name_in_a_language_file_is_found(content, problem):
    with pytest.raises(packs.PackError) as caught:
        in_chinese(content)
    assert problem in str(caught.value)


def test_a_replay_takes_only_the_names_of_its_teams(tmp_path):
    install(tmp_path, in_chinese())
    meta = {"teams": {"team_a": {"name": "Otters"}, "team_b": {"name": "Wolves"}}, "strategies": {"team_a": {"name": "otters"}}}
    assert packs.names_of_match(meta, packs.names(tmp_path)) == {"zh": {
        "teams": {"Otters": "河獭队"}, "players": {"Otters": {"P0": "门将零"}}, "strategies": {"otters": {"name": "急流"}}}}
    assert packs.names_of_match({"teams": {"team_a": {"name": "Wolves"}}}, packs.names(tmp_path)) == {}


def test_the_page_gets_the_texts_and_the_names(tmp_path):
    install(tmp_path, in_chinese())
    client = TestClient(create_app(log_dir=str(tmp_path), seed_defaults=False))
    script = client.get("/lang/packs.js")
    assert script.headers["content-type"].startswith("text/javascript") and "河獭队" in script.text and '"common.save": "保存"' in script.text
    assert client.get("/api/packs/names").json()["zh"]["teams"] == {"Otters": "河獭队"}
    refused = client.post("/api/packs", content=raw({}), headers={"content-type": "application/zip"}).json()
    assert refused == {"detail": "The pack has no teams", "code": "pack.no_teams", "values": {}}
    assert {t["title"] for t in client.get("/api/tactics?lang=zh").json()["groups"][3]["topics"]} >= {"伪九号", "单后腰"}


def test_the_command_line_packs_a_folder_of_languages(tmp_path):
    install(tmp_path, pack())
    (tmp_path / "words").mkdir()
    (tmp_path / "words/zh.yaml").write_text(yaml.safe_dump(CHINESE, allow_unicode=True), encoding="utf-8")
    pack_cli(["build", "otters", "--id", "o", "--name", "O", "--version", "1", "--languages", str(tmp_path / "words"),
              "--data-dir", str(tmp_path), "--out", str(tmp_path / "o.pitchpack")])
    assert packs.read_pack((tmp_path / "o.pitchpack").read_bytes()).languages["zh"]["teams"] == {"Otters": "河獭队"}


# ── the way back to the version of the pack ──────────────────────────

TACTIC = "name: Rapids\ndescription: Forward at once.\nformation: 4-3-3\nplayers:\n  ST: {role: poacher, note: Drops to the ball.}\n"
CHINESE = {"strategies": {"otters": {"name": "急流", "description": "向前打。", "notes": {"ST": "回撤接应。"}}},
           "teams": {"otters": {"name": "河獭队", "players": {f"P{i}": f"球员{i}" for i in range(11)}}}}


def described(team_extra=None, tactic=TACTIC, **info):
    return pack({**files("herons"), "teams/otters.yaml": team("otters", **(team_extra or {})), "strategies/otters.yaml": tactic.encode(),
                 "lang/zh.yaml": yaml.safe_dump(CHINESE, allow_unicode=True).encode()}, **info)


def test_a_changed_team_goes_back_to_the_version_of_the_pack(tmp_path):
    install(tmp_path, described())
    before = tree(tmp_path)
    (tmp_path / "configs/teams/otters.yaml").write_bytes(team("otters", color="#123456"))
    (tmp_path / "strategies/otters.yaml").write_text(TACTIC.replace("4-3-3", "4-4-2").replace("ST:", "LS:"))
    (tmp_path / "configs/teams/herons.yaml").write_bytes(team("herons", color="#123456"))
    [entry] = packs.installed(tmp_path)
    assert entry["can_restore"] and {i["name"] for i in entry["changed"]} == {"otters", "herons"}
    assert packs.restore(tmp_path, "river-league", "otters") == [{"kind": "strategy", "name": "otters"}, {"kind": "team", "name": "otters"}]
    after = tree(tmp_path)
    assert all(after[name] == before[name] for name in ("configs/teams/otters.yaml", "strategies/otters.yaml"))
    assert packs.installed(tmp_path)[0]["changed"] == [{"kind": "team", "name": "herons"}]      # the others are left alone


def test_after_keep_mine_the_way_back_leads_to_the_newer_version(tmp_path):
    install(tmp_path, described())
    (tmp_path / "configs/teams/otters.yaml").write_bytes(team("otters", color="#123456"))
    install(tmp_path, described({"color": "#abcdef"}, version="2.0"), "keep")
    assert read_team(tmp_path, "otters")["color"] == "#123456"
    packs.restore(tmp_path, "river-league", "otters")
    assert read_team(tmp_path, "otters")["color"] == "#abcdef"
    assert packs.installed(tmp_path)[0]["changed"] == []


def test_no_way_back_without_the_files_of_the_pack(tmp_path):
    client = TestClient(create_app(str(tmp_path), seed_defaults=False))
    install(tmp_path, described())
    assert client.post("/api/packs/river-league/teams/otters/restore").json()["restored"][1] == {"kind": "team", "name": "otters"}
    assert client.post("/api/packs/river-league/teams/swans/restore").json()["code"] == "pack.not_its_team"
    (tmp_path / "packs/river-league.zip").unlink()           # imported by an earlier version
    assert packs.installed(tmp_path)[0]["can_restore"] is False
    refused = client.post("/api/packs/river-league/teams/otters/restore")
    assert refused.status_code == 409 and refused.json()["code"] == "pack.not_kept"


def test_removing_a_pack_takes_its_copy_along(tmp_path):
    install(tmp_path, described())
    packs.remove(tmp_path, "river-league")
    assert list((tmp_path / "packs").iterdir()) == []


def test_what_the_user_has_rewritten_is_not_hidden_by_a_translation(tmp_path):
    install(tmp_path, described())
    (tmp_path / "strategies/otters.yaml").write_text(TACTIC.replace("Drops to the ball.", "Stays up front."))
    texts = packs.names(tmp_path)["zh"]["strategies"]["otters"]
    assert texts == {"name": "急流", "description": "向前打。"}
    (tmp_path / "configs/teams/otters.yaml").write_bytes(team("otters", name="River Otters"))
    assert packs.names(tmp_path)["zh"]["players"]["River Otters"]["P3"] == "球员3"


def test_the_team_pages_get_teams_strategies_and_packs_in_one(tmp_path):
    client = TestClient(create_app(str(tmp_path), seed_defaults=False))
    assert client.get("/api/browse").json() == {"teams": {}, "strategies": {}, "packs": []}
    install(tmp_path, described())
    data = client.get("/api/browse").json()
    assert data["teams"]["otters"]["players"][0]["name"] == "P0"
    assert data["strategies"]["otters"]["players"]["ST"]["role"] == "poacher" and data["strategies"]["herons"] is None      # code
    assert data["packs"][0]["teams"] == ["herons", "otters"]

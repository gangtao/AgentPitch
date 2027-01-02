"""Issue #222 — the squad editor shows the value the engine uses for a blank attribute."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from src.api.http_server.team_config_payload import PlayerLookPayload, TeamPlayerPayload
from src.foundation.config_models import PlayerLook
from src.foundation.player_attribute import ROLE_DEFAULTS, ROLE_HEIGHT_CM
from tests.integration.action_resolution_engine.test_physics_3d import build  # noqa: F401

SCRIPT = Path("src/api/http_server/static/squad-editor.js")

RUN = """
import { ATTRIBUTES, effective } from %s;
const players = JSON.parse(process.argv[2]);
console.log(JSON.stringify(players.map((p) => Object.fromEntries(ATTRIBUTES.map((k) => [k, effective(p, k)])))));
"""


@pytest.fixture(scope="module")
def effective(tmp_path_factory):
    if shutil.which("node") is None:
        pytest.skip("needs node")
    folder = tmp_path_factory.mktemp("squad")
    (folder / "squad.mjs").write_text(SCRIPT.read_text())
    (folder / "run.mjs").write_text(RUN % json.dumps("./squad.mjs"))

    def run(*players):
        out = subprocess.run(["node", str(folder / "run.mjs"), json.dumps(players)], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)
    return run


def test_every_attribute_of_the_api_can_be_edited(effective):
    shown = set(effective({"role": "GK"})[0])
    assert shown == set(TeamPlayerPayload.model_fields) - {"player_id", "name", "number", "role", "look", "foot"}      # these have fields of their own


def test_the_editor_offers_the_feet_a_team_file_may_have(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("needs node")
    (tmp_path / "squad.mjs").write_text(SCRIPT.read_text())
    (tmp_path / "run.mjs").write_text('import { FEET } from "./squad.mjs"; console.log(JSON.stringify(FEET));')
    feet = json.loads(subprocess.run(["node", str(tmp_path / "run.mjs")], capture_output=True, text=True, check=True).stdout)
    assert all(TeamPlayerPayload(role="MID", foot=foot).foot == foot for foot in feet) and set(feet) == {"left", "right", "both"}
    for lang in ("en", "zh"):
        texts = json.loads((SCRIPT.parent / "lang" / f"{lang}.json").read_text(encoding="utf-8"))
        assert all(f"squad.foot.{foot}" in texts for foot in feet)


def test_looks_offered_are_the_ones_a_team_file_may_have(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("needs node")
    (tmp_path / "squad.mjs").write_text(SCRIPT.read_text())
    (tmp_path / "run.mjs").write_text('import { LOOKS } from "./squad.mjs"; console.log(JSON.stringify(LOOKS));')
    looks = json.loads(subprocess.run(["node", str(tmp_path / "run.mjs")], capture_output=True, text=True, check=True).stdout)
    assert set(looks) == set(PlayerLook.model_fields) == set(PlayerLookPayload.model_fields)
    for model in (PlayerLook, PlayerLookPayload):
        for key, values in looks.items():
            for value in values:
                assert getattr(model(**{key: value}), key) == value
    for lang in ("en", "zh"):
        texts = json.loads((SCRIPT.parent / "lang" / f"{lang}.json").read_text(encoding="utf-8"))
        assert all(f"squad.look.{k}.{str(v).lower()}" in texts for k, values in looks.items() for v in values)


def test_blank_values_match_the_engine(effective, build):  # noqa: F811
    roles = list(ROLE_DEFAULTS)
    shown = effective(*({"role": r} for r in roles))
    gsm, _, _ = build()
    slot = gsm.state.players["team_a_1"]
    for role, values in zip(roles, shown, strict=True):
        assert {k: values[k] for k in ROLE_DEFAULTS[role]} == ROLE_DEFAULTS[role]
        assert values["height_cm"] == ROLE_HEIGHT_CM[role]
        attr = gsm.config.team_a.players[1].model_copy(update={
            **ROLE_DEFAULTS[role], "role": role, **dict.fromkeys(set(values) - set(ROLE_DEFAULTS[role])),
            "stamina": 10, "offensive": 10})
        engine = gsm._player_record(attr, "team_a", "team_a_1", slot["formation_position"], 100.0)
        assert {k: engine[k] for k in values} == values


def test_the_team_page_saves_the_looks():
    """It copies the players field by field."""
    assert "out.look = p.look" in (SCRIPT.parent / "config-teams.js").read_text(encoding="utf-8")

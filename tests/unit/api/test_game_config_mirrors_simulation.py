"""Issue #131 — the Game tab's copy of the physics knobs matches the engine.

src/api may not import src/foundation (ADR-0006), so nothing but this test
keeps the two in step.
"""

import re
from pathlib import Path

import pytest

import src.api.http_server.game_config as game_config
from src.foundation.config_models import SimulationConfig

FIELDS = [(SimulationConfig, "crossbar_height"), (SimulationConfig, "physics_3d_enabled"),
          (SimulationConfig, "ball_bounce"), (SimulationConfig, "ball_rolling_resistance"),
          (SimulationConfig, "headers_enabled"), (SimulationConfig, "fouls_enabled"),
          (SimulationConfig, "tackle_foul_base"), (SimulationConfig, "beaten_foul_base"),
          (SimulationConfig, "foul_box_caution"), (SimulationConfig, "foul_yellow_share"),
          (SimulationConfig, "foul_red_share"), (SimulationConfig, "carry_slowdown"),
          (SimulationConfig, "carry_risk"), (SimulationConfig, "heavy_touch_rate"),
          (SimulationConfig, "kick_setup_ticks"), (SimulationConfig, "running_kick_error"),
          (SimulationConfig, "sprint_seconds"), (SimulationConfig, "ball_out_ticks")]
JS = Path("src/api/http_server/static/config-game.js").read_text(encoding="utf-8")


def _api_field(name):
    for model in vars(game_config).values():
        if name in getattr(model, "model_fields", {}):
            return model.model_fields[name]
    raise AssertionError(f"{name} missing from the API model")


@pytest.mark.parametrize("model,name", FIELDS)
def test_defaults_and_limits_match(model, name):
    engine, api = model.model_fields[name], _api_field(name)
    assert api.default == engine.default
    assert sorted(map(str, api.metadata)) == sorted(map(str, engine.metadata))
    assert f"key: '{name}'" in JS
    shown = re.search(rf"^    {name}: (\S+?),$", JS, re.M).group(1)
    assert shown == str(engine.default).lower()

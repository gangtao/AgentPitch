"""Issue #172 — a penalty awarded just before the end of a half is still taken."""
import json

import pytest

from src.foundation.action_resolution_engine import ActionResolutionEngine
from src.orchestration.tick_engine import TickEngine
from tests.integration.tick_engine.test_foul_system_match import _aggressive_config, _seed_strategies


@pytest.mark.parametrize("awarded, half_time_at", [(595, 300), (290, None)])
@pytest.mark.parametrize("seed", range(4))
def test_the_half_lasts_until_the_penalty_is_decided(tmp_path, monkeypatch, awarded, half_time_at, seed):
    resolve = ActionResolutionEngine.resolve_tick

    def with_penalty(self, tick, history):
        records = resolve(self, tick, history)
        if tick == awarded:
            records.pop("system", None)
            goal = self.gsm.state.field["team_b_goal_x"]
            self._resolve_penalty_kick("team_b", "team_a", (abs(goal - 5.0), 30.0), "team_b_1",
                                       self.gsm.build_tick_snapshot(), tick, records)
        return records

    monkeypatch.setattr(ActionResolutionEngine, "resolve_tick", with_penalty)
    config = _aggressive_config(tmp_path, seed=seed)
    config = config.model_copy(update={"simulation": config.simulation.model_copy(update={"fouls_enabled": False})})
    _seed_strategies(config)
    TickEngine().run_match(config)
    folder = next(p for p in tmp_path.iterdir() if (p / "events.jsonl").exists())
    ticks = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    kick = next(t["tick"] for t in ticks for a in t["actions"] if a["details"].get("penalty_kick"))
    assert kick > awarded + 40
    meta = json.loads((folder / "meta.json").read_text())
    breaks = [t["tick"] for t in meta["phase_transitions"] if t["new_phase"] == "half_time"]
    assert len(breaks) == 1
    if half_time_at is None:
        assert breaks[0] > kick, "the break waits for the penalty"
    else:
        assert breaks == [half_time_at] and ticks[-1]["tick"] >= kick

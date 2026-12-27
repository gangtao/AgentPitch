"""Issue #92 — shot-sharing guard and concentration detector."""

import argparse

import pytest

from src.foundation.action import Move, Pass, Shoot
from src.foundation.sandbox import ExecutionStatus, RestrictedPythonSandbox
from src.orchestration.cli.share_shots import run
from src.strategy.shot_sharing import (
    apply_guard, detect_concentration, has_guard, remove_guard,
)

ALWAYS_SHOOT = (
    "# header: kept\n"
    "def decide(game_state, player_state, history):\n"
    "    if player_state['has_ball']:\n"
    "        return Shoot(angle=0.0, power=16)\n"
    "    return Hold()\n")
FEED_STRIKER = (
    "def decide(game_state, player_state, history):\n"
    "    if player_state['has_ball']:\n"
    "        return Pass(target_pos=game_state['players']['team_a_10']['position'], power=12)\n"
    "    return Hold()\n")


def _world(me, positions, *, mirrored=False, **over):
    """team_a attacks x=100 (x=0 when mirrored); positions are for team_a attacking +x."""
    def place(xy):
        return (100.0 - xy[0], xy[1]) if mirrored else xy
    roles = {"0": "GK", "10": "FWD", "9": "MID", "8": "MID", "3": "DEF"}
    players = {}
    for pid, xy in positions.items():
        team, idx = pid.rsplit("_", 1)
        players[pid] = {"team": team, "role": roles.get(idx, "MID"), "position": place(xy)}
    carrier = over.pop("carrier", me)
    gs = {
        "tick": 100, "my_team": "team_a", "my_player_id": me, "restart_kicker": None,
        "ball": {"position": place(positions[carrier]), "velocity": (0, 0), "carrier_id": carrier,
                 "possession": "team_a"},
        "players": players,
        "field": {"width": 100.0, "height": 60.0, "goal_top": 33.66, "goal_bottom": 26.34,
                  "team_a_goal_x": 100.0 if mirrored else 0.0,
                  "team_b_goal_x": 0.0 if mirrored else 100.0},
        **over}
    ps = {"role": players[me]["role"], "team": "team_a", "player_id": me, "has_ball": carrier == me,
          "position": players[me]["position"], "cooldown_remaining": 0}
    return gs, ps


def _shots(pid, n, start=0):
    return [{"tick": start + i, "actions": [
        {"player_id": pid, "team": "team_a", "action": "Shoot", "result": "ok", "details": {}}]}
        for i in range(n)]


def _decide(source, gs, ps, history=()):
    sandbox = RestrictedPythonSandbox()
    assert sandbox.compile("p", apply_guard(source)).status == ExecutionStatus.SUCCESS
    result = sandbox.execute("p", gs, ps, list(history))
    assert result.status == ExecutionStatus.SUCCESS, result.error_type
    return result.action


# Keeper and one defender deep, so nobody below is offside.
OPP = {"team_b_0": (99.0, 30.0), "team_b_3": (90.0, 50.0)}


@pytest.mark.parametrize("mirrored", [False, True])
class TestGuard:
    def test_close_shot_is_kept(self, mirrored):
        gs, ps = _world("team_a_10", {"team_a_10": (90.0, 30.0), "team_a_9": (75.0, 45.0), **OPP},
                        mirrored=mirrored)
        assert isinstance(_decide(ALWAYS_SHOOT, gs, ps), Shoot)

    def test_shot_is_squared_to_a_better_placed_team_mate(self, mirrored):
        gs, ps = _world("team_a_10", {"team_a_10": (88.0, 42.0), "team_a_9": (87.5, 30.0), **OPP},
                        mirrored=mirrored)
        action = _decide(ALWAYS_SHOOT, gs, ps)
        assert isinstance(action, Pass)
        assert action.target_pos == gs["players"]["team_a_9"]["position"]

    def test_never_squares_to_an_offside_player(self, mirrored):
        gs, ps = _world("team_a_10", {"team_a_10": (85.0, 42.0), "team_a_9": (94.0, 30.0), **OPP},
                        mirrored=mirrored)
        assert isinstance(_decide(ALWAYS_SHOOT, gs, ps), Shoot)

    def test_overused_player_gives_up_long_shots(self, mirrored):
        spots = {"team_a_10": (76.0, 30.0), "team_a_9": (66.0, 40.0), **OPP}
        gs, ps = _world("team_a_10", spots, mirrored=mirrored)
        assert isinstance(_decide(ALWAYS_SHOOT, gs, ps), Shoot)
        assert isinstance(_decide(ALWAYS_SHOOT, gs, ps, _shots("team_a_10", 5)), Pass)

    def test_creator_shoots_when_the_striker_is_overused(self, mirrored):
        spots = {"team_a_9": (78.0, 33.0), "team_a_10": (90.0, 30.0),
                 "team_b_0": (99.0, 30.0), "team_b_3": (90.5, 31.0)}
        gs, ps = _world("team_a_9", spots, mirrored=mirrored)
        action = _decide(FEED_STRIKER, gs, ps, _shots("team_a_10", 5))
        assert isinstance(action, Shoot)

    def test_supporting_run_stays_onside(self, mirrored):
        spots = {"team_a_10": (80.0, 30.0), "team_a_9": (68.0, 40.0), "team_a_8": (65.0, 20.0), **OPP}
        gs, ps = _world("team_a_9", spots, mirrored=mirrored, carrier="team_a_10")
        action = _decide(ALWAYS_SHOOT, gs, ps)
        assert isinstance(action, Move) and action.speed == 1.0
        assert action.dx * (-1 if mirrored else 1) > 0
        # Level with the second-last opponent (x = 90) is the furthest legal spot.
        assert 80.0 < 68.0 + abs(action.dx) <= 90.0

    def test_restarts_and_defenders_are_left_alone(self, mirrored):
        spots = {"team_a_3": (88.0, 42.0), "team_a_10": (88.0, 42.0), "team_a_9": (87.5, 30.0), **OPP}
        gs, ps = _world("team_a_3", spots, mirrored=mirrored)
        assert isinstance(_decide(ALWAYS_SHOOT, gs, ps), Shoot)
        gs, ps = _world("team_a_10", spots, mirrored=mirrored, restart_kicker="team_a_10")
        assert isinstance(_decide(ALWAYS_SHOOT, gs, ps), Shoot)


class TestPatching:
    def test_round_trip_and_idempotence(self):
        guarded = apply_guard(ALWAYS_SHOOT)
        assert has_guard(guarded) and apply_guard(guarded) == guarded
        assert guarded.startswith("# header: kept\n")
        assert remove_guard(guarded) == ALWAYS_SHOOT
        assert remove_guard(ALWAYS_SHOOT) == ALWAYS_SHOOT

    @pytest.mark.parametrize("source", ["x = 1\n", ALWAYS_SHOOT + ALWAYS_SHOOT])
    def test_rejects_unexpected_sources(self, source):
        with pytest.raises(ValueError):
            apply_guard(source)

    def test_cli(self, tmp_path, capsys):
        good, bad = tmp_path / "good.py", tmp_path / "bad.js"
        good.write_text(ALWAYS_SHOOT)
        bad.write_text("function decide() {}")
        assert run(argparse.Namespace(files=[str(good)], remove=False)) == 0
        assert has_guard(good.read_text())
        assert run(argparse.Namespace(files=[str(good)], remove=True)) == 0
        assert good.read_text() == ALWAYS_SHOOT
        assert run(argparse.Namespace(files=[str(bad)], remove=False)) == 1


def _stats(*shots):
    return {"teams": {"team_a": {"shots": sum(shots), "name": "Alpha"}, "team_b": {"shots": 0}},
            "players": {f"team_a_{i}": {"team": "team_a", "shots": n, "name": f"P{i}"}
                        for i, n in enumerate(shots)}}


def test_detector_thresholds():
    assert detect_concentration(_stats(7, 3)) == [
        {"slot": "team_a", "name": "Alpha", "player": "P0", "player_shots": 7, "team_shots": 10}]
    assert detect_concentration(_stats(6, 4)) == []      # exactly 60% is allowed
    assert detect_concentration(_stats(7, 0)) == []      # too few shots to judge

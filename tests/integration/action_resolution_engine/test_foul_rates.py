"""Issue #145 — where fouls come from and how often they happen."""
from src.foundation.action import Move, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


def _dribble_past(build, spot, seeds=150, **sim):
    """A carrier runs at a defender; returns (times he got past, fouls on him, restarts)."""
    past, fouls, restarts = 0, 0, []
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed, **sim)
        _place(gsm, team_a_4=spot, team_b_2=(spot[0] + 1.6, spot[1]))
        gsm.state.players["team_a_4"].update(dribbling=20, speed=20)
        gsm.state.players["team_b_2"].update(strength=2, offensive=10)
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position(spot)
        sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=1.0)
        for tick in range(1, 6):
            record = are.resolve_tick(tick, [])
            if record["team_a_4"].get("dribble_result"):
                past += record["team_a_4"]["dribble_result"] == "success"
                if record["team_b_2"].get("result") == "foul":
                    fouls += 1
                    restarts.append(record["system"]["restart_type"])
                break
    return past, fouls, restarts


def test_a_beaten_defender_sometimes_fouls(build):
    past, fouls, restarts = _dribble_past(build, (55.0, 30.0))
    assert past > 100
    assert 0.15 * past < fouls < 0.35 * past
    assert set(restarts) == {"free_kick_foul"}


def test_defenders_are_careful_in_their_own_box(build):
    _, midfield, _ = _dribble_past(build, (55.0, 30.0))
    _, box, restarts = _dribble_past(build, (90.0, 30.0))
    assert 0 < box < 0.7 * midfield
    assert set(restarts) == {"penalty_kick"}


def test_no_fouls_when_switched_off(build):
    past, fouls, _ = _dribble_past(build, (55.0, 30.0), seeds=60, fouls_enabled=False)
    assert past > 30 and fouls == 0


def test_an_average_tackle_is_a_foul_about_one_time_in_three(build):
    fouls = 0
    for seed in range(200):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, team_a_4=(50.0, 30.0), team_b_2=(51.0, 30.0))
        gsm.state.players["team_b_2"]["offensive"] = 10
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position((50.0, 30.0))
        sandbox.actions["team_b_2"] = Tackle("team_a_4")
        fouls += are.resolve_tick(50, [])["team_b_2"].get("result") == "foul"
    assert 50 < fouls < 95

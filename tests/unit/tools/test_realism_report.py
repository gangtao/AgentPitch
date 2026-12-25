"""Issue #30 — tools/realism_report.py metrics."""

from tools.realism_report import aggregate, analyse_match

META = {
    "field_width": 100.0, "field_height": 60.0, "tick_rate": 10,
    "final_score": {"team_a": 1, "team_b": 0}, "phase_transitions": [],
    "teams": {
        "team_a": {"roster": [{"player_id": "team_a_0", "role": "GK"},
                              {"player_id": "team_a_1", "role": "DEF"},
                              {"player_id": "team_a_2", "role": "FWD"}]},
        "team_b": {"roster": [{"player_id": "team_b_0", "role": "GK"},
                              {"player_id": "team_b_1", "role": "DEF"},
                              {"player_id": "team_b_2", "role": "FWD"}]},
    },
}
POS = {"team_a_0": [3, 30], "team_a_1": [10, 20], "team_a_2": [45, 30],
       "team_b_0": [97, 33], "team_b_1": [80, 30], "team_b_2": [20, 30]}


def _tick(n, possession, ball=(20.0, 30.0), positions=None, actions=()):
    return {"tick": n, "ball_possession": possession, "ball_position": list(ball),
            "player_positions": positions or POS, "actions": list(actions)}


def _act(pid, action, **details):
    return {"player_id": pid, "team": pid[:6], "action": action, "result": "ok",
            "details": {"result": "ok", **details}}


def test_completed_pass_flight_is_loose_but_not_uncontrolled():
    ticks = [_tick(0, None, actions=[_act("team_a_1", "Pass")]), _tick(1, None),
             _tick(2, "team_a"), _tick(3, None)]
    m = analyse_match(META, ticks)
    assert m["loose_pct"] == 75.0
    assert m["uncontrolled_pct"] == 25.0


def test_goal_side_measured_only_outside_the_twelve_unit_band():
    assert analyse_match(META, [_tick(0, "team_b")])["defenders_goal_side_pct"] == 100.0
    assert analyse_match(META, [_tick(0, "team_b", ball=(5.0, 30.0))])["defenders_goal_side_pct"] == 0.0


def test_directions_flip_after_half_time():
    meta = {**META, "phase_transitions": [
        {"tick": 0, "old_phase": "half_time", "new_phase": "kick_off"}]}
    # team_a now defends x=100, so a ball at x=20 is in team_b's third.
    m = analyse_match(meta, [_tick(0, "team_a")])
    assert m["defenders_goal_side_pct"] == 0.0


def test_teleports_restarts_and_shots():
    moved = {**POS, "team_a_2": [60, 30]}
    ticks = [_tick(0, "team_a"),
             _tick(1, None, positions=moved, actions=[
                 _act("team_a_2", "Shoot"),
                 _act("system", "Hold", out_of_bounds=True, restart_type="corner_kick")])]
    m = analyse_match(META, ticks)
    assert (m["teleports"], m["shots"], m["corner_kicks"]) == (1, 1, 1)
    assert m["shot_dist_median"] == 40.0


def test_aggregate_keeps_worst_case_for_max_metrics():
    out = aggregate([{"gk_max_dist": 5.0, "shots": 2}, {"gk_max_dist": 9.0, "shots": 4}])
    assert out == {"gk_max_dist": 9.0, "shots": 3.0}


def test_physics_metrics():
    ticks = [{**_tick(0, None, actions=[_act("team_a_1", "Pass")]), "ball_height": 0.0},
             {**_tick(1, None, actions=[_act("team_a_2", "Pass", header=True)]), "ball_height": 2.0},
             {**_tick(2, None, actions=[_act("team_b_1", "Hold", ball_pickup="success")]),
              "ball_height": 0.2},
             {**_tick(3, None, actions=[_act("team_b_0", "Hold", goalkeeper_save="failed"),
                                        _act("team_a_0", "Hold", goalkeeper_save="blocked")]),
              "ball_height": 0.0}]
    m = analyse_match(META, ticks)
    assert m["pass_completion_pct"] == 50.0      # headed on by a team-mate, then lost
    assert m["headers"] == 1
    assert m["save_pct"] == 50.0
    assert m["ball_airborne_pct"] == 25.0 and m["ball_height_max"] == 2.0


def test_logs_without_height_still_work():
    assert analyse_match(META, [_tick(0, "team_a")])["ball_height_max"] == 0.0


def test_kick_off_after_a_goal_is_not_a_teleport():
    kick_off = {p: [100 - x, y] for p, (x, y) in POS.items()}
    ticks = [_tick(0, None, ball=(101.0, 30.0)), _tick(1, "team_a", ball=(50.0, 30.0), positions=kick_off)]
    assert analyse_match(META, ticks)["teleports"] == 0

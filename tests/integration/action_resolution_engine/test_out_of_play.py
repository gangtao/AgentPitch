"""Issue #146 — how the ball leaves the pitch, and blocked shots."""
import pytest

from src.foundation.action import Shoot, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import (  # noqa: F401
    _kick, _loose_ball, _place, build,
)


def _restart(gsm, are, first=1, ticks=40):
    for tick in range(first, first + ticks):
        system = are.resolve_tick(tick, []).get("system", {})
        if system.get("restart_type"):
            return system["restart_type"]
        if gsm.state.ball["carrier_id"]:
            return None
    return None


def _cross(build, attacker, seeds=80):
    """A low cross reaches a defender in front of his goal. Returns the restarts."""
    out = []
    for seed in range(seeds):
        gsm, are, _ = build(seed=seed)
        _place(gsm, team_b_2=(94.0, 24.0), team_a_4=attacker)
        _loose_ball(gsm, are, (94.0, 14.0), (0.0, 14.0), by="team_a_3")
        out.append(_restart(gsm, are))
    return out


def test_nobody_puts_it_behind_who_was_not_told_to(build):
    """Where a clearance goes is up to the strategy; the engine does not make corners (#319)."""
    assert _cross(build, attacker=(92.5, 26.0)).count("corner_kick") <= 8


def test_he_never_puts_it_into_his_own_net(build):
    for seed in range(80):
        gsm, are, _ = build(seed=seed)
        _place(gsm, team_b_2=(97.0, 30.0), team_a_4=(95.0, 31.0), team_b_0=(99.0, 45.0))
        _loose_ball(gsm, are, (97.0, 20.0), (0.0, 14.0), by="team_a_3")
        for tick in range(1, 30):
            record = are.resolve_tick(tick, [])
            if record.get("team_b_2", {}).get("shot_deflection"):
                break
        _restart(gsm, are, first=tick + 1)
        assert gsm.state.score["team_a"] == 0


def test_tackles_on_the_touchline_send_the_ball_into_touch(build):
    def throws(y):
        n = 0
        for seed in range(80):
            gsm, are, sandbox = build(seed=seed, fouls_enabled=False, tackle_clean_share=0.0)
            _place(gsm, team_a_4=(50.0, y), team_b_2=(51.0, y + 0.5))
            gsm.transfer_possession(None, "team_a_4")
            gsm.update_ball_position((50.0, y))
            sandbox.actions["team_b_2"] = Tackle("team_a_4")
            poked = are.resolve_tick(50, [])["team_b_2"].get("result") == "blocked"
            sandbox.actions.clear()
            n += poked and _restart(gsm, are, first=51) == "throw_in"
        return n
    assert throws(2.0) > 10 + 3 * throws(25.0)


@pytest.mark.parametrize("spot, blocked", [((88.0, 30.7), True), ((88.0, 32.5), False)])
def test_a_defender_blocks_what_he_can_reach(build, spot, blocked):
    """He gets a leg to a shot 70 cm beside him, but not to one that is 2.5 m away."""
    blocks = 0
    for seed in range(60):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, team_a_4=(80.0, 30.0), team_b_2=spot, team_b_0=(99.0, 5.0))
        gsm.state.players["team_a_4"].update(shooting=20, skill=20)
        _, records = _kick(gsm, are, sandbox, "team_a_4", Shoot(angle=0.0, power=17, height=0.4), ticks=8)
        blocks += any(r.get("team_b_2", {}).get("shot_deflection") for r in records)
    assert (blocks >= 8) if blocked else blocks == 0


def test_a_ricochet_surprises_both_teams(build):
    gsm, are, _ = build()
    physics = are.physics
    a, b = gsm.state.players["team_a_4"], gsm.state.players["team_b_4"]
    are._last_touching_team, physics._touch_tick = "team_b", 10
    physics._ricochet = False
    assert physics._alertness(12, b) == 1.0 > physics._alertness(12, a)
    physics._ricochet = True
    assert physics._alertness(12, b) == physics._alertness(12, a) < 0.2


def test_a_defender_next_to_the_crosser_blocks_crosses_behind(build):
    """Issue #168: out wide near the goal line he expects the cross; in midfield he has to react."""
    def blocked(x):
        blocks = corners = 0
        for seed in range(120):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_b_2=(x, 11.0))
            _loose_ball(gsm, are, (x + 0.35, 9.0), (0.0, 18.0), by="team_a_3")        # not straight at his legs
            for tick in range(1, 4):
                if are.resolve_tick(tick, []).get("team_b_2", {}).get("shot_deflection"):
                    blocks += 1
                    corners += _restart(gsm, are, first=tick + 1) == "corner_kick"
                    break
        return blocks, corners
    near_goal, corners = blocked(92.0)
    midfield, _ = blocked(50.0)
    assert near_goal > 1.5 * midfield
    assert corners > 0.4 * near_goal


def test_a_header_in_front_of_his_own_goal_is_a_clearance(build):
    """Issue #168: with an opponent 3 m away he heads it clear there, further out he plays on."""
    def cleared(x):
        headers = clearances = 0
        for seed in range(80):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_b_2=(x, 24.0), team_a_4=(x - 2.8, 25.0))
            _loose_ball(gsm, are, (x, 18.0), (0.0, 14.0), height=2.0, vertical=1.5, by="team_a_3")
            for tick in range(1, 8):
                record = are.resolve_tick(tick, []).get("team_b_2", {})
                if record.get("header") or record.get("ball_pickup") == "success":
                    headers += 1
                    clearances += record.get("action") == "Clear"
                    break
        return clearances / max(1, headers), headers
    near_goal, n = cleared(93.0)
    further_out, m = cleared(76.0)
    assert min(n, m) >= 20
    assert near_goal > 0.9 > 0.2 > further_out

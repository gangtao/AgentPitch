"""Law 5: the referee lets play go on when the fouled team is better off for it, and goes back to the foul when it was not."""
import pytest

from src.foundation.action import Move, Shoot, Tackle
from src.foundation.action_resolution_engine import advantage
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

SURE = dict(advantage_enabled=True, whistle_seconds=0.0, tackle_foul_base=1.0, beaten_foul_base=0.0, foul_yellow_share=0.0, foul_red_share=0.0)


def _fouled(build, spot=(70.0, 30.0), others=None, victim=None, seed=7, **sim):  # noqa: F811
    """team_a attacks to the right; team_b_2 fouls team_a_4 at `spot`. Returns what a test needs to go on."""
    gsm, are, sandbox = build(seed=seed, **{**SURE, **sim})
    _place(gsm, team_a_4=spot, team_b_2=(spot[0] - 1.0, spot[1]), **(others or {}))
    gsm.state.players["team_a_4"].update(victim or {})
    gsm.state.players["team_b_2"].update(offensive=20, temperament=1)
    gsm.transfer_possession(None, "team_a_4")
    gsm.update_ball_position(spot)
    sandbox.actions["team_b_2"] = Tackle("team_a_4", force=1.5)
    record = are.resolve_tick(50, [])
    assert record["team_b_2"]["result"] == "foul"
    # He is left behind, so that he does not run into him again.
    del sandbox.actions["team_b_2"]
    if "system" not in record:
        _place(gsm, team_b_2=(spot[0] - 6.0, spot[1]))
    return gsm, are, sandbox, record


def _on_his_feet(build, **more):  # noqa: F811
    """The first match in which the fouled man keeps his feet and the ball."""
    for seed in range(40):
        gsm, are, sandbox, record = _fouled(build, victim=dict(strength=20), seed=seed, **more)
        if record["team_b_2"].get("kept_his_feet"):
            return gsm, are, sandbox, record
    raise AssertionError("never")


def _play(are, start, end):
    for tick in range(start, end):
        record = are.resolve_tick(tick, [])
        if record.get("system", {}).get("advantage"):
            return tick, record["system"]
    return None, None


def test_play_goes_on_when_he_keeps_the_ball_in_the_other_half(build):  # noqa: F811
    gsm, are, sandbox, record = _on_his_feet(build)
    assert record["team_b_2"]["advantage"] == "played" and "system" not in record
    assert gsm.state.ball["carrier_id"] == "team_a_4"
    sandbox.actions["team_a_4"] = Move(1.0, 0.0, 0.7)
    tick, outcome = _play(are, 51, 90)
    assert outcome["advantage"] == "came" and "restart_type" not in outcome
    assert tick == 50 + 10 * advantage.WAIT_SECONDS


def test_it_is_called_back_to_the_place_of_the_foul_when_the_ball_is_lost(build):  # noqa: F811
    gsm, are, sandbox, _ = _on_his_feet(build)
    sandbox.actions["team_a_4"] = Move(1.0, 0.0, 0.5)
    for tick in range(51, 56):
        assert "system" not in are.resolve_tick(tick, [])
    gsm.transfer_possession("team_a_4", "team_b_3")
    system = are.resolve_tick(56, [])["system"]
    assert system["advantage"] == "called_back" and system["foul"] is True
    assert (system["restart_type"], system["restart_team"]) == ("free_kick_foul", "team_a")
    assert system["restart_spot"] == pytest.approx((70.0, 30.0), abs=0.6)
    assert (system["offender_id"], system["victim"], system["offence_tick"]) == ("team_b_2", "team_a_4", 50)
    assert gsm.state.ball["possession"] in (None, "team_a")


def test_a_shot_uses_the_advantage_up(build):  # noqa: F811
    _, are, sandbox, _ = _on_his_feet(build)
    are.gsm.state.players["team_a_4"]["last_action_tick"] = -99
    sandbox.actions["team_a_4"] = Shoot(angle=0.6, power=15)
    _, outcome = _play(are, 51, 70)
    assert outcome["advantage"] == "came"


def test_a_team_mate_may_have_the_advantage(build):  # noqa: F811
    near = dict(team_a_3=(73.0, 31.0))
    outcomes = [_fouled(build, others=near, seed=seed, victim=dict(strength=1)) for seed in range(20)]
    down = [(gsm, record) for gsm, _, _, record in outcomes if record["team_b_2"].get("advantage") and not record["team_b_2"]["kept_his_feet"]]
    assert down, "he lies there, but a team-mate is nearest to the ball"
    gsm, _ = down[0]
    assert gsm.state.ball["carrier_id"] is None and gsm.state.ball["position"][0] > 69.0


@pytest.mark.parametrize("where", [
    dict(spot=(30.0, 30.0)),                                              # his own half, nobody is away
    dict(spot=(90.0, 30.0)),                                              # a penalty is better than any advantage
    dict(foul_red_share=1.0),                                             # serious foul play
    dict(others=dict(team_b_1=(71.5, 31.0), team_b_3=(71.5, 29.0))),      # surrounded
    dict(advantage_enabled=False)])
def test_otherwise_play_stops_at_once(build, where):  # noqa: F811
    for seed in range(12):
        _, _, _, record = _fouled(build, seed=seed, **where)
        assert record["system"]["restart_type"] in ("free_kick_foul", "penalty_kick")
        assert "advantage" not in record["team_b_2"]


def test_the_card_is_shown_at_the_next_stoppage(build):  # noqa: F811
    gsm, are, sandbox, record = _on_his_feet(build, foul_yellow_share=1.0)
    offender = gsm.state.players["team_b_2"]
    assert record["team_b_2"]["card_due"] == "yellow" and "card" not in record["team_b_2"]
    offender["yellow_cards"] = 1
    sandbox.actions["team_a_4"] = Move(1.0, 0.0, 0.5)
    tick, outcome = _play(are, 51, 90)
    assert outcome["advantage"] == "came" and offender["yellow_cards"] == 1 and not offender.get("sent_off")
    gsm.transfer_possession("team_a_4", None)
    gsm.update_ball_position((75.0, 0.4))
    gsm.update_ball_velocity((0.0, -2.0))
    cards = [c for t in range(tick + 1, tick + 12) for c in are.resolve_tick(t, []).get("system", {}).get("cards", [])]
    assert cards == [{"player": "team_b_2", "card": "yellow", "sent_off": True}] and offender["sent_off"]


def test_called_back_with_a_card_he_shows_it_there_and_then(build):  # noqa: F811
    gsm, are, sandbox, _ = _on_his_feet(build, foul_yellow_share=1.0)
    gsm.transfer_possession("team_a_4", "team_b_3")
    system = are.resolve_tick(51, [])["system"]
    assert (system["advantage"], system["card"]) == ("called_back", "yellow")
    assert gsm.state.players["team_b_2"]["yellow_cards"] == 1
    assert not any("cards" in are.resolve_tick(t, []).get("system", {}) for t in range(52, 60))

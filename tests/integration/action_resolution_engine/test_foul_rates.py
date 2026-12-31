"""Issue #145 — where fouls come from and how often they happen."""
from src.foundation.action import Move, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _loose_ball, _place, build  # noqa: F401


def _dribble_past(build, spot, seeds=300, force=1.0, **sim):
    """A carrier runs at a defender; returns (times he got past, fouls on him, restarts)."""
    past, fouls, restarts = 0, 0, []
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed, whistle_seconds=0.0, **sim)
        _place(gsm, team_a_4=spot, team_b_2=(spot[0] + 1.6, spot[1]))
        gsm.state.players["team_a_4"].update(dribbling=20, speed=20)
        gsm.state.players["team_b_2"].update(strength=2, offensive=10)
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position(spot)
        sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=1.0)
        if force:
            sandbox.actions["team_b_2"] = Tackle("team_a_4", force=force)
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
    assert past > 50
    assert 0.05 * past < fouls < 0.4 * past
    assert set(restarts) == {"free_kick_foul"}
    past, fouls, _ = _dribble_past(build, (55.0, 30.0), force=None)
    assert fouls < 0.05 * past, "one who did not tackle lets him go"


def test_he_decides_how_hard_he_goes_in(build):
    """In his own box the engine does not hold him back: that is up to him (#288)."""
    past, fouls, restarts = _dribble_past(build, (90.0, 30.0))
    assert fouls > 0.05 * past and set(restarts) == {"penalty_kick"}
    careful, fewer, _ = _dribble_past(build, (90.0, 30.0), force=0.4)
    assert fewer / careful < 0.5 * fouls / past


def _tackles(build, force, seeds=200):
    fouls = won = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, team_a_4=(50.0, 30.0), team_b_2=(51.0, 30.0))
        gsm.state.players["team_b_2"]["offensive"] = 10
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position((50.0, 30.0))
        sandbox.actions["team_b_2"] = Tackle("team_a_4", force=force)
        result = are.resolve_tick(50, [])["team_b_2"].get("result")
        fouls += result == "foul"
        won += result in ("controlled", "blocked")
    return fouls, won


def test_more_force_means_more_fouls_and_more_balls_won(build):
    (careful, won_softly), (usual, _), (hard, _) = _tackles(build, 0.4), _tackles(build, 1.0), _tackles(build, 1.5)
    assert careful < 0.4 * usual < usual < hard
    assert _tackles(build, float("nan"))[0] == usual, "nonsense counts as usual"
    # among the challenges that were no foul
    assert won_softly / (200 - careful) < _tackles(build, 1.0)[1] / (200 - usual)


def test_no_fouls_when_switched_off(build):
    past, fouls, _ = _dribble_past(build, (55.0, 30.0), seeds=60, fouls_enabled=False)
    assert past > 30 and fouls == 0


def _challenge(build, spot, run, carrier_run=(0.0, 0.0), minutes=18, seeds=400):
    """Fouls by a defender at `spot` who runs like that (m/s) into a carrier at (50, 30)."""
    fouls = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed)
        gsm.config = gsm.config.model_copy(update={"match": gsm.config.match.model_copy(update={"duration_minutes": minutes})})
        _place(gsm, team_a_4=(50.0, 30.0), team_b_2=spot)
        gsm.state.players["team_b_2"].update(offensive=10, velocity=(run[0] / 10, run[1] / 10))
        gsm.state.players["team_a_4"]["velocity"] = (carrier_run[0] / 10, carrier_run[1] / 10)
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position((50.6, 30.0))
        sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=0.5)
        sandbox.actions["team_b_2"] = Tackle("team_a_4")
        fouls += are.resolve_tick(50, [])["team_b_2"].get("result") == "foul"
    return fouls / seeds


def test_a_foul_follows_from_the_way_he_goes_in(build):
    """From behind there is a man in the way, and whoever comes in fast cannot pull out (#319)."""
    waits = _challenge(build, (51.0, 30.0), (0.0, 0.0), (4.0, 0.0))
    behind = _challenge(build, (49.0, 30.0), (4.0, 0.0), (4.0, 0.0))
    lunges = _challenge(build, (49.0, 30.0), (9.0, 0.0), (3.0, 0.0))
    assert waits < 0.11 < behind < lunges < 0.5


def test_the_length_of_the_match_makes_no_foul(build):
    assert len({_challenge(build, (49.0, 30.0), (6.0, 0.0), (4.0, 0.0), minutes=m, seeds=100) for m in (5, 18, 90)}) == 1


def _in_the_air(build, second, seeds=250, **sim):
    """Fouls when a high ball comes down on two men who both want it, one at (50, 30), the other at `second`."""
    fouls = []
    for seed in range(seeds):
        gsm, are, _ = build(seed=seed, whistle_seconds=0.0, **sim)
        _place(gsm, team_a_3=(50.0, 30.0), team_b_3=second)
        for pid in ("team_a_3", "team_b_3"):
            gsm.state.players[pid].update(height_cm=185, jumping=13, heading=13, offensive=10, discipline=13)
        _loose_ball(gsm, are, (48.6, 30.0), (6.0, 0.0), height=2.1, by="team_a_4")
        for tick in range(1, 4):
            record = are.resolve_tick(tick, [])
            fouls += [pid for pid in ("team_a_3", "team_b_3") if record.get(pid, {}).get("in_the_air")]
    return fouls


def test_who_climbs_over_another_in_the_air_may_be_whistled(build):
    behind, beside = _in_the_air(build, (50.8, 30.0)), _in_the_air(build, (50.0, 31.0))
    assert 10 < len(behind) < 120 and set(behind) == {"team_b_3"}, "the ball comes from in front: he goes up over the back of the other"
    assert len(beside) < 0.3 * len(behind), "side by side both may go for it"
    assert not _in_the_air(build, (50.8, 30.0), seeds=40, fouls_enabled=False)

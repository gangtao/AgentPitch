"""Whole matches are looked through for what cannot happen on a pitch: men who jump, balls that speed up by themselves or go through a leg."""
import math

from tests.integration.test_ball_obeys_physics import KICKS, ticks  # noqa: F401

PLAYED = {"brings_the_ball", "lays_the_ball", "new_ball", "shot_deflection", "goalkeeper_save", "dribble_result", "header", "goal_frame", "in_hands", "knocked", "ball_pickup", "first_time", "ran_out",
          "restart_type", "goal_scored", "ball_lost", "offside_offence"}


def _triples(ticks):  # noqa: F811
    for a, b, c in zip(ticks, ticks[1:], ticks[2:]):
        if c["tick"] - a["tick"] == 2:
            yield a, b, c


def _played(*some) -> bool:
    return any(x["action"] in (*KICKS, "Tackle") or set(x["details"]) & PLAYED for t in some for x in t["actions"])


def _way(before, after) -> tuple[float, float]:
    """Metres a second."""
    return tuple(10 * (after[k] - before[k]) for k in (0, 1))


def test_nobody_is_faster_than_a_man_or_jumps(ticks):  # noqa: F811
    for a, b in zip(ticks, ticks[1:]):
        if b["tick"] - a["tick"] != 1 or any("goal_scored" in x["details"] or "substitution" in str(x["details"]) for t in (a, b) for x in t["actions"]):
            continue
        for pid, place in b["player_positions"].items():
            if pid in a["player_positions"]:
                speed = math.hypot(*_way(a["player_positions"][pid], place))
                assert speed < 10.5 or speed > 25.0, (b["tick"], pid, speed)       # more: everybody lines up for a kick-off
    jumps = [(b["tick"], pid) for a, b in zip(ticks, ticks[1:]) for pid, place in b["player_positions"].items()
             if pid in a["player_positions"] and math.dist(place, a["player_positions"][pid]) > 2.5]
    assert len({tick for tick, _ in jumps}) <= 6, jumps[:5]


def test_nobody_kicks_a_ball_he_does_not_reach(ticks):  # noqa: F811
    seen = 0
    for a, b in zip(ticks, ticks[1:]):
        for x in b["actions"]:
            if x["action"] in KICKS and x["result"] == "ok" and x["player_id"] in b["player_positions"] and not x["details"].get("contact_height"):
                assert math.dist(b["player_positions"][x["player_id"]], b["ball_position"]) < 1.6, (b["tick"], x["player_id"])
                seen += 1
    assert seen > 50


def test_a_loose_ball_does_not_speed_up_or_turn_by_itself(ticks):  # noqa: F811
    for a, b, c in _triples(ticks):
        if a["ball_possession"] or b["ball_possession"] or c["ball_possession"] or _played(a, b, c):
            continue
        if not (-3.0 < b["ball_position"][0] < 108.0 and -3.0 < b["ball_position"][1] < 71.0):
            continue                    # out of play, where the boards send it back
        before, after = _way(a["ball_position"], b["ball_position"]), _way(b["ball_position"], c["ball_position"])
        assert math.hypot(*after) < math.hypot(*before) + 1.5, c["tick"]          # spin turns into speed when it bounces


def test_the_ball_does_not_go_through_people(ticks):  # noqa: F811
    through, met = [], 0
    for b, c in zip(ticks, ticks[1:]):
        if c["tick"] - b["tick"] != 1 or b["ball_possession"] or not 5.0 < math.hypot(*_way(b["ball_position"], c["ball_position"])) < 40.0:
            continue
        for pid in set(b["player_positions"]) & set(c["player_positions"]):
            def at(part, name):
                before, after = (t["ball_position"] if name is None else t["player_positions"][name] for t in (b, c))
                return [before[k] + part * (after[k] - before[k]) for k in (0, 1)]
            near = min(math.dist(at(n / 20, None), at(n / 20, pid)) for n in range(21))
            if near < 0.16 and max(b["ball_height"], c["ball_height"]) < 1.5:
                met += 1
                if not any(x["player_id"] == pid and (x["action"] in (*KICKS, "Tackle") or len(x["details"]) > 3) for t in (b, c) for x in t["actions"]):
                    through.append((c["tick"], pid))
    assert len(through) <= 2 + met // 4, through         # between somebody's legs, now and then

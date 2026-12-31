"""Law 5: the referee looks before he whistles, and lets play go on after a foul when the fouled team is better off that way.

Pure functions. They know what a referee sees: where everybody and the ball are and how they move,
who has the ball, who lies on the ground. They know no ratings and no plans.
"""

from __future__ import annotations

import math
from typing import Any

# How long he looks at a foul before he decides, compared with the usual 1.2 s. In 36 fouls of real matches the whistle came
# after 0.8 to 2.0 s, for a penalty after 2.0 s. Serious foul play he stops as soon as he can.
LOOKS = {"careless": 1.0, "reckless": 1.1, "excessive_force": 0.75}
LOOKS_IN_THE_AREA = 1.6
# Nobody whistles sooner than that, in seconds, whatever happens to the ball.
LEAST_LOOK = 0.8
# From this many times shorter to as many times longer than usual.
LOOK_SPREAD = 1.5
# Seconds from the foul until a man who was brought down is up again when play has stopped. When it goes on he hurries.
LIES = {"careless": 3.5, "reckless": 6.5, "excessive_force": 6.5}
# From the whistle until he takes the card out: he walks there first.
CARD_AFTER = 1.8
# He waits this long to see whether the advantage comes, then the foul is forgotten.
WAIT_SECONDS = 3.0
# A loose ball is as good as theirs when they are this much nearer to it (metres).
CLEARLY_NEARER = 1.5
# From his own half a man has to run at them at this speed (m/s) with nobody this near in front of him.
BREAKS_AWAY = 4.0
OPEN_GROUND = 8.0
# Nobody profits from being surrounded: more opponents than this within the distance, and it is a free kick.
CROWD, CROWD_RADIUS = 1, 3.0
# An attack that has gone back this far (metres) was none.
LOST_GROUND = 8.0


def _nearest(men: list[dict], ball: tuple[float, float]) -> float:
    return min((math.dist(p["position"], ball) for p in men), default=99.0)


def promises(players: dict[str, dict], ball: dict, team: str, offender: str, down: set[str], goal_x: float, width: float, rate: float) -> bool:
    """Is `team` better off if play goes on? `down` are the men on the ground, `goal_x` is the goal it attacks."""
    up = {pid: p for pid, p in players.items() if pid not in down}
    own = [p for p in up.values() if p["team"] == team]
    others = [p for pid, p in up.items() if p["team"] != team and pid != offender]
    spot, carrier = ball["position"], ball.get("carrier_id")
    if carrier is not None:
        if carrier not in up or up[carrier]["team"] != team or up[carrier].get("role") == "GK":
            return False
    elif _nearest(own, spot) + CLEARLY_NEARER > min(_nearest(others, spot), 12.0):
        return False
    if sum(math.dist(p["position"], spot) < CROWD_RADIUS for p in others) > CROWD:
        return False
    way = 1.0 if goal_x > width / 2.0 else -1.0
    if (spot[0] - width / 2.0) * way > 0.0:
        return True
    # In his own half: only when he is away already.
    vx = (up[carrier]["velocity"] if carrier is not None else ball.get("velocity") or (0.0, 0.0))[0] * rate
    ahead = [p for p in others if (p["position"][0] - spot[0]) * way > 0.0 and math.dist(p["position"], spot) < OPEN_GROUND]
    return vx * way > BREAKS_AWAY and not ahead


def verdict(waiting: dict[str, Any], tick: int, records: dict[str, dict], ball: dict, players: dict[str, dict], last_touch: str | None) -> str | None:
    """What became of it in this tick: "came", "called_back", or None while he still waits."""
    team = waiting["team"]
    if any(record.get("goal_scored") for record in records.values()):
        return "came"
    if waiting["hurt"] in ("minor", "major"):
        return "called_back"
    if any(record.get("action") == "Shoot" and str(pid).startswith(team) and record.get("result") in ("ok", "power_capped") for pid, record in records.items()):
        return "came"           # they have had their chance
    restart = records.get("system", {}).get("restart_type")
    if restart is not None:
        return "came" if records["system"].get("restart_team") == team and restart in ("corner_kick", "penalty_kick", "free_kick_foul") else "called_back"
    carrier = ball.get("carrier_id")
    if carrier is not None and players[carrier]["team"] != team:
        return "called_back"
    if tick < waiting["until"]:
        return None
    gained = (ball["position"][0] - waiting["spot"][0]) * waiting["way"]
    theirs = carrier is not None or last_touch == team
    return "came" if theirs and gained > -LOST_GROUND else "called_back"


def while_he_looks(waiting: dict[str, Any], records: dict[str, dict]) -> str | None:
    """Before he has decided. "came": they have scored in spite of the foul. "whistle": something happened that he does not wait for."""
    team = waiting["team"]
    if any(record.get("goal_scored") == team for record in records.values()):
        return "came"
    if waiting["hurt"] in ("minor", "major") or records.get("system", {}).get("restart_type") is not None:
        return "whistle"
    if any(record.get("action") == "Shoot" and not str(pid).startswith(team) and record.get("result") in ("ok", "power_capped") for pid, record in records.items()):
        return "whistle"
    return None

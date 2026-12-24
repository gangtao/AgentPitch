"""Shot-sharing guard for generated Python strategies (issue #92).

Lone-striker strategies funnel the attack through one player. Measured on the
published 4-2-3-1 sides, the cause is structural: the creators feed the centre
forward instead of shooting, and when he shoots they are about 10 units behind
him, so there is never anyone better placed.

The guard wraps an existing `decide()` and changes three decisions near goal:

1. a creator in a good shooting position shoots or drives instead of feeding
   the forward who already takes most of the shots,
2. the two nearest attackers run into the box alongside the carrier, onside,
3. a carrier about to shoot squares the ball to a better-placed team-mate, and
   gets more willing to do so once he holds more than his share of the shots.

Each player reads `history` every tick, so everyone knows the team's shot count.

`apply_guard()` patches a strategy file's source; `remove_guard()` restores it.
"""

from __future__ import annotations

import re

MARKER = "# ---- Shot-sharing guard (issue #92) ----"
_DECIDE_RE = re.compile(r"^def decide\(", re.MULTILINE)

# Runs inside RestrictedPython: no imports, no names starting with "_".
GUARD_SOURCE = '''

# ---- Shot-sharing guard (issue #92) ----
shot_count = {}   # player_id -> shots this match, for my team
shot_seen = [-1]  # last tick already counted


def decide(game_state, player_state, history):
    action = decide_unshared(game_state, player_state, history)
    for past in history:
        if past["tick"] > shot_seen[0]:
            shot_seen[0] = past["tick"]
            for a in past["actions"]:
                if a["action"] == "Shoot" and a["team"] == game_state["my_team"]:
                    shot_count[a["player_id"]] = shot_count.get(a["player_id"], 0) + 1
    ball = game_state["ball"]
    players = game_state["players"]
    me = game_state["my_player_id"]
    my_team = game_state["my_team"]
    carrier = ball.get("carrier_id")
    if (player_state.get("role") not in ("MID", "FWD") or carrier is None
            or carrier not in players or players[carrier]["team"] != my_team
            or game_state.get("restart_kicker") is not None):
        return action

    field = game_state["field"]
    pos = player_state["position"]
    opp = "team_b" if my_team == "team_a" else "team_a"
    goal_x = field[opp + "_goal_x"]
    goal_y = (field["goal_top"] + field["goal_bottom"]) / 2.0
    half_mouth = abs(field["goal_top"] - field["goal_bottom"]) / 2.0
    goal = (goal_x, goal_y)
    upfield = 1.0 if goal_x > field["width"] / 2.0 else -1.0

    def dist(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

    def run_to(target, speed):
        return Move(dx=target[0] - pos[0], dy=target[1] - pos[1], speed=speed)

    rivals = [p["position"] for p in players.values() if p["team"] == opp]

    def space(point):
        return min([dist(point, r) for r in rivals] + [99.0])

    def quality(point):
        # Close and central is good; a marker standing on you is bad.
        d = dist(point, goal)
        openness = abs(point[0] - goal_x) / max(d, 0.1)
        return openness * half_mouth / max(d, 4.0) * min(1.0, 0.35 + space(point) / 6.0)

    team_shots = sum(shot_count.values())

    def overused(pid):
        # More than 40% of the team's shots, once there are enough to judge.
        return team_shots >= 3 and shot_count.get(pid, 0) > 0.40 * team_shots

    # Law 11: never run or pass beyond the offside line.
    depths = sorted([abs(r[0] - goal_x) for r in rivals])
    second_last = depths[1] if len(depths) > 1 else 0.0
    ball_depth = abs(ball["position"][0] - goal_x)
    onside = min(second_last, ball_depth, field["width"] / 2.0)

    # ---- 2. Off the ball: two attackers join the carrier in the box. -------
    if carrier != me:
        if ball_depth > 34.0:
            return action
        support = sorted([(dist(p["position"], goal), pid) for pid, p in players.items()
                          if p["team"] == my_team and p["role"] in ("MID", "FWD")
                          and pid != carrier])[:2]
        runners = [pid for d, pid in support]
        if me not in runners:
            return action
        ys = sorted([(players[pid]["position"][1], pid) for pid in runners])
        side = -1.0 if ys[0][1] == me else 1.0
        depth = max(onside + 0.8, 9.0)
        spot = (goal_x - upfield * depth, goal_y + side * 6.5)
        if dist(pos, spot) < 1.0:
            return action
        return run_to(spot, 1.0)

    my_quality = quality(pos)
    my_distance = dist(pos, goal)
    central = abs(pos[1] - goal_y) < 13.0

    # ---- 1. On the ball, about to feed someone: is my own chance as good? --
    if isinstance(action, Pass) and central and player_state["cooldown_remaining"] <= 0:
        target = action.target_pos
        receiver = min([(dist(p["position"], target), pid) for pid, p in players.items()
                        if p["team"] == my_team and pid != me] + [(99.0, me)])[1]
        avoid = overused(receiver) and not overused(me)
        if (my_distance < (25.0 if avoid else 20.0) and space(pos) > 1.5
                and my_quality > (0.4 if avoid else 0.8) * quality(target)):
            return Shoot(angle=0.0, power=17)
        if (my_distance < (38.0 if avoid else 30.0) and space(pos) > (2.5 if avoid else 4.0)
                and dist(target, goal) < my_distance):
            return run_to(goal, 1.0)
        return action
    if not isinstance(action, Shoot):
        return action

    # ---- 3. About to shoot: square it if a team-mate is better placed. -----
    def lane_open(target):
        length = dist(pos, target)
        for r in rivals:
            along = ((r[0] - pos[0]) * (target[0] - pos[0])
                     + (r[1] - pos[1]) * (target[1] - pos[1])) / max(length * length, 0.01)
            if 0.1 < along < 0.95:
                foot = (pos[0] + along * (target[0] - pos[0]),
                        pos[1] + along * (target[1] - pos[1]))
                if dist(foot, r) < 1.4:
                    return False
        return True

    # Normally only a better chance is worth the extra pass. A player with more
    # than his share of the shots also gives up long shots to any open attacker,
    # who can carry the ball on while he makes the next run.
    hog = overused(me)
    long_shot = my_distance > 17.0
    needed = my_quality * (1.2 if not hog else 0.35 if long_shot else 0.75)
    reach = 42.0 if hog and long_shot else 24.0
    best = None
    for pid, p in players.items():
        spot = p["position"]
        if (pid == me or p["team"] != my_team or p["role"] not in ("MID", "FWD")
                or not 4.0 < dist(pos, spot) < 26.0 or dist(spot, goal) > reach
                or abs(spot[0] - goal_x) < onside - 0.1):
            continue
        if space(spot) > 2.0 and quality(spot) > needed and lane_open(spot):
            best, needed = spot, quality(spot)
    if best is None:
        return action
    return Pass(target_pos=best, power=int(max(9, min(15, 7 + dist(pos, best) / 3.0))))
'''


def has_guard(source: str) -> bool:
    return MARKER in source


def apply_guard(source: str) -> str:
    """Return `source` wrapped with the guard; unchanged if already wrapped.

    Raises:
        ValueError: if there is not exactly one top-level `def decide(`.
    """
    if has_guard(source):
        return source
    if len(_DECIDE_RE.findall(source)) != 1:
        raise ValueError("expected exactly one top-level 'def decide('")
    return _DECIDE_RE.sub("def decide_unshared(", source).rstrip() + "\n" + GUARD_SOURCE


def remove_guard(source: str) -> str:
    """Undo apply_guard()."""
    if not has_guard(source):
        return source
    original = source[:source.index(MARKER)].rstrip() + "\n"
    return original.replace("def decide_unshared(", "def decide(", 1)


def detect_concentration(stats: dict, *, min_shots: int = 8,
                         max_share: float = 0.60) -> list[dict]:
    """Flag teams that took more than `max_share` of their shots via one player.

    Args:
        stats: result of compute_match_stats().
        min_shots: teams with fewer shots are skipped — the share is noise.

    Returns:
        ``{"slot", "name", "player", "player_shots", "team_shots"}`` per team.
    """
    flags = []
    for slot in ("team_a", "team_b"):
        team_shots = (stats["teams"].get(slot) or {}).get("shots", 0)
        squad = [(p.get("shots", 0), pid, p) for pid, p in stats["players"].items()
                 if p.get("team") == slot]
        if team_shots < min_shots or not squad:
            continue
        shots, pid, player = max(squad, key=lambda item: (item[0], item[1]))
        if shots > max_share * team_shots:
            flags.append({"slot": slot, "name": stats["teams"][slot].get("name", slot),
                          "player": player.get("name") or pid,
                          "player_shots": shots, "team_shots": team_shots})
    return flags

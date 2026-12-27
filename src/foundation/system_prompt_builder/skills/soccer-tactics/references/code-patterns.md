# Code patterns

Contents: Coordinates and helpers / Complete example / Adapting it / Mistakes that make tactics disappear

## Coordinates and helpers

Work in `adv` and `lat` and convert only when an action is returned. Read the goal positions on every call; they swap at half-time.

- Phase: remember in a module-level list which team had the ball last, so that a pass in flight still counts as attack.
- `line`: second-highest `adv` among the opponents, at least 0.5 and at least the ball's `adv`.
- Pressing rank: number of team-mates (without the keeper) nearer to the ball carrier than you.
- Passing line: distance of every opponent from the segment between passer and receiver, a little less for opponents further away, because they have time to reach it.

## Complete example

Runs in the sandbox with any roster size. `ROLES` holds the tactics, `PLAN` gives each slot a role; the rest is the same for every team.

```python
# role: (attack: offset to ball, min, max, |lat|), (block: adv at ball 0, adv at ball 1, |lat|), traits
ROLES = {
    "covering_cb": ((-0.28, 0.12, 0.50, 0.28), (0.07, 0.36, 0.26), ""),
    "ball_cb": ((-0.23, 0.14, 0.55, 0.34), (0.08, 0.38, 0.28), ""),
    "libero": ((-0.32, 0.08, 0.50, 0.0), (0.04, 0.28, 0.0), "sweep"),
    "man_marker": ((-0.26, 0.12, 0.50, 0.35), (0.08, 0.38, 0.32), "tight"),
    "full_back": ((-0.08, 0.18, 0.66, 0.80), (0.08, 0.40, 0.55), ""),
    "attacking_fb": ((0.04, 0.20, 0.84, 0.95), (0.08, 0.40, 0.55), "overlap"),
    "inverted_fb": ((-0.12, 0.18, 0.66, 0.26), (0.08, 0.40, 0.55), ""),
    "wing_back": ((0.05, 0.20, 0.86, 0.95), (0.08, 0.38, 0.75), "overlap"),
    "anchor": ((-0.15, 0.22, 0.65, 0.12), (0.14, 0.50, 0.15), "hold"),
    "playmaker": ((-0.13, 0.22, 0.70, 0.25), (0.15, 0.50, 0.22), "hold"),
    "box_to_box": ((0.03, 0.26, 0.86, 0.28), (0.16, 0.55, 0.25), "late"),
    "mezzala": ((0.09, 0.28, 0.88, 0.48), (0.16, 0.56, 0.36), "late"),
    "number_10": ((0.10, 0.36, 0.86, 0.15), (0.24, 0.64, 0.10), "between"),
    "shadow_striker": ((0.12, 0.40, 0.90, 0.15), (0.26, 0.66, 0.12), "late behind"),
    "wide_all_round": ((0.02, 0.22, 0.86, 0.70), (0.14, 0.55, 0.45), "behind"),
    "winger": ((0.16, 0.42, 0.92, 0.92), (0.18, 0.60, 0.65), "behind"),
    "inside_forward": ((0.16, 0.42, 0.92, 0.55), (0.18, 0.60, 0.62), "behind"),
    "advanced_forward": ((0.30, 0.50, 0.95, 0.10), (0.45, 0.68, 0.08), "behind top"),
    "target_man": ((0.28, 0.50, 0.93, 0.08), (0.42, 0.62, 0.06), "top"),
    "false_nine": ((0.10, 0.45, 0.88, 0.08), (0.42, 0.64, 0.05), "between late"),
}
# by position group and size, from left to right like the squad: (role, side); -1 = left
PLAN = {
    ("DEF", 1): [("covering_cb", 0)],
    ("DEF", 2): [("ball_cb", -1), ("covering_cb", 1)],
    ("DEF", 3): [("ball_cb", -1), ("covering_cb", 0), ("ball_cb", 1)],
    ("DEF", 4): [("attacking_fb", -1), ("ball_cb", -1), ("covering_cb", 1), ("full_back", 1)],
    ("DEF", 5): [("wing_back", -1), ("man_marker", -1), ("libero", 0), ("man_marker", 1), ("wing_back", 1)],
    ("MID", 1): [("box_to_box", 0)],
    ("MID", 2): [("anchor", -1), ("box_to_box", 1)],
    ("MID", 3): [("mezzala", -1), ("anchor", 0), ("box_to_box", 1)],
    ("MID", 4): [("winger", -1), ("playmaker", -1), ("box_to_box", 1), ("winger", 1)],
    ("MID", 5): [("inside_forward", -1), ("playmaker", -1), ("number_10", 0), ("anchor", 1), ("winger", 1)],
    ("FWD", 1): [("advanced_forward", 0)],
    ("FWD", 2): [("target_man", -1), ("advanced_forward", 1)],
    ("FWD", 3): [("inside_forward", -1), ("advanced_forward", 0), ("winger", 1)],
}
# small teams (7 or fewer) need width from everybody
SMALL = {
    ("DEF", 2): [("full_back", -1), ("covering_cb", 1)],
    ("MID", 2): [("wide_all_round", -1), ("wide_all_round", 1)],
    ("MID", 3): [("wide_all_round", -1), ("anchor", 0), ("wide_all_round", 1)],
    ("FWD", 2): [("inside_forward", -1), ("advanced_forward", 0)],
}
# team settings, see styles.md
STYLE = {"press": 0.70, "line": 0.03, "keep": 0.03, "direct": 0.05, "width": 1.0, "shoot": 0.045, "mark": 2.0}
LAST = [None]


def decide(game_state, player_state, history):
    f, ball, everyone = game_state["field"], game_state["ball"], game_state["players"]
    W, H, team, me = f["width"], f["height"], game_state["my_team"], game_state["my_player_id"]
    foe = "team_b" if team == "team_a" else "team_a"
    own_x, opp_x = f[team + "_goal_x"], f[foe + "_goal_x"]
    d = 1.0 if opp_x > own_x else -1.0
    mid, goal_y = H / 2.0, (f["goal_top"] + f["goal_bottom"]) / 2.0
    pos, bp, cid = player_state["position"], ball["position"], ball["carrier_id"]
    ready = player_state["cooldown_remaining"] <= 0

    def adv(p):
        return (p[0] - own_x) * d / W

    def lat(p):
        return (p[1] - mid) * d / mid

    def at(a, side):
        return (own_x + d * W * max(0.01, min(0.985, a)), mid + d * mid * max(-0.96, min(0.96, side)))

    def dist(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

    mates = {q: p for q, p in everyone.items() if p["team"] == team and q != me}
    foes = [p for p in everyone.values() if p["team"] == foe]

    def space(p):
        return min([dist(p, o["position"]) for o in foes] or [50.0])

    def go(t, speed):
        dx, dy = t[0] - pos[0], t[1] - pos[1]
        away = (dx * dx + dy * dy) ** 0.5
        if away < 0.6:
            return Hold()
        return Move(dx=dx / away, dy=dy / away, speed=max(0.2, min(speed, away / 4.0)))

    # ---- phase and offside line
    if cid in everyone:
        LAST[0] = everyone[cid]["team"]
    kicker = game_state["restart_kicker"]
    if kicker in everyone:
        LAST[0] = everyone[kicker]["team"]
    attack = LAST[0] == team
    b = adv(bp)
    depth = sorted([adv(o["position"]) for o in foes], reverse=True)
    line = max(0.5, b, depth[1] if len(depth) > 1 else 0.9)

    # ---- my slot: stable order by the number in the id, within my position group
    group = sorted([q for q, p in everyone.items() if p["team"] == team and p["role"] == player_state["role"]],
                   key=lambda q: int(q.split("_")[-1]))
    key = (player_state["role"], len(group))
    plan = PLAN.get(key, [("box_to_box", 1), ("box_to_box", -1)])
    if len(mates) < 7:
        plan = SMALL.get(key, plan)
    name, side = plan[group.index(me) % len(plan)]
    (off, lo, hi, a_lat), (b0, b1, b_lat), traits = ROLES[name]

    # ---- value of a place, chance of a pass
    def chance_of_goal(p):
        dx, dy = abs(opp_x - p[0]), abs(p[1] - goal_y)
        r = (dx * dx + dy * dy) ** 0.5 + 0.1
        return 0.8 * 2.718 ** (-0.14 * r) * dx / r

    def value(p):
        return 0.01 + 0.10 * adv(p) ** 3 + 0.8 * chance_of_goal(p)

    def lane(a, c):
        length = dist(a, c) + 0.01
        ux, uy, free = (c[0] - a[0]) / length, (c[1] - a[1]) / length, 9.0
        for o in foes:
            ox, oy = o["position"][0] - a[0], o["position"][1] - a[1]
            along = ox * ux + oy * uy
            if 1.0 < along < length + 1.5:
                free = min(free, abs(ox * uy - oy * ux) - 0.2 * along)
        return free

    def best_pass():
        best, score = None, -9.0
        for q, p in mates.items():
            t = p["position"]
            length, a = dist(pos, t), adv(t)
            if length < 4 or length > 50 or (a > line + 0.03 and a > b):
                continue
            # play it to where he will be when it arrives
            ticks = 3.5 + 0.55 * length
            to = (t[0] + p["velocity"][0] * ticks, t[1] + p["velocity"][1] * ticks)
            to = (max(1.0, min(W - 1.0, to[0])), max(1.0, min(H - 1.0, to[1])))
            if min([dist(to, k["position"]) for k in foes if k["role"] == "GK"] or [99.0]) < dist(to, t) + 3.0:
                to = t      # the keeper would get there first
            ground = 1.0 / (1.0 + 2.718 ** (-1.4 - 0.17 * lane(pos, to) + 0.06 * length - 0.08 * min(12.0, space(to))))
            high = 0.35 + 0.02 * min(12.0, space(to)) if length > 15 else 0.0
            prob, loft = (ground, None) if ground >= high else (high, 28.0)
            loss = (0.01 + 0.09 * (1.0 - adv(to)) ** 2) * (0.6 + 10.0 * STYLE["keep"])
            s = prob * (value(to) + STYLE["keep"] + STYLE["direct"] * max(0.0, adv(to) - adv(pos))) - (1.0 - prob) * loss
            if s > score:
                best, score = (to, length, loft, prob), s
        return best, score

    def play(o):
        pace = (player_state["velocity"][0] ** 2 + player_state["velocity"][1] ** 2) ** 0.5
        if pace > 0.25 and o[1] > 10 and space(pos) > 2.0 and kicker != me:
            return Hold()      # stop first: a long pass on the run goes astray
        return Pass(target_pos=o[0], power=18 if o[2] else max(9.0, min(18.0, 8.0 + 0.45 * o[1])), loft=o[2])

    # ---- 1. restarts
    if kicker == me and player_state["has_ball"]:
        o, _ = best_pass()
        return play(o) if ready and o else Clear(angle=0.0, power=16) if ready else Hold()

    # ---- goalkeeper: on the line from the ball to the middle of the goal
    if player_state["role"] == "GK":
        if player_state["has_ball"]:
            o, _ = best_pass()
            if not ready:
                return Hold()
            return play(o) if o and o[3] > 0.8 else Clear(angle=20.0 if lat(pos) > 0 else -20.0, power=20)
        away = max(1.0, abs(bp[0] - own_x))
        out = min(4.0, 0.3 * away) if b < 0.3 else 3.0 + 14.0 * (b - 0.3)
        if cid is None and b < 0.16 and dist(pos, bp) < space(bp) - 1.0:
            return go(bp, 1.0)
        aside = max(-2.6, min(2.6, (bp[1] - goal_y) * min(1.0, out / away)))
        if b < 0.2 and abs(bp[1] - goal_y) > 16:
            out, aside = 2.0, 0.3 * aside   # a cross is coming: near the middle, ready to come out
        return go((own_x + d * out, goal_y + aside), 1.0 if b < 0.35 else 0.6)

    # ---- 2. on the ball: shoot, pass, dribble or clear
    if player_state["has_ball"]:
        here, press = chance_of_goal(pos), space(pos)
        if not ready:
            return go(at(adv(pos) + 0.04, lat(pos)), 0.4) if press > 5 else Hold()
        o, s = best_pass()
        inside = abs(opp_x - pos[0]) < 16.5 and abs(pos[1] - goal_y) < 20
        if here > (STYLE["shoot"] if inside else 1.7 * STYLE["shoot"]) and here > 0.45 * s:
            keeper = [k["position"][1] for k in foes if k["role"] == "GK"] or [goal_y]
            aim = 2.4 if (keeper[0] < goal_y) == (d > 0) else -2.4
            return Shoot(angle=max(-18.0, min(18.0, 57.3 * aim / max(6.0, abs(opp_x - pos[0])))), power=17, height=0.8)
        ahead = min([dist(at(adv(pos) + 0.06, lat(pos)), x["position"]) for x in foes] or [50.0])
        beat = min(0.95, 0.55 + 0.08 * ahead)
        turn_in = 0.55 if adv(pos) > 0.9 else 0.95
        step = at(adv(pos) + 0.06, lat(pos) * turn_in)
        carry = beat * (value(step) + 0.85 * STYLE["keep"]) - (1.0 - beat) * (0.01 + 0.12 * (1.0 - adv(pos)) ** 2)
        if adv(pos) < 0.3 and press < 3.5 and (o is None or o[3] < 0.7):
            return Clear(angle=50.0 if lat(pos) > 0 else -50.0, power=18)
        if o and s > carry:
            return play(o)
        return go(step, 1.0 if ahead > 8 else 0.6)

    # ---- 3. loose ball: the two nearest go, to where it will be
    if cid is None and kicker is None:
        def meet(p):
            """(ticks, spot): the first point of the ball's path this player reaches in time."""
            pace, ticks, spot = 0.045 * p["speed"], 0, bp
            for x, y, height in game_state["ball"]["path"]:
                spot = (x, y)
                if height < 2.2 and dist(p["position"], spot) <= 0.8 + pace * max(0, ticks - 2):
                    return ticks, spot
                ticks += 2
            return ticks + dist(p["position"], spot) / pace, spot
        ticks, spot = meet(player_state)
        sooner = sum([1 for p in mates.values() if p["role"] != "GK" and meet(p)[0] < ticks])
        if sooner == 0 or (sooner == 1 and dist(pos, spot) < 10):
            return go(spot, 1.0)

    # ---- 4. defence
    if not attack:
        base = b0 + (b1 - b0) * b + (STYLE["line"] if player_state["role"] == "DEF" else STYLE["line"] / 2.0)
        home = at(base, side * b_lat * 0.95 + 0.45 * lat(bp))
        if cid in everyone and everyone[cid]["team"] == foe:
            c = everyone[cid]["position"]
            rank = sum([1 for p in mates.values() if p["role"] != "GK" and dist(p["position"], c) < dist(pos, c)])
            if adv(c) < STYLE["press"] or adv(c) < 0.35:
                if rank == 0 and "sweep" not in traits:
                    goal_side = adv(pos) <= adv(c) + 0.01
                    if ready and dist(pos, c) < 1.5 and goal_side and player_state["yellow_cards"] == 0:
                        return Tackle(target_player_id=cid)
                    return go((c[0] - d * 1.0, c[1] + 0.06 * (goal_y - c[1])), 1.0 if dist(pos, c) > 3 else 0.7)
                if rank == 1 and "sweep" not in traits:
                    return go((c[0] - d * 4.0, c[1] + 0.2 * (goal_y - c[1])), 0.8)
            # mark the most dangerous free man near my place, goal-side
            if "sweep" not in traits and player_state["role"] != "FWD":
                near = [o["position"] for o in foes if o["role"] != "GK" and dist(o["position"], home) < (12 if "tight" in traits else 8)]
                near = [t for t in near if sum([1 for p in mates.values() if p["role"] != "GK" and dist(p["position"], t) < dist(pos, t)]) == 0]
                if near:
                    t = sorted(near, key=lambda t: adv(t))[0]
                    gap = 1.3 if "tight" in traits else STYLE["mark"]
                    home = (t[0] - d * gap, t[1] + 0.08 * (goal_y - t[1]))
        behind = adv(pos) > base + 0.10
        return go(home, 1.0 if behind and player_state["sprint_energy"] > 15 else 0.6)

    # ---- 5. attack: place of the role, then its run, then a free passing line
    a = max(lo, min(hi, b + off))
    if "top" in traits:
        a = line - 0.003
    if "between" in traits and b > 0.4:
        a = max(a, min(hi, line - 0.12))
    a = min(a, line - 0.003) if a > b else a
    y = (side * a_lat if side else a_lat * (1 if lat(bp) > 0 else -1)) * STYLE["width"]
    if "hold" not in traits and a_lat < 0.6:
        y += 0.15 * lat(bp)
    mine = cid in mates
    free_carrier = mine and space(mates[cid]["position"]) > 3.0
    beat_now = (game_state["tick"] + 17 * int(me.split("_")[-1])) % 60
    if "behind" in traits and free_carrier and 0.3 < b < 0.8 and beat_now < 20 and player_state["sprint_energy"] > 25:
        return go(at(line + 0.06, y * 0.75), 1.0)
    if "overlap" in traits and mine and b > 0.45 and side * lat(bp) > 0.4 and beat_now < 35:
        return go(at(min(b + 0.14, line - 0.005), side * 0.95), 1.0)
    if b > 0.8 and abs(lat(bp)) > 0.4:
        # the ball is wide near the goal line: fill the box and its edge
        far = -1.0 if lat(bp) > 0 else 1.0
        if "top" in traits:
            return go(at(min(line, 0.94), 0.05 * -far), 1.0)
        if "late" in traits or "between" in traits:
            return go(at(0.86, 0.12 * far), 0.9)
        if "behind" in traits and side * far > 0:
            return go(at(min(line, 0.93), 0.22 * far), 1.0)
    place = at(a, y)
    best, score = place, -9.0
    for step in ((0.0, 0.0), (0.0, 4.5), (0.0, -4.5), (-4.0, 0.0)):
        t = (place[0] + d * step[0], max(1.5, min(H - 1.5, place[1] + step[1])))
        s = min(8.0, space(t)) + 0.7 * min(4.0, lane(bp, t)) - 0.25 * (abs(step[0]) + abs(step[1]))
        if s > score:
            best, score = t, s
    return go(best, 0.95 if dist(pos, best) > 15 else 0.55)
```

## Adapting it

- Another formation: change `PLAN`. Another style: change `STYLE` with the table in styles.md.
- A role that is missing: copy the nearest one, take its numbers from roles.md, and add a trait only if it moves differently from everybody else.
- One opponent marked by one man: pick his id once, store it in a module-level dict by your own id, and use his position as `home` in the defence part.
- Different roles with and without the ball: the two tuples of a role are independent, combine them freely.
- Match management: change `STYLE` values from `ticks_remaining` and `score` at the top of `decide()`.
- JavaScript and Rust: the same order of decisions and tables; keep the memory in a module-level variable or static.

## Mistakes that make tactics disappear

- The rule "if the ball is loose or an opponent has it, run to the ball" without a rank: everybody chases.
- A role position that is used only when nothing else applies, and something else always applies.
- Positions fixed in x and y, not relative to the ball and the attacking direction: wrong after half-time.
- All players at full speed all the time: empty `sprint_energy` when the counter comes.
- Runs behind the defence that start before the passer can play: offside.
- Passing only to the most advanced player: predictable, and 80% of the shots by one man.

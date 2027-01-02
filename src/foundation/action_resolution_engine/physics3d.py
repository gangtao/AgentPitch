"""3D play: connects the physics engine to the Action Resolution Engine (#129).

The ARE hands movement, kicks and the loose ball to `Physics3D`. Game state keeps
2-tuples in units per tick, with height and spin beside them; this module
converts to metres and seconds for `src.core.physics`.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

from src.core.physics import contact, dribble, duel, kicks, players as body, reach as limbs
from src.core.physics.ball import (
    BALL_RADIUS,
    FINE_STEP,
    GOAL_HEIGHT,
    ROLLING_DECELERATION,
    RESTITUTION,
    STEP,
    BallState,
    Pitch,
    Surface,
    collide_with_frame,
    near_frame,
    step,
)
from src.foundation.action import Clear, Pass, Shoot
from src.foundation.action_resolution_engine import set_pieces
from src.foundation.simulation_utils import hash_01

POWER_TO_SPEED = 1.75            # m/s per power point: 20 → 35 m/s
MAX_CURVE_SPIN = 60.0            # rad/s at curve = ±1 (about 10 turns per second)

# How high players play the ball (m, lowest point of the ball).
# Reach in the air comes from the player's height and jump (issue #131).
CHEST_SHARE = 0.72               # of body height; above it, use your head
# Where a contest in the air is measured from (m): nearer to the ball is better. How far a head gets says reach.py.
AERIAL_RANGE = 0.6
CLIMB_RANGE = 1.1                 # so close he is on the other's back
# Reach to spare (m) at which a player heads the ball at full strength.
COMFORTABLE_MARGIN = 0.5

# Passes: when the engine picks a chip by itself.
AUTO_LOFT_DISTANCE = 35.0
AUTO_LOFT_MIN_DISTANCE = 14.0
BLOCKED_LANE = 0.8

# A pass aimed this close to a team-mate is meant for him.
RECEIVER_RADIUS = 3.0

# Path of a loose ball that strategies are given: one point every so many ticks, for so many seconds.
PATH_TICKS = 2
PATH_SECONDS = 5.0

# Metres from the goal: who runs at it with the ball has it close to his foot from there on.
SHOOTS = 20.0
# How long a dribbled-past defender needs to get back into the duel.
BEATEN_SECONDS = 1.0
# How a defender stands up to a dribbler depends on how much of his own run he would have to undo to stay with
# him: at this speed (m/s) the ratings alone count, and every further m/s costs him this share.
FOOTING_EVEN = 1.8
FOOTING_PER_MS = 0.1
# How much stronger a carrier is in the duel when he keeps his body between the defender and the ball.
SHIELD = 1.7

# A hard hit (issue #329). A stumble costs a player this many seconds and most of his push; one who goes down
# slides and gets up again. A stumbling man is worth this much in a duel.
STUMBLE_SECONDS = 0.6
STUMBLE_PUSH = 0.4
STUMBLE_DUEL = 0.6
FALL_SECONDS = 1.5
# A keeper dives for a ball this far beside him (m), and lies on the ground for this long.
DIVE_DISTANCE = 1.2
DIVE_SECONDS = 1.8
# How far the body of a man in the way spoils a jump for the ball behind him, against his equal.
BOXED_OUT = 0.45

THROW_HEIGHT = 2.0
THROW_MAX_SPEED = 17.0
THROW_ANGLE = 15.0
CLEAR_ANGLE = 36.0

# Shots.
DEFAULT_SHOT_HEIGHT = 0.9
SHOT_TRAP_SHARE = 0.2            # stopping a shot dead is much rarer than blocking it
SHOT_HEIGHT_SPREAD = 0.25        # rad at zero skill, before the spread exponent

# Goalkeeper: how soon he moves, and how fast he gets how far: his arms and his dive are in src/core/physics/reach.py.
KEEPER_REACTION = 0.22          # from the kick to his first movement, for an ordinary one: he sees it coming. A point of his rating is worth this much:
KEEPER_QUICKER = 0.006
KEEPER_DIVE_TAKES = 0.70         # seconds until he is stretched out in the air, and what a point of rating takes off that
KEEPER_SPRING = 0.012
KEEPER_ORDINARY = 14.0
# Who still runs when the ball is struck has to stop first, and to turn round if he is going the wrong way (s for every m/s).
KEEPER_NOT_SET = 0.02
KEEPER_WRONG_FOOTED = 0.05
# One who has come out this near (m) to the shooter and stands has made himself big: arms and legs are out before the kick.
KEEPER_SPREADS = 9.0
# Share of the help for short matches that is taken off the keeper, as a power; none of it for a ball that comes at his body.
KEEPER_GIVES = 0.4
# In his box he takes the ball off a man's feet with his hands: they reach so much further than a foot (m).
KEEPER_HANDS = 0.5
# A high ball in a crowd he punches away: from so near (m) others are in his way.
PUNCH_ROOM = 1.4
KEEPER_FULL_VIEW = 0.25          # seconds after his reaction in which pace still surprises him
KEEPER_FULL_STRETCH = 3.0        # nobody gets further than this (m)
KEEPER_SURE = 0.6                # so much (m) to spare and he has both hands behind it; at his fingertips it is luck

HEADER_SHOT_RANGE = 13.0
HEADER_HELPED = 0.15             # share of the help that a shot with the foot gets in a short match
# How much further a header goes astray with an opponent at his shoulder, or at the very limit of his reach.
HEADER_PRESSED = 0.3
# A man beside or in front of the shooter: with his leg on the way to the ball there is no time for a full swing, and with his body
# against him no balance for it. In 20 real matches a shot from inside 18 m with somebody within 1.5 m went in about two thirds as often as
# one from the same distance with more room; from behind he can only lean on him.
HARRIED, HARRIED_FROM, HARRIED_FULLY = 1.4, 2.6, 0.9      # how much his error grows, and from which distance (m) to which
LEANS, BODY_TO_BODY = 0.4, 1.1
HEADER_STRETCHED = 0.3
HEADER_ROOM = 2.0                # metres: from here on an opponent does not disturb him
READY_SECONDS = 0.25

# Seconds a player reacts sooner per point of anticipation above his skill.
ANTICIPATION = 0.04
# A moment of genius: a kick or a trick nobody expects. Chance per kick and point
# of flair above ordinary, and the seconds by which opponents react later.
FLAIR_ORDINARY = 10
FLAIR_CHANCE = 0.02
FLAIR_SURPRISE = 0.3
FLAIR_DUEL = 1.3

# Defending. Players stretch further to block a shot than to control a ball.
BLOCK_RANGE = 1.5
# ... if there is time: what his body covers (m), how long before the kick he
# sees it coming (s), and how fast a leg is stretched out (m/s).
BODY_WIDTH = 0.4
SHIN = 0.16                 # so near to the middle of him a ball on the ground hits a leg
SEES_IT_COMING = 0.1
LUNGE_SPEED = 4.0
# In front of his own goal, with an opponent this close, a defender puts the
# ball out of play rather than trying to control it.
DANGER_DEPTH = 16.0
DANGER_RADIUS = 4.0
# Elsewhere a header is a duel only with an opponent this close.
HEADER_DUEL_RADIUS = 2.5
# ... and there he has the better place in the air: goal-side, facing the ball.
AERIAL_DEFENCE = 1.25
FALLS_ON_IT = 0.4           # seconds he needs to get down to a ball beside him
# Beyond the lines (m): the advertising boards, the depth of the net, and how
# far a ball over the boards can fly before it is out of sight.
BOARD_HEIGHT = 1.0          # metres: a higher ball flies over them
BOARDS = 4.0
NET_DEPTH = 1.9
STANDS = 9.0

# A tackle or a blocked pass this close to a line often sends the ball over it.
CROSS_DEPTH = 20.0               # a cross comes from this close to the goal line ...
CROSS_WIDE = 11.0                # ... and at least this far from the middle
CROSS_BLOCK_EFFORT = 0.85        # share of his ability a defender has ready for it
CROSS_BEHIND = 0.3               # share of blocked crosses that go straight behind
LINE_ZONE = 14.0
POKED_OUT = 0.8                  # share of balls won right at a sideline that the winner cannot keep in


class Physics3D:
    """Movement, kicks and ball flight for one match."""

    def __init__(self, are: Any) -> None:
        self.are = are
        # Tick and place of the last touch; the keeper's reaction starts there.
        self._touch_tick = 0
        self.now = 0
        self._played_tick = -10**9       # the same, but never before the first touch
        self._save_tried = False
        self._is_shot = False
        # How the penalty in flight ends: "goal", "saved" or "missed".
        self._penalty: str | None = None
        # The last touch was a block or a parry, not a pass.
        self._ricochet = False
        # Team-mate the ball was played to, until somebody touches it.
        self._receiver: str | None = None
        # Seconds by which the last kick took the opponents by surprise.
        self._surprise = 0.0
        # (carrier, defender) → tick at which the defender was beaten.
        self._beaten: dict[tuple[str, str], int] = {}
        # Players who have lost their footing: id → [ticks left, is he on the ground].
        self._shaken: dict[str, list] = {}
        # Opponents whose contact in this tick cost one of them his footing.
        self.hits: list[dict] = []
        self.climbs: list[tuple[str, str, float]] = []      # contests in the air: who came from behind, over whom, how much in his way
        # The ball of the man who has it at his feet, see src/core/physics/dribble.py.
        self._feet: dribble.Feet | None = None
        self._height = 0.0
        # The keepers in the moment of the last touch: when that was, and {id: (velocity in m/s, metres to the ball)}.
        self._keepers: tuple[int, dict] = (-1, {})
        self._wants: tuple[float, float] | None = None      # the speed (m/s) at which he wants to run
        self._next: tuple = (None, None)                    # where it will be after this tick, and of which moment that was asked
        # The ball after it has left the pitch, until play restarts.
        self._dead: BallState | None = None
        self._dead_in_net = False
        self._dead_left: float | None = None       # seconds of this tick it has still to go after it crossed the line

    # ── helpers ──────────────────────────────────────────────────────

    @property
    def gsm(self) -> Any:
        return self.are.gsm

    @property
    def _dt(self) -> float:
        return 1.0 / self.gsm.state.tick_rate

    def _draw(self, tick: int, *key: Any) -> float:
        return hash_01(self.gsm.seed, tick, *key)

    def _pitch(self) -> Pitch:
        f = self.gsm.state.field
        return Pitch(f["width"], f["height"], f["goal_bottom"], f["goal_top"],
                     f.get("crossbar_height", GOAL_HEIGHT))

    @property
    def _surface(self) -> Surface:
        return Surface(self.are._sim_float("ball_bounce", RESTITUTION),
                       self.are._sim_float("ball_rolling_resistance", ROLLING_DECELERATION))

    @staticmethod
    def _chest(player: dict) -> float:
        return CHEST_SHARE * player["height_cm"] / 100.0

    def _reach(self, player: dict) -> float:
        """Highest ball the player can play."""
        if player["role"] == "GK":
            return body.hand_reach(player["height_cm"], player["jumping"])
        if not self.are._sim_flag("headers_enabled"):
            return self._chest(player)
        return body.head_reach(player["height_cm"], player["jumping"])

    def _opponent_goal_x(self, team: str) -> float:
        return self.gsm.state.field["team_b_goal_x" if team == "team_a" else "team_a_goal_x"]

    def _load_ball(self) -> BallState:
        b = self.gsm.state.ball
        per_second = 1.0 / self._dt
        return BallState(b["position"][0], b["position"][1], b["height"],
                         b["velocity"][0] * per_second, b["velocity"][1] * per_second,
                         b["vertical_velocity"] * per_second, *b["spin"])

    def _store_ball(self, ball: BallState) -> None:
        dt = self._dt
        self.gsm.update_ball_position((ball.x, ball.y))
        self.gsm.update_ball_velocity((ball.vx * dt, ball.vy * dt), height=ball.z,
                                      vertical_velocity=ball.vz * dt,
                                      spin=(ball.wx, ball.wy, ball.wz))

    def _touched(self, tick: int) -> None:
        self._touch_tick = self._played_tick = tick
        self._save_tried = False
        self._is_shot = False
        self._ricochet = False
        self._receiver = None
        self._penalty = None
        self._surprise = 0.0

    # ── player movement ──────────────────────────────────────────────

    def move_players(self, displacements: dict[str, tuple[float, float]],
                     coasting: set[str], snap: dict, min_separation: float,
                     settling: frozenset | set = frozenset()) -> dict:
        """Move everyone for one tick and return their new positions.

        `displacements` is where each player wants to be after this tick;
        `coasting` players keep their momentum and `settling` players take the
        pace off, because they are about to play the ball.
        """
        dt = self._dt
        state = self.gsm.state
        carrier = state.ball["carrier_id"]
        bodies: dict[str, body.Body] = {}
        sprint_seconds = self.are._sim_float("sprint_seconds", 9.0)
        for pid, p in snap["players"].items():
            vx, vy = p["velocity"][0] / dt, p["velocity"][1] / dt
            if pid in settling:
                wanted = (0.4 * vx, 0.4 * vy)
            elif pid in coasting:
                wanted = (vx, vy)
            else:
                dx, dy = displacements.get(pid, (0.0, 0.0))
                wanted = (dx / dt, dy / dt)
            push = body.acceleration_for(p["speed"]) * self.are._injury_factor(p)
            fit = p.get("current_health", 100.0) / self.are._health_max()
            top = body.top_speed(p["speed"]) * (1.0 - body.TIRED_LEGS * (1.0 - fit))
            if sprint_seconds > 0.0 and pid not in coasting:
                wanted = body.stays_near((p["position"], (vx, vy)), wanted, state.field_width, state.field_height)
                limit = top * body.sprint_speed_share(state.players[pid].get("sprint_energy", 100.0))
                pace = math.hypot(*wanted)
                if pace > limit:
                    wanted = (wanted[0] * limit / pace, wanted[1] * limit / pace)
            if pid == carrier and p["role"] != "GK":
                share = 1.0 - self.are._sim_float("carry_slowdown", 1.0) * (
                    1.0 - body.carrying_share(body.technique(p)))
                limit = with_ball = share * top
                pace = math.hypot(*wanted)
                if pid not in coasting and pace > limit:
                    wanted = (wanted[0] * limit / pace, wanted[1] * limit / pace)
                push *= share
            # Nobody starts a walk or a jog as hard as a sprint.
            if pid != carrier and pid not in coasting:
                push *= min(1.0, 0.35 + 0.65 * math.hypot(*wanted) / 5.5)
            if pid == carrier:
                self._wants = wanted
                if p["role"] != "GK" and self._feet is not None and self._feet.man == pid and not state.ball.get("in_hands"):
                    wanted = dribble.after_it(state.ball["position"], self._feet, p["position"], (vx, vy), wanted)
                    pace = math.hypot(*wanted)
                    # Without the ball at his foot he runs as fast as he can: that is what a long touch is for.
                    most = with_ball + (top - with_ball) * max(0.0, min(1.0, math.dist(state.ball["position"], p["position"]) - 0.7))
                    if pace > most:
                        wanted = (wanted[0] * most / pace, wanted[1] * most / pace)
            shaken = self._shaken.get(pid)
            down = shaken is not None and shaken[1]
            if shaken is not None:
                wanted, push = ((0.0, 0.0) if down else wanted), push * STUMBLE_PUSH
            bodies[pid] = body.Body(
                p["position"][0], p["position"][1], vx, vy, wanted,
                push, body.mass_for(p["strength"], p["height_cm"]),
                p["strength"] * self.are._injury_factor(p), p["team"], down)
        body.advance(bodies, dt, min_separation, state.field_width, state.field_height)
        for pid, b in bodies.items():
            self.gsm.apply_move(pid, (b.x, b.y))
            live = state.players[pid]
            live["velocity"] = (b.vx * dt, b.vy * dt)
            if sprint_seconds > 0.0:
                p = snap["players"][pid]
                pace = math.hypot(b.vx, b.vy) / body.top_speed(p["speed"])
                live["sprint_energy"] = body.sprint_energy_after(
                    live.get("sprint_energy", 100.0), pace, p.get("stamina", 10) * p.get("current_health", 100.0) / self.are._health_max(), dt, sprint_seconds)
        self._lose_footing(bodies)
        return {pid: (b.x, b.y) for pid, b in bodies.items()}

    # ── body contact ─────────────────────────────────────────────────

    def _lose_footing(self, bodies: dict[str, body.Body]) -> None:
        """Whoever was hit harder than he can take stumbles or goes down."""
        for pid in list(self._shaken):
            self._shaken[pid][0] -= 1
            if self._shaken[pid][0] <= 0:
                del self._shaken[pid]
        self.hits = []
        for pid in sorted(bodies):
            b = bodies[pid]
            if b.met is None:
                continue
            force = contact.shaken(b)
            if force < 1.0:
                continue
            down = force >= contact.FALL
            seconds = FALL_SECONDS if down else STUMBLE_SECONDS
            self._shaken[pid] = [round(seconds / self._dt), down]
            self.hits.append({"player": pid, "by": b.met, "down": down, "force": force,
                              "was_hit": b.was_hit, "behind": b.behind})

    def spill(self, pid: str, player: dict, tick: int) -> None:
        """The ball leaves a carrier who goes down: on with his run, slower than he was."""
        vx, vy = player["velocity"]
        self.gsm.update_ball_velocity((0.8 * vx, 0.8 * vy))
        self._touched(tick)
        self._ricochet = True

    def unsettle(self, pid: str) -> None:
        """He was fouled and has kept his feet: he stumbles."""
        self._shaken[pid] = [round(STUMBLE_SECONDS / self._dt), False]

    def bring_down(self, pid: str) -> None:
        self._shaken[pid] = [round(FALL_SECONDS / self._dt), True]

    def is_down(self, pid: str) -> bool:
        """Is he on the ground after a hit?"""
        return pid in self._shaken and self._shaken[pid][1]

    def balance(self, pid: str) -> float:
        """Share of his strength a player has in a duel: less while he stumbles, none on the ground."""
        shaken = self._shaken.get(pid)
        return 1.0 if shaken is None else 0.0 if shaken[1] else STUMBLE_DUEL

    @staticmethod
    def _hold_off(man: dict, other: dict) -> float:
        return contact.hold_off(body.mass_for(man["strength"], man["height_cm"]), man["strength"],
                                body.mass_for(other["strength"], other["height_cm"]), other["strength"])

    def running_control(self, pid: str, player: dict) -> float:
        """Share of his duel strength a carrier has left at his current speed."""
        speed = math.hypot(*self.gsm.state.players[pid]["velocity"]) / self._dt
        loss = 1.0 - body.running_control(speed, body.technique(player))
        return 1.0 - self.are._sim_float("carry_risk", 1.0) * loss

    def footing(self, carrier: dict, defender: dict) -> float:
        """How well the defender is placed for the duel, 1 = neither good nor bad (issue #302).

        One who stands his ground, backs off before the carrier or runs along with him has it easy. One who comes in
        at full speed while the carrier stops or cuts must first undo his own run.
        """
        # as they were before they ran into each other
        (ax, ay), (bx, by) = carrier["velocity"], defender["velocity"]
        wrong = min(math.hypot(ax - bx, ay - by), math.hypot(bx, by)) / self._dt
        return max(0.6, min(1.3, 1.0 + FOOTING_PER_MS * (FOOTING_EVEN - wrong)))

    def shielding(self, carrier: dict, defender: dict) -> float:
        """What the carrier's body is worth in the duel, 1 = nothing (issue #319).

        In front of him the ball lies open. From the side or from behind the defender first has to get round the body,
        and how well that keeps him off depends on who is heavier and stronger (issue #329).
        """
        return 1.0 + (SHIELD - 1.0) * self._hold_off(carrier, defender) * self.cover(carrier, defender)

    def cover(self, carrier: dict, defender: dict) -> float:
        """How far the carrier's body stands between the defender and the ball, 0 to 1."""
        man, ball = self._man_and_ball(carrier["player_id"])
        return duel.cover(man, ball, self.gsm.state.players[defender["player_id"]]["position"])

    def way_to_ball(self, carrier: dict, defender: dict) -> float:
        """How far (m) the defender's foot has to go to the ball, round the man if he is in the way."""
        man, ball = self._man_and_ball(carrier["player_id"])
        way = duel.way(man, ball, self.gsm.state.players[defender["player_id"]]["position"], self._hold_off(carrier, defender))
        return max(0.0, way - KEEPER_HANDS) if self.are._with_his_hands(defender) else way

    def hold(self, carrier: dict, defender: dict, lunge: float = 0.0) -> float:
        """What place and moment are worth to the carrier: is the ball far from the other's foot, and near his own?"""
        man, ball = self._man_and_ball(carrier["player_id"])
        feet = self._feet if self._feet is not None and self._feet.man == carrier["player_id"] else None
        ready = duel.guard(math.dist(man, ball), feet.since, feet.stride, dribble.REACH) if feet else 1.0
        return duel.hold(self.way_to_ball(carrier, defender) - lunge, ready) * duel.alone(math.dist(man, ball), dribble.REACH)

    def nearest_to_ball(self, carrier: dict, players: dict, tick: int) -> str | None:
        """Which opponent gets a foot to the ball now, if any?"""
        close = [(self.way_to_ball(carrier, p), pid) for pid, p in players.items()
                 if p["team"] != carrier["team"] and not self.recovering(carrier["player_id"], pid, tick) and not self.is_down(pid)]
        return min(close)[1] if close and min(close)[0] < duel.FOOT else None

    def _man_and_ball(self, pid: str) -> tuple[tuple[float, float], tuple[float, float]]:
        """Where he is after this tick, and where the ball will be then: the men move first, the ball at his feet at the end of the tick."""
        man, ball = self.gsm.state.players[pid]["position"], self.gsm.state.ball
        place = ball["position"]
        asked = (pid, man, place, self._feet and self._feet.since)
        if self._next[0] == asked:
            return man, self._next[1]
        if self._feet is not None and self._feet.man == pid:
            feet = replace(self._feet)
            self._touch(pid, feet, self._dt)
            place, _ = dribble.roll(place, ball["height"], feet, self._dt)
        elif math.dist(man, place) < 0.1:
            # He has only just been given it: it lies in front of him.
            vx, vy = self.gsm.state.players[pid]["velocity"]
            pace = math.hypot(vx, vy)
            if pace > 1e-6:
                place = (man[0] + dribble.CLOSE * vx / pace, man[1] + dribble.CLOSE * vy / pace)
        self._next = (asked, place)
        return man, place

    def speed_of(self, pid: str) -> float:
        """Current speed in m/s."""
        return math.hypot(*self.gsm.state.players[pid]["velocity"]) / self._dt

    def kick_error(self, pid: str, heading: float, technique: float) -> float:
        """Factor on the error of a kick: 1 when standing, more on the run."""
        vx, vy = self.gsm.state.players[pid]["velocity"]
        turn = math.atan2(vy, vx) - heading if vx or vy else 0.0
        return 1.0 + self.are._sim_float("running_kick_error", 1.0) * body.kick_rush(
            self.speed_of(pid), turn, technique)

    def _slip(self, pid: str, speed: float, stride: float) -> tuple[float, float]:
        """What goes wrong with a touch (m/s): in full stride he pushes it too far, seldom if he has the technique."""
        tick = self.now
        man = self.gsm.state.players[pid]
        technique = body.technique(man)
        # `heavy_touch_rate` is the chance per tick that it gets out of his reach.
        chance = self.are._sim_float("heavy_touch_rate", 0.03) * body.heavy_touch_share(speed, technique) * min(0.8, stride) / self._dt
        if chance <= 0.0:
            return 0.0, 0.0
        usual = dribble.runs_away(body.top_speed(man["speed"]) - max(speed, math.hypot(*(self._wants or (0.0, 0.0)))), stride) / -math.log(min(0.8, chance))
        far = min(5.5, usual * -math.log(max(1e-6, self._draw(tick, pid, "heavy_touch"))))
        return far, 0.4 * far * (self._draw(tick, pid, "heavy_touch_side") - 0.5)

    def run_out(self, pid: str, tick: int) -> bool:
        """Has the ball at his feet rolled over a line?"""
        pitch, (x, y) = self._pitch(), self.gsm.state.ball["position"]
        if -BALL_RADIUS <= x <= pitch.width + BALL_RADIUS and -BALL_RADIUS <= y <= pitch.height + BALL_RADIUS:
            return False
        if self._feet is None or self._feet.man != pid:
            return False
        self.gsm.update_ball_position((max(-BALL_RADIUS + 0.01, min(pitch.width + BALL_RADIUS - 0.01, x)),
                                       max(-BALL_RADIUS + 0.01, min(pitch.height + BALL_RADIUS - 0.01, y))))
        # It rolls on over the line.
        for side, place, size in ((0, x, pitch.width), (1, y, pitch.height)):
            speed = [self._feet.vx, self._feet.vy]
            if place < 0.0 or place > size:
                speed[side] = math.copysign(max(1.0, abs(speed[side])), place - size / 2.0)
                self._feet.vx, self._feet.vy = speed
        self._touched(tick)
        return True

    def recovering(self, carrier: str, defender: str, tick: int) -> bool:
        """A beaten defender must stop and turn before he can challenge again."""
        return tick - self._beaten.get((carrier, defender), -10**9) < BEATEN_SECONDS / self._dt

    def inspired(self, pid: str, tick: int) -> bool:
        """Does this player do something nobody expects right now?"""
        flair = self.gsm.state.players[pid].get("flair", FLAIR_ORDINARY)
        return self._draw(tick, pid, "flair") < FLAIR_CHANCE * (flair - FLAIR_ORDINARY)

    def beat(self, carrier: str, defender: str, tick: int) -> None:
        self._beaten[(carrier, defender)] = tick

    def ball_path(self, snap: dict) -> list[tuple[float, float, float]]:
        """Where a loose ball will be if nobody touches it: (x, y, height) every PATH_TICKS ticks.

        Every player is told, as everybody can see a ball fly. What to do about
        it is up to him. Empty while somebody has the ball.
        """
        if snap["ball"].get("carrier_id") is not None:
            return []
        ball, pitch, surface = self._load_ball(), self._pitch(), self._surface
        path = [(ball.x, ball.y, ball.z)]
        interval = PATH_TICKS * self._dt
        steps = max(1, round(interval / 0.02))
        for _ in range(round(PATH_SECONDS / interval)):
            if ball.speed < 0.2:
                break
            for _ in range(steps):
                step(ball, interval / steps, surface)
            path.append((ball.x, ball.y, ball.z))
            if not (0.0 <= ball.x <= pitch.width and 0.0 <= ball.y <= pitch.height):
                break
        return path

    # ── the ball at his feet ─────────────────────────────────────────

    def take_down(self, pid: str, ball: BallState, left: float) -> None:
        """He has got a loose ball under control: his first touch, where he met it, `left` seconds before the end of the tick."""
        self._feet = dribble.Feet(pid, ball.vx, ball.vy, min(0.0, 0.2 * ball.vz))
        self._place_at_feet((ball.x, ball.y), ball.z)
        self._play_on(pid, left, first=True)

    def carry(self, pid: str) -> None:
        """One tick of the ball at the feet of the man who has it."""
        if self._feet is None or self._feet.man != pid:
            # He won it from another man, or it lay in front of him.
            before = self._feet
            vx, vy = (before.vx, before.vy) if before else (c / self._dt for c in self.gsm.state.ball["velocity"])
            self._feet = dribble.Feet(pid, vx, vy, before.vz if before else 0.0, stretched=0.6)
            self._place_at_feet(self.gsm.state.ball["position"], self._height)
            self._bring(pid)
        self._play_on(pid, self._dt)

    def _bring(self, pid: str) -> None:
        """Whoever is given the ball without having played it, as at a kick-off, has it at his feet."""
        man, ball = self.gsm.state.players[pid], self.gsm.state.ball
        if math.dist(man["position"], ball["position"]) > 2.0 * dribble.LOST:
            self.gsm.update_ball_position(man["position"])

    def _play_on(self, pid: str, seconds: float, first: bool = False) -> None:
        man, ball, feet = self.gsm.state.players[pid], self.gsm.state.ball, self._feet
        self._touch(pid, feet, seconds, first)
        self._place_at_feet(*dribble.roll(ball["position"], ball["height"], feet, seconds))

    def _touch(self, pid: str, feet: dribble.Feet, seconds: float, first: bool = False) -> None:
        """He plays the ball if he wants to, `seconds` before the end of the tick: the match state has him where he is then."""
        man, ball = self.gsm.state.players[pid], self.gsm.state.ball
        run = (man["velocity"][0] / self._dt, man["velocity"][1] / self._dt)
        spot = (man["position"][0] - run[0] * seconds, man["position"][1] - run[1] * seconds)
        speed = math.hypot(*run)
        how = self._style(pid, run)
        # No two touches are the same.
        how = replace(how, stride=how.stride * (0.75 + 0.5 * self._draw(self.now, pid, "touch")))
        dribble.touch(ball["position"], ball["height"], feet, spot, run, first=first, keep_in=self._keep_in,
                      to=None if first else self._wants, how=how, slip=(0.0, 0.0) if first else self._slip(pid, speed, how.stride))

    def _style(self, pid: str, run: tuple[float, float]) -> dribble.Style:
        """Long touches into open grass, short ones among opponents, and the ball on the side where nobody is."""
        players = self.gsm.state.players
        me = players[pid]
        (x, y), speed = me["position"], math.hypot(*run)
        room, threat = 30.0, None
        # The line is where the grass ends for him.
        for place, pace, size in ((x, run[0], self.gsm.state.field_width), (y, run[1], self.gsm.state.field_height)):
            if abs(pace) > 0.1:
                room = min(room, 0.8 * max(0.0, (size - place if pace > 0.0 else place) * speed / abs(pace)))
        # Where he can shoot he wants to have it near.
        room = min(room, max(1.8, math.dist((x, y), (self._opponent_goal_x(me["team"]), self.gsm.state.field_height / 2.0)) - SHOOTS))
        for other in players.values():
            if other["team"] == me["team"] or other.get("sent_off"):
                continue
            ox, oy = other["position"][0] - x, other["position"][1] - y
            if threat is None or math.hypot(ox, oy) < math.hypot(*threat):
                threat = (ox, oy)
            if speed > 0.5:
                ahead, aside = (ox * run[0] + oy * run[1]) / speed, abs(ox * run[1] - oy * run[0]) / speed
                if ahead > 0.0 and aside < 2.0 + 0.5 * ahead:
                    room = min(room, ahead)
        behind = threat is not None and speed > 0.5 and threat[0] * run[0] + threat[1] * run[1] < -0.3 * speed * math.hypot(*threat)
        return dribble.style(speed, body.technique(me), room, threat, behind)

    def _keep_in(self, spot: tuple[float, float]) -> tuple[float, float]:
        """Nobody plays the ball over a line if he can help it, except into the goal."""
        pitch = self._pitch()
        y = max(0.25, min(pitch.height - 0.25, spot[1]))
        return spot if pitch.goal_bottom < spot[1] < pitch.goal_top else (max(0.25, min(pitch.width - 0.25, spot[0])), y)

    def _place_at_feet(self, place: tuple[float, float], height: float) -> None:
        """While somebody has the ball the match state gives it no speed of its own: what it will do is up to him."""
        self.gsm.update_ball_position(place)
        self.gsm.update_ball_velocity((0.0, 0.0), height=height)
        self._height = height           # taking it off somebody does not put it on the ground

    def out_of_reach(self, pid: str) -> bool:
        """The ball has got away from the man who had it."""
        man, ball = self.gsm.state.players[pid], self.gsm.state.ball
        away, feet = math.dist(man["position"], ball["position"]), self._feet
        if feet is None:
            return away > dribble.LOST
        if away > max(dribble.LOST, feet.far + dribble.MARGIN) + (0.4 if feet.stretched > 0.0 else 0.0):
            return True
        # A ball that rolls to another man's feet is not his because he was the last to push it.
        return away > dribble.REACH + 0.3 and any(
            p["team"] != man["team"] and math.dist(p["position"], ball["position"]) < min(0.8, away - 0.5) and not self.is_down(pid_)
            for pid_, p in self.gsm.state.players.items())

    def pushed_too_far(self) -> bool:
        """Was his last touch much too long?"""
        return self._feet is not None and self._feet.too_far > 1.0

    def let_go(self) -> None:
        """The ball goes on as it rolls, and is nobody's."""
        feet = self._feet
        if feet is not None:
            self.gsm.update_ball_velocity((feet.vx * self._dt, feet.vy * self._dt), height=self.gsm.state.ball["height"])
        self._feet = None

    def before_the_kick(self, pid: str) -> tuple[float, float]:
        """The ball rolls on until his foot meets it at the end of the tick. Where is that?"""
        if self._feet is not None and self._feet.man == pid:
            place, height = dribble.roll(self.gsm.state.ball["position"], self.gsm.state.ball["height"], self._feet, self._dt)
            self._place_at_feet(place, height)
        else:
            self._bring(pid)
        self._feet = None
        return self.gsm.state.ball["position"]

    # ── kicks ────────────────────────────────────────────────────────

    def intended_receiver(self, passer: dict, snap: dict, target: tuple[float, float],
                          power: float, loft: float) -> str | None:
        """The team-mate a pass is meant for: he is at `target` when it arrives, if he keeps running."""
        launch = self.pass_velocity(passer, target, power, loft)
        flight = kicks.travel_time(launch["velocity"], launch["height"],
                                   math.dist(passer["position"], target), self._surface)

        def gap(p: dict) -> float:
            vx, vy = (c / self._dt for c in p["velocity"])
            x, y = p["position"]
            return min(math.dist((x, y), target), math.dist((x + vx * flight, y + vy * flight), target))

        mates = [(gap(p), pid) for pid, p in snap["players"].items()
                 if p["team"] == passer["team"] and pid != passer["player_id"]]
        return min(mates)[1] if mates and min(mates)[0] <= RECEIVER_RADIUS else None

    def pass_velocity(self, passer: dict, landing: tuple[float, float],
                      power: float, loft: float) -> dict:
        """Launch a pass whose first bounce or arrival is at `landing`."""
        pos = passer["position"]
        dx, dy = landing[0] - pos[0], landing[1] - pos[1]
        distance = max(0.5, math.hypot(dx, dy))
        ux, uy = dx / distance, dy / distance
        top_speed = power * POWER_TO_SPEED
        start = 0.0
        if self._is_throw_in(passer):
            start, top_speed = THROW_HEIGHT, min(top_speed, THROW_MAX_SPEED)
            angle = max(5.0, min(45.0, loft))
        else:
            angle = max(0.0, min(60.0, loft))
        if angle < 3.0 and start == 0.0:
            speed, angle = kicks.ground_pass_speed(distance, top_speed, self._surface), 0.0
        else:
            speed = kicks.lofted_pass_speed(distance, angle, top_speed, start)
        rad = math.radians(angle)
        flat = speed * math.cos(rad)
        return {"velocity": (ux * flat, uy * flat, speed * math.sin(rad)),
                "height": start, "loft": round(angle, 1)}

    def choose_loft(self, passer: dict, snap: dict, target: tuple[float, float]) -> float:
        """Launch angle when the strategy leaves it to the engine."""
        if self._is_throw_in(passer):
            return THROW_ANGLE
        return self._loft_over_lane(passer, snap, target)

    def _is_throw_in(self, passer: dict) -> bool:
        x, y = passer["position"]
        height, width = self.gsm.state.field_height, self.gsm.state.field_width
        return (passer["player_id"] == self.are._restart_kick_pid
                and min(y, height - y) <= 1.0 and 1.0 < x < width - 1.0)

    @staticmethod
    def _loft_over_lane(passer: dict, snap: dict, target: tuple[float, float]) -> float:
        """Chip long passes and passes with an opponent in the lane."""
        distance = math.dist(passer["position"], target)
        if distance >= AUTO_LOFT_DISTANCE:
            return kicks.loft_angle(distance)
        if distance < AUTO_LOFT_MIN_DISTANCE:
            return 0.0
        px, py = passer["position"]
        ux, uy = (target[0] - px) / distance, (target[1] - py) / distance
        for p in snap["players"].values():
            if p["team"] == passer["team"]:
                continue
            rx, ry = p["position"][0] - px, p["position"][1] - py
            along = rx * ux + ry * uy
            if 3.0 < along < distance - 4.0 and abs(rx * uy - ry * ux) < BLOCKED_LANE:
                return kicks.loft_angle(distance)
        return 0.0

    def clear_velocity(self, heading: float, reach: float, power: float) -> dict:
        speed = kicks.lofted_pass_speed(reach, CLEAR_ANGLE, power * POWER_TO_SPEED)
        rad = math.radians(CLEAR_ANGLE)
        flat = speed * math.cos(rad)
        return {"velocity": (math.cos(heading) * flat, math.sin(heading) * flat,
                             speed * math.sin(rad)),
                "height": 0.0, "loft": CLEAR_ANGLE}

    def shot_velocity(self, shooter: dict, heading: float, action: Any, spread: float,
                      tick: int) -> dict:
        """Launch a shot along `heading`, with a height error that grows with
        distance and shrinks with shooting skill."""
        pos = shooter["position"]
        goal_x = self._opponent_goal_x(shooter["team"])
        distance = min(60.0, abs(goal_x - pos[0]) / max(0.2, abs(math.cos(heading))))
        aim = DEFAULT_SHOT_HEIGHT if action.height is None else max(0.0, min(self._pitch().crossbar + 1.6, action.height))
        error = (self._draw(tick, shooter["player_id"], "shot_dev_height") - 0.42) * 2.0
        height = max(0.0, aim + error * spread * SHOT_HEIGHT_SPREAD * distance)
        curve = max(-1.0, min(1.0, action.curve))
        target = (pos[0] + math.cos(heading) * distance, pos[1] + math.sin(heading) * distance)
        spin = curve * MAX_CURVE_SPIN
        return {"velocity": kicks.shot_velocity(pos, target, height,
                                                action.power * POWER_TO_SPEED, spin),
                "height": 0.0, "spin": (0.0, 0.0, spin), "aim_height": round(height, 2)}

    def harried(self, shooter: dict, players: dict, heading: float) -> float:
        """How much an opponent spoils this shot: 0 he has room, 1 a leg is in his way and a body against his."""
        (x, y), worst = shooter["position"], 0.0
        for pid, man in players.items():
            if man["team"] == shooter["team"] or man["role"] == "GK" or self.is_down(pid):
                continue
            dx, dy = man["position"][0] - x, man["position"][1] - y
            far = math.hypot(dx, dy)
            if far >= HARRIED_FROM:
                continue
            leg = min(1.0, (HARRIED_FROM - far) / (HARRIED_FROM - HARRIED_FULLY))
            ahead = (dx * math.cos(heading) + dy * math.sin(heading)) / max(0.1, far)
            leg *= max(0.25, min(1.0, 1.0 + 0.95 * ahead))       # from behind his leg does not get there
            body_ = LEANS * max(0.0, 1.0 - far / BODY_TO_BODY) * 2.0 * man["strength"] / (man["strength"] + shooter["strength"])
            worst = max(worst, min(1.0, (1.0 - LEANS) * leg + body_))
        return worst

    @staticmethod
    def from_height(launch: dict, height: float, distance: float) -> dict:
        """The same shot, hit while the ball is `height` above the grass."""
        vx, vy, vz = launch["velocity"]
        vz -= height * math.hypot(vx, vy) / max(1.0, distance)
        return {**launch, "velocity": (vx, vy, vz), "height": height}

    @property
    def penalty_in_flight(self) -> bool:
        return self._penalty is not None

    def penalty_velocity(self, taker: dict, penalty: dict, tick: int) -> dict:
        """Launch a penalty (issue #170). Ratings decide how it ends, physics how it looks."""
        pitch = self._pitch()
        half = (pitch.goal_top - pitch.goal_bottom) / 2.0
        side = set_pieces.penalty_side(penalty.get("angle"), abs(penalty["goal_x"] - taker["position"][0]), half,
                                       1.0 if penalty["goal_x"] > taker["position"][0] else -1.0)
        plan = set_pieces.penalty_plan(penalty["chance"],
                                       lambda name: self._draw(tick, taker["player_id"], name),
                                       half, pitch.crossbar, side, penalty.get("dive", 0))
        target = (penalty["goal_x"], (pitch.goal_top + pitch.goal_bottom) / 2.0 + plan["side"])
        return {"velocity": kicks.shot_velocity(taker["position"], target, plan["height"],
                                                set_pieces.PENALTY_SPEED),
                "height": 0.0, "aim_height": round(plan["height"], 2), "penalty": plan["outcome"]}

    def launch(self, kicker: str, launch: dict, tick: int) -> None:
        dt = self._dt
        vx, vy, vz = launch["velocity"]
        self.gsm.update_ball_velocity((vx * dt, vy * dt), height=launch["height"],
                                      vertical_velocity=vz * dt,
                                      spin=launch.get("spin", (0.0, 0.0, 0.0)))
        self._touched(tick)
        self._dead = None
        self._receiver = launch.get("receiver")
        self._surprise = FLAIR_SURPRISE if self.inspired(kicker, tick) else 0.0
        # Stays set through a rebound off the frame, cleared by a touch.
        self._is_shot = "aim_height" in launch
        self._penalty = launch.get("penalty")

    # ── loose ball ───────────────────────────────────────────────────

    def advance_ball(self, snap: dict, tick: int, excluded: set[str]) -> dict:
        """Fly the ball through one tick, stopping at the first thing that
        happens to it. The caller applies the outcome to the match."""
        self._feet, self._height = None, 0.0
        outcome, path = self._advance(snap, tick, excluded)
        if outcome["event"] == "controlled":
            met = outcome["ball"]
            at = min(range(len(path)), key=lambda k: (path[k].x - met.x) ** 2 + (path[k].y - met.y) ** 2 + (path[k].z - met.z) ** 2)
            outcome["left"] = self._dt * (1.0 - at / max(1, len(path) - 1))
        if outcome["event"] in ("deflected", "parried", "header"):
            self._fly_on(path)
        return outcome

    def _fly_on(self, path: list[BallState]) -> None:
        """A ball that glances off somebody in the middle of a tick does not wait there for the next one."""
        ball, pitch, surface = self._load_ball(), self._pitch(), self._surface
        met = min(range(len(path)), key=lambda k: (path[k].x - ball.x) ** 2 + (path[k].y - ball.y) ** 2 + (path[k].z - ball.z) ** 2)
        for _ in range(len(path) - 1 - met):
            before = ball.copy()
            step(ball, STEP, surface)
            if near_frame(ball, pitch) or self._left_pitch(before, ball, pitch):
                ball = before       # the lines and the posts are for the next tick, with everybody watching
                break
        self._store_ball(ball)

    def _advance(self, snap: dict, tick: int, excluded: set[str]) -> tuple[dict, list[BallState]]:
        ball = self._load_ball()
        pitch = self._pitch()
        live = self.gsm.state.players
        on_pitch = {pid: {**p, "position": live[pid]["position"], "velocity": live[pid]["velocity"]}
                    for pid, p in snap["players"].items()}

        if self._keepers[0] != self._touch_tick:
            self._keepers = (self._touch_tick, {pid: ((p["velocity"][0] / self._dt, p["velocity"][1] / self._dt), math.dist(p["position"], (ball.x, ball.y)))
                                                for pid, p in on_pitch.items() if p["role"] == "GK"})
        keeper = self._keeper_facing(ball, pitch, on_pitch)
        path, frame_hit, leaves = self._fly(ball, pitch)
        contacts = self._contacts(path, on_pitch, excluded | ({keeper} if keeper else set()), tick)

        save_at = None
        if keeper is not None and not self._save_tried:
            save_at = self._closest_to_keeper(path, on_pitch[keeper]["position"], leaves)

        # Nobody can jump at a ball, or play one of his own side, that was headed or kicked next to him a moment ago.
        soon = (tick - self._played_tick) * self._dt < READY_SECONDS
        airborne: list[tuple[int, float, str]] = []
        for index, distance, pid in contacts:
            if save_at is not None and save_at <= index:
                break
            at = path[index]
            if self._part(on_pitch[pid], at.z, distance) == "head" or on_pitch[pid]["role"] == "GK" and at.z > self._chest(on_pitch[pid]):
                if soon:
                    continue
                airborne.append((index, distance, pid))
                continue
            if airborne:
                break
            if soon and on_pitch[pid]["team"] == self.are._last_touching_team:
                continue
            outcome = self._ground_contact(at, pid, on_pitch, distance, tick)
            if outcome is not None:
                outcome["part"] = self._part(on_pitch[pid], at.z, distance)
                return outcome, path
        if airborne:
            outcome = self._aerial_duel(path, airborne, on_pitch, tick)
            if outcome is not None:
                outcome["part"] = "hand" if on_pitch[outcome["by"]]["role"] == "GK" else "head"
                return outcome, path

        if save_at is not None:
            outcome = self._keeper_save(path[save_at], keeper, on_pitch[keeper], tick,
                                        crossing=leaves is not None and save_at == len(path) - 1)
            if outcome is not None:
                return outcome, path
        self._store_ball(ball)
        if leaves:
            self._dead, self._dead_in_net = ball.copy(), leaves == "goal"
            self._dead_left = max(0.0, self._dt - (len(path) - 1) * STEP)
        result: dict[str, Any] = {"event": leaves or "in_play", "keeper": keeper,
                                  "position": (ball.x, ball.y), "height": ball.z}
        if self._penalty and leaves == "goal":
            result["penalty"] = True
        if leaves:
            self._penalty = None
        if frame_hit:
            result["frame_hit"] = frame_hit
            self._touched(tick)
        return result, path

    # ── ball out of play ─────────────────────────────────────────────

    def dead_ball(self) -> tuple[tuple[float, float], float] | None:
        """Position and height of a ball that has left the pitch, for the match
        log. The match itself goes on at the restart spot."""
        return None if self._dead is None else ((self._dead.x, self._dead.y), self._dead.z)

    def whistle(self) -> None:
        """Play is stopped, but the ball does not know that: it rolls on until somebody fetches it for the restart."""
        ball = self._load_ball()
        if self._feet is not None:
            ball.vx, ball.vy = self._feet.vx, self._feet.vy
        ball.vx, ball.vy = 0.7 * ball.vx, 0.7 * ball.vy          # nobody plays it any more, somebody is in its way
        self._dead, self._dead_in_net, self._dead_left, self._feet = ball, False, None, None

    def clear_dead_ball(self) -> None:
        self._dead = None

    def dead_ball_motion(self) -> tuple[float, float]:
        """How the ball that is out of play moves, in m/s."""
        return (0.0, 0.0) if self._dead is None else (self._dead.vx, self._dead.vy)

    def play_dead_ball(self, spot: tuple[float, float], taker: tuple[float, float]) -> None:
        """Somebody plays the ball along the ground to where play goes on: to the taker if he is there in time, else so that it comes to rest."""
        ball = self._dead
        dx, dy = spot[0] - ball.x, spot[1] - ball.y
        far = math.hypot(dx, dy) or 1.0
        speed = kicks.ground_pass_speed(far, 20.0, self._surface)
        if math.dist(taker, spot) > 1.0 + 0.35 * far:
            speed = kicks.rest_speed(far, self._surface)
        ball.vx, ball.vy, ball.vz = dx / far * speed, dy / far * speed, 0.0
        ball.wx = ball.wy = ball.wz = 0.0

    def new_dead_ball(self, place: tuple[float, float]) -> None:
        """A ball boy has another one."""
        self._dead, self._dead_in_net = BallState(place[0], place[1]), False

    def lay_dead_ball(self, spot: tuple[float, float]) -> None:
        """Whoever takes it stops the ball and rolls it to its place with his foot."""
        ball = self._dead
        dx, dy = spot[0] - ball.x, spot[1] - ball.y
        speed = min(2.5, 1.5 / (math.hypot(dx, dy) or 1.0))
        ball.vx, ball.vy, ball.vz = speed * dx, speed * dy, min(0.0, ball.vz)
        ball.wx = ball.wy = ball.wz = 0.0

    def step_dead_ball(self) -> None:
        """Let a ball that is out of play fly, bounce and roll on for one tick."""
        ball = self._dead
        if ball is None:
            return
        pitch, surface = self._pitch(), self._surface
        seconds, self._dead_left = self._dt if self._dead_left is None else self._dead_left, None
        for _ in range(round(seconds / STEP)):
            before = ball.copy()
            step(ball, STEP, surface)
            if self._dead_in_net:
                self._catch_in_net(ball, pitch)
            else:
                self._hit_boards(ball, before, pitch)

    @staticmethod
    def _catch_in_net(ball: BallState, pitch: Pitch) -> None:
        side = -1.0 if ball.x < pitch.width / 2.0 else 1.0
        line = 0.0 if side < 0.0 else pitch.width
        if (ball.x - line) * side > NET_DEPTH:
            ball.x, ball.vx, ball.vy = line + side * NET_DEPTH, -0.05 * ball.vx, 0.3 * ball.vy
        ball.x = min(ball.x, -0.3) if side < 0.0 else max(ball.x, pitch.width + 0.3)
        if not pitch.goal_bottom + 0.15 < ball.y < pitch.goal_top - 0.15:
            ball.y = min(max(ball.y, pitch.goal_bottom + 0.15), pitch.goal_top - 0.15)
            ball.vy *= -0.1
        if ball.z > pitch.crossbar - 0.3:
            ball.z, ball.vz = pitch.crossbar - 0.3, min(0.0, ball.vz)

    @staticmethod
    def _hit_boards(ball: BallState, before: BallState, pitch: Pitch) -> None:
        """The boards stop a low ball. One that has flown over them stays behind them, in front of the stands."""
        for axis, size in (("x", pitch.width), ("y", pitch.height)):
            speed = getattr(ball, "v" + axis)
            side = -1.0 if getattr(ball, axis) < size / 2.0 else 1.0
            line = 0.0 if side < 0.0 else size
            beyond, was = ((getattr(b, axis) - line) * side for b in (ball, before))
            behind = was > BOARDS
            if beyond > STANDS:
                limit = STANDS
            elif not behind and beyond > BOARDS and ball.z < BOARD_HEIGHT:
                limit = BOARDS
            elif behind and beyond <= BOARDS and ball.z < BOARD_HEIGHT:
                limit = BOARDS + 0.01
            else:
                continue
            setattr(ball, axis, line + side * limit)
            ball.wx = ball.wy = ball.wz = 0.0        # and take the spin off it
            if speed * side > 0.0 or limit > BOARDS and limit < STANDS:
                ball.vx, ball.vy = 0.3 * ball.vx, 0.3 * ball.vy
                setattr(ball, "v" + axis, -0.25 * speed)

    def _fly(self, ball: BallState, pitch: Pitch) -> tuple[list[BallState], str | None, str | None]:
        """Integrate one tick. Returns the path, a goal-frame hit and how the
        ball left the pitch ("goal", "over_bar" or "out"), if it did."""
        path = [ball.copy()]
        frame_hit = None
        surface = self._surface
        for _ in range(max(1, round(self._dt / STEP))):
            if near_frame(ball, pitch):
                for _ in range(round(STEP / FINE_STEP)):
                    previous = ball.copy()
                    step(ball, FINE_STEP, surface)
                    frame_hit = collide_with_frame(ball, pitch) or frame_hit
                    leaves = self._left_pitch(previous, ball, pitch)
                    if leaves:
                        break
            else:
                previous = ball.copy()
                step(ball, STEP, surface)
                leaves = self._left_pitch(previous, ball, pitch)
            path.append(ball.copy())
            if leaves:
                return path, frame_hit, leaves
        return path, frame_hit, None

    @staticmethod
    def _outside(ball: BallState, pitch: Pitch) -> bool:
        return not (-BALL_RADIUS <= ball.x <= pitch.width + BALL_RADIUS and -BALL_RADIUS <= ball.y <= pitch.height + BALL_RADIUS)

    @staticmethod
    def _left_pitch(before: BallState, ball: BallState, pitch: Pitch) -> str | None:
        """Classify a boundary crossing and pull the ball back to the line. It is out when all of it is over the line (Law 9)."""
        fraction, line = 2.0, None
        for name, now, then, limit in (
                ("end", ball.x, before.x, pitch.width), ("side", ball.y, before.y, pitch.height)):
            edge = -BALL_RADIUS if now < -BALL_RADIUS else limit + BALL_RADIUS if now > limit + BALL_RADIUS else None
            if edge is not None:
                f = 0.0 if now == then else max(0.0, min(1.0, (edge - then) / (now - then)))
                if f < fraction:
                    fraction, line = f, name
        if line is None:
            return None
        ball.x = max(0.0, min(pitch.width, before.x + fraction * (ball.x - before.x)))
        ball.y = max(0.0, min(pitch.height, before.y + fraction * (ball.y - before.y)))
        ball.z = before.z + fraction * (ball.z - before.z)
        if line == "end":
            ball.x = 0.0 if ball.x < pitch.width / 2.0 else pitch.width
            if pitch.goal_bottom < ball.y < pitch.goal_top:
                return "goal" if ball.z + 2.0 * BALL_RADIUS < pitch.crossbar + 0.05 else "over_bar"
        return "out"

    # ── contacts ─────────────────────────────────────────────────────

    def _contacts(self, path: list[BallState], on_pitch: dict,
                  excluded: set[str], tick: int | None = None) -> list[tuple[int, float, str]]:
        """Closest approach of each player who can reach the ball, in time order."""
        found = []
        for pid, p in on_pitch.items():
            if pid in excluded:
                continue
            # `position` is where he is at the end of the tick: on the way there he moves, as the ball does.
            (px, py), (vx, vy) = p["position"], p["velocity"]
            blocks = self._is_shot and p["team"] != self.are._last_touching_team
            start = path[0]
            if abs(start.x - px) > 6.0 or abs(start.y - py) > 6.0:
                continue
            best = None
            for i, b in enumerate(path):
                left = 1.0 - i / max(1, len(path) - 1)
                d = math.hypot(b.x - px + left * vx, b.y - py + left * vy)
                if d > 2.0 or d > self._gets_to(p, b.z, blocks, tick):
                    continue
                if best is None or d < best[1] - 1e-9:
                    best = (i, d, pid)
            if best is not None:
                found.append(best)
        found.sort()
        return found

    def _gets_to(self, player: dict, z: float, blocks: bool = False, tick: int | None = None) -> float:
        """How far beside him (m) a ball may be for some part of his body to touch it. `z` is its lowest point."""
        height, middle = player["height_cm"] / 100.0, z + BALL_RADIUS
        jump = body.jump_height(player["jumping"]) if self.are._sim_flag("headers_enabled") or player["role"] == "GK" else 0.0
        far = limbs.body(height, middle, jump) * self.are._sim_float("ball_control_range_outfield", 1.0)
        if player["role"] == "GK":
            far = max(far, limbs.hands(height, middle, jump))
            # If he has had the time he goes down for a low ball beside him.
            if middle < 0.6 and tick is not None and (tick - self._touch_tick) * self._dt >= FALLS_ON_IT:
                far = max(far, self.are._sim_float("ball_control_range_gk", 1.5))
        elif blocks and middle < 0.6:
            far = max(far, BLOCK_RANGE)          # sliding, if there is time for it: _ground_contact() asks for that
        return far

    def kick_reach(self, pid: str) -> float:
        """How far (m) from the middle of his body he kicks a ball that lies on the ground: a long last step, and his leg."""
        return limbs.foot(self.gsm.state.players[pid]["height_cm"] / 100.0, BALL_RADIUS) + 0.1

    def runs_onto(self, pid: str, calm: float, ticks: int) -> float | None:
        """The ball rolls in front of him and he wants to kick it. At which share of his speed does he run so that he meets it
        within so many `ticks`, at no more than `calm` m/s if that will do? None: he does not, or another is there first."""
        players, ball, feet = self.gsm.state.players, self.gsm.state.ball, self._feet
        if feet is None or feet.man != pid or feet.too_far > 1.0:
            return None
        me, on = players[pid], replace(feet)
        speed, top = self.speed_of(pid), body.top_speed(me["speed"])
        place, height = ball["position"], ball["height"]
        for n in range(1, max(1, ticks) + 1):
            t = n * self._dt
            place, height = dribble.roll(place, height, on, self._dt)
            if any(p["team"] != me["team"] and not p.get("sent_off") and math.dist(
                    (p["position"][0] + p["velocity"][0] * t / self._dt, p["position"][1] + p["velocity"][1] * t / self._dt), place) < 0.9 for p in players.values()):
                return None
            needs = (math.dist(me["position"], place) - self.kick_reach(pid)) / t
            if needs <= min(calm, max(speed, 2.0)) or n >= ticks and needs <= 0.9 * top:
                feet.pace = 0.0
                return max(0.2, min(1.0, max(needs, min(speed, calm)) / top))
        return None

    def _part(self, player: dict, z: float, distance: float) -> str:
        """The part of him that meets the ball."""
        height, middle = player["height_cm"] / 100.0, z + BALL_RADIUS
        jump = body.jump_height(player["jumping"])
        if player["role"] == "GK" and distance <= limbs.hands(height, middle, jump) and middle > 0.35:
            return "hand"
        return limbs.part(height, middle, jump, distance) or ("foot" if middle < 0.6 else "head")

    def _alertness(self, tick: int, player: dict) -> float:
        """Share of a player's skill that counts this soon after the touch.

        Team-mates expect the ball; opponents must first see where it goes. A
        ball that glanced off somebody takes both teams by surprise. A player
        who anticipates better than his skill suggests starts earlier.
        """
        if player["team"] == self.are._last_touching_team and not self._ricochet:
            return 1.0
        early = ANTICIPATION * (player.get("anticipation", player["skill"]) - player["skill"])
        seconds = (tick - self._touch_tick) * self._dt + early - self._surprise
        return max(0.05, min(1.0, (seconds - 0.2) / 1.3))

    def _shielded(self, ball: BallState, player: dict, on_pitch: dict) -> bool:
        """The receiver has put his body between the ball and this opponent."""
        receiver = on_pitch.get(self._receiver)
        if receiver is None or receiver["team"] == player["team"]:
            return False
        spot = (ball.x, ball.y)
        return math.dist(receiver["position"], spot) < 2.5

    def _ground_contact(self, ball: BallState, pid: str, on_pitch: dict, distance: float,
                        tick: int) -> dict | None:
        """Trap, block or miss a ball at foot to chest height."""
        player = on_pitch[pid]
        speed = ball.speed * self._dt            # units per tick
        fast_shot = self._is_shot and speed >= 1.2
        if fast_shot and player["team"] == self.are._last_touching_team:
            return None                          # he gets out of the way of his team's shot
        blocks = self._is_shot and player["team"] != self.are._last_touching_team
        reach = max(0.05, self._gets_to(player, ball.z, blocks, tick))
        ratio = min(1.0, distance / reach)
        factor = self.are._injury_factor(player)
        skill = max(player["skill"], player["save"] if player["role"] == "GK" else 0) * factor
        alert = self._alertness(tick, player)
        if self._shielded(ball, player, on_pitch):
            alert *= 0.5
        # Trapping a ball meant for you is far easier than intercepting one.
        pace = 1.2 if player["team"] == self.are._last_touching_team else 3.5
        control = skill / (skill + (1.0 + ratio) * (pace * speed * speed + 1.5 * ball.z * speed))
        if fast_shot:
            control *= SHOT_TRAP_SHARE
        wish = self.are._touches.get(pid)
        if isinstance(wish, Shoot) and player["role"] != "GK":
            # He hits it as it comes. The faster it is and the higher it bounces, the easier he misses it.
            timing = skill / (skill + (1.0 + ratio) * (1.2 * speed * speed + 2.0 * ball.z * speed))
            if self._draw(tick, pid, "first_time") >= timing * alert:
                return None
            self._store_ball(ball)
            harder = 1.0 + (0.3 + 0.3 * speed + 0.4 * ball.z) * (1.5 - skill / 20.0)
            return {"event": "struck", "by": pid, "wish": wish, "spot": (ball.x, ball.y), "contact": ball.z, "harder": harder}
        danger = wish is None and not self._is_shot and self._in_danger(ball, player, on_pitch)
        if danger:
            control *= 0.4
        missed = False
        if isinstance(wish, (Pass, Clear)) and not self._is_shot:
            # He plays it on or away as it comes. A pass of theirs he has to read first. If he does not hit it cleanly
            # it runs on, or squirts off his foot.
            timing = skill / (skill + (1.0 + ratio) * (pace * speed * speed + 2.0 * ball.z * speed))
            # Who only wants it away need not make out where it is going.
            missed = self._draw(tick, pid, "first_time") >= timing * (max(alert, 0.7) if isinstance(wish, Clear) else alert)
            if not missed:
                self._store_ball(ball)
                return {"event": "struck", "by": pid, "wish": wish, "spot": (ball.x, ball.y), "contact": ball.z,
                        "came": (ball.vx * self._dt, ball.vy * self._dt)}
        if not missed and self._draw(tick, pid, "ball_control") < control * alert:
            poked = None
            if player["team"] != self.are._last_touching_team and player["role"] != "GK" and speed > 0.3:
                poked = self.poked_out((ball.x, ball.y), pid, tick)
            if poked is None:
                return {"event": "controlled", "by": pid, "ball": ball.copy()}
            self._redirect(ball, (poked[0] / self._dt, poked[1] / self._dt, 0.8), tick)
            return {"event": "deflected", "by": pid, "kick": "Pass"}
        in_its_way = distance < BODY_WIDTH / 2.0 and ball.z > 0.0 or distance < SHIN
        if speed < 1.2 and not danger and not in_its_way:
            return None
        bulk = (skill + player["strength"] * factor) / 2.0
        # Defenders throw themselves in front of shots; a pass has to be read.
        effort = 1.0 if self._is_shot else 0.15 + 0.85 * alert
        if danger:
            effort = max(effort, 0.7)
        cross = not self._is_shot and self._against_cross(ball, player)
        if cross:
            effort = max(effort, CROSS_BLOCK_EFFORT)
        if self._is_shot and distance > BODY_WIDTH + (self._flown(ball) / ball.speed + SEES_IT_COMING) * LUNGE_SPEED:
            return None                          # too close to the shot: it is past him before his leg is there
        block = bulk / (bulk + (5.5 if self._is_shot else 4.0) * speed) * (1.0 - 0.5 * ratio) * effort
        if in_its_way:
            block = max(block, 0.85)             # it hits him, whether he wants to or not; now and then it goes through his legs
        if self._draw(tick, pid, "shot_deflect") >= block:
            return None
        if danger and not cross:
            upfield = 0.0 if self._opponent_goal_x(player["team"]) > ball.x else math.pi
            outward = 1.0 if (ball.y >= (self._pitch().goal_bottom + self._pitch().goal_top) / 2.0) == (upfield == 0.0) else -1.0
            heading, pace = upfield + outward * math.radians(20.0 + 90.0 * self._draw(tick, pid, "behind")), 9.0 + 0.3 * player["strength"]
            self._redirect(ball, (math.cos(heading) * pace, math.sin(heading) * pace, 3.0), tick)
            self._ricochet = True
            return {"event": "deflected", "by": pid, "kick": "Pass"}
        if cross and self._draw(tick, pid, "cross_behind") < CROSS_BEHIND:
            heading, pace = self._behind(ball, player["team"], pid, tick), 9.0 + 0.3 * player["strength"]
            self._redirect(ball, (math.cos(heading) * pace, math.sin(heading) * pace, 1.0), tick)
            self._ricochet = True
            return {"event": "deflected", "by": pid, "kick": "Pass"}
        # The ball squirts off the body: mostly onward, slower, a little up.
        keep = 0.3 + 0.3 * self._draw(tick, pid, "shot_deflect_speed")
        side = 2.0 * self._draw(tick, pid, "shot_deflect_angle") - 1.0
        if self._is_shot:
            # A shot usually glances off a leg and goes on, often behind for a corner.
            keep = 0.45 + 0.4 * (keep - 0.3) / 0.3
            turn = math.copysign(math.radians(12.0 + 88.0 * side * side), side)
        else:
            turn = side * math.radians(100.0)
        heading = math.atan2(ball.vy, ball.vx) + turn
        if not self._is_shot:
            heading = self.deflection((ball.x, ball.y), heading, pid, tick)
        out = ball.speed * keep
        lift = out * (0.1 + 0.6 * self._draw(tick, pid, "shot_deflect_lift"))
        kick = "Shoot" if self._is_shot else "Pass"
        self._redirect(ball, (math.cos(heading) * out, math.sin(heading) * out, lift), tick)
        self._ricochet = True
        return {"event": "deflected", "by": pid, "kick": kick}

    def _flown(self, ball: BallState) -> float:
        """How far the ball is from the man who kicked it."""
        kicker = self.are.gsm.state.players.get(self.are._last_ball_action_pid)
        return math.dist(kicker["position"], (ball.x, ball.y)) if kicker else 10.0

    def _in_danger(self, ball: BallState, player: dict, on_pitch: dict) -> bool:
        """A defender meets the ball in front of his own goal with a rival at his back."""
        if player["role"] == "GK" or player["team"] == self.are._last_touching_team:
            return False
        pitch = self._pitch()
        own_x = pitch.width - self._opponent_goal_x(player["team"])
        centre_y = (pitch.goal_bottom + pitch.goal_top) / 2.0
        if abs(ball.x - own_x) > DANGER_DEPTH or abs(ball.y - centre_y) > 20.0:
            return False
        return any(p["team"] != player["team"]
                   and math.hypot(p["position"][0] - ball.x, p["position"][1] - ball.y) < DANGER_RADIUS
                   for p in on_pitch.values())

    def _against_cross(self, ball: BallState, player: dict) -> bool:
        """A defender out wide near his own goal line expects the cross and blocks it."""
        if player["role"] == "GK" or player["team"] == self.are._last_touching_team:
            return False
        pitch = self._pitch()
        own_x = pitch.width - self._opponent_goal_x(player["team"])
        return (abs(ball.x - own_x) < CROSS_DEPTH
                and abs(ball.y - (pitch.goal_bottom + pitch.goal_top) / 2.0) > CROSS_WIDE)

    def _behind(self, ball: BallState, team: str, pid: str, tick: int) -> float:
        """Direction that puts the ball over the own goal line, clear of the post."""
        pitch = self._pitch()
        own_x = pitch.width - self._opponent_goal_x(team)
        centre_y = (pitch.goal_bottom + pitch.goal_top) / 2.0
        offset = ball.y - centre_y
        side = math.copysign(1.0, offset if abs(offset) > 1.0 else ball.vy or 1.0)
        wide = (pitch.goal_top - pitch.goal_bottom) / 2.0 + 3.0
        wide = max(wide, abs(offset)) + 8.0 * self._draw(tick, pid, "behind")
        return math.atan2(centre_y + side * wide - ball.y, own_x - ball.x)

    def deflection(self, spot: tuple[float, float], angle: float, pid: str, tick: int) -> float:
        """Direction of a ball poked away: near a line it mostly goes out of play."""
        pitch = self._pitch()
        x, y = spot
        lines = [(y, -math.pi / 2.0), (pitch.height - y, math.pi / 2.0)]
        if not pitch.goal_bottom - 5.0 < y < pitch.goal_top + 5.0:
            lines += [(x, math.pi), (pitch.width - x, 0.0)]
        distance, outward = min(lines)
        if self._draw(tick, pid, "over_the_line") >= 0.9 * (1.0 - (distance / LINE_ZONE) ** 2):
            return angle
        return outward + math.radians(45.0) * math.sin(angle)

    def poked_out(self, spot: tuple[float, float], pid: str, tick: int) -> tuple[float, float] | None:
        """Velocity of a ball that `pid` wins near a sideline but only knocks into touch."""
        height = self._pitch().height
        distance = min(spot[1], height - spot[1])
        if self._draw(tick, pid, "poked_out") >= POKED_OUT * (1.0 - distance / LINE_ZONE):
            return None
        turn = math.radians(90.0) * (self._draw(tick, pid, "poked_out_angle") - 0.5)
        pace = self._dt * (8.0 + 0.5 * distance + 4.0 * self._draw(tick, pid, "poked_out_pace"))
        outward = -1.0 if spot[1] < height / 2.0 else 1.0
        return math.sin(turn) * pace, outward * math.cos(turn) * pace

    def _redirect(self, ball: BallState, velocity: tuple[float, float, float], tick: int) -> None:
        self._store_ball(BallState(ball.x, ball.y, ball.z, *velocity))
        self._touched(tick)

    def _aerial_duel(self, path: list[BallState], contenders: list[tuple[int, float, str]],
                     on_pitch: dict, tick: int) -> dict | None:
        """One player wins the ball in the air and heads it (or a keeper claims it)."""
        best = None
        for index, distance, pid in contenders:
            p = on_pitch[pid]
            power = 0.5 * (p["strength"] + p["jumping"])
            power = 1.3 * (power + p["save"]) if p["role"] == "GK" else power + 0.5 * p["heading"]
            # At the limit of his reach a player only just gets something on it.
            spare = max(0.0, min(1.0, (self._reach(p) - path[index].z) / COMFORTABLE_MARGIN))
            score = (power * (0.2 + 0.8 * spare) * self.are._injury_factor(p) * self.balance(pid)
                     * (1.0 - 0.4 * distance / AERIAL_RANGE)
                     * (0.4 + self._draw(tick, pid, "aerial")))
            own_x = self._pitch().width - self._opponent_goal_x(p["team"])
            if p["role"] != "GK" and abs(path[index].x - own_x) < DANGER_DEPTH:
                score *= AERIAL_DEFENCE
            # Whoever stands where the ball comes down is in the way of the man behind him (issue #329).
            spot = (path[index].x, path[index].y)
            boxed = max((contact.in_the_way(on_pitch[o]["position"], p["position"], spot)
                         * min(1.5, self._hold_off(on_pitch[o], p))
                         for _, _, o in contenders if on_pitch[o]["team"] != p["team"]), default=0.0)
            score *= 1.0 - BOXED_OUT * boxed
            if best is None or score > best[0]:
                best = (score, index, pid)
        _, index, pid = best
        # Whoever goes up right behind another has to get over him, with his arms or on his back. Behind is where the ball does not come from.
        came = (path[0].x - 3.0 * path[0].vx * self._dt, path[0].y - 3.0 * path[0].vy * self._dt)
        for on, near in on_pitch.items():
            if near["team"] == on_pitch[pid]["team"] or "GK" in (near["role"], on_pitch[pid]["role"]) or math.dist(near["position"], on_pitch[pid]["position"]) > CLIMB_RANGE:
                continue
            for by, over in ((pid, on), (on, pid)):
                way = contact.in_the_way(on_pitch[over]["position"], on_pitch[by]["position"], came)
                if way > 0.0:
                    self.climbs.append((by, over, way))
        ball, player = path[index], on_pitch[pid]
        rating = (player["save"] if player["role"] == "GK" else player["heading"])
        speed = ball.speed * self._dt
        clean = rating / (rating + 2.5 * speed * speed)
        # A header is a matter of timing; two hands seldom miss a ball that they get to.
        sure = 0.7 if player["role"] == "GK" else 0.35
        if self._draw(tick, pid, "aerial_contact") >= sure + (1.0 - sure) * clean:
            return None
        if player["role"] == "GK":
            return self._punch(ball, pid, player, on_pitch, tick) or {"event": "controlled", "by": pid, "ball": ball.copy()}
        goal_x = self._opponent_goal_x(player["team"])
        pitch = self._pitch()
        # In front of his own goal he heads it away in good time.
        in_front = pitch.width - abs(goal_x - ball.x) < DANGER_DEPTH
        close = DANGER_RADIUS if in_front else HEADER_DUEL_RADIUS
        rivals = [p for p in on_pitch.values() if p["team"] != player["team"]
                  and math.hypot(p["position"][0] - ball.x, p["position"][1] - ball.y) < close]
        centre_y = (pitch.goal_bottom + pitch.goal_top) / 2.0
        to_goal = math.hypot(goal_x - ball.x, centre_y - ball.y)
        wish = self.are._touches.get(pid)
        if isinstance(wish, Shoot):
            return self._header_at_goal(ball, pid, player, goal_x, pitch, to_goal, tick, wish, self._awkward(ball, player, on_pitch))
        if isinstance(wish, Clear):
            return self._defensive_header(ball, pid, player, goal_x, centre_y, tick, wish)
        if isinstance(wish, Pass):
            return self._flick_on(ball, pid, player, on_pitch, tick, wish)
        if to_goal < HEADER_SHOT_RANGE and abs(goal_x - ball.x) > 1.0:
            return self._header_at_goal(ball, pid, player, goal_x, pitch, to_goal, tick, None, self._awkward(ball, player, on_pitch))
        own_side = abs(ball.x - goal_x) > pitch.width * 2.0 / 3.0
        if own_side and rivals:
            return self._defensive_header(ball, pid, player, goal_x, centre_y, tick)
        if not rivals and self._draw(tick, pid, "ball_control") < clean:
            return {"event": "controlled", "by": pid, "ball": ball.copy()}
        return self._flick_on(ball, pid, player, on_pitch, tick)

    def _punch(self, ball: BallState, pid: str, player: dict, on_pitch: dict, tick: int) -> dict | None:
        """With others at his shoulder or at the end of his reach a keeper gets rid of a high ball with his fists: out to the side."""
        crowd = sum(1 for o, p in on_pitch.items() if o != pid and math.dist(p["position"], (ball.x, ball.y)) < PUNCH_ROOM)
        spare = max(0.0, min(1.0, (self._reach(player) - ball.z) / COMFORTABLE_MARGIN))
        holds = max(0.05, min(1.0, 0.75 + 0.02 * player["save"] + 0.2 * spare - 0.28 * crowd))
        if self._draw(tick, pid, "punch") < holds:
            return None
        pitch = self._pitch()
        out = 0.0 if self._opponent_goal_x(player["team"]) > pitch.width / 2.0 else math.pi
        side = 1.0 if ball.y >= (pitch.goal_bottom + pitch.goal_top) / 2.0 else -1.0
        aside = side * math.radians(20.0 + 45.0 * self._draw(tick, pid, "punch_side"))
        angle = aside if out == 0.0 else math.pi - aside
        pace = 9.0 + 0.35 * player["strength"]
        self._redirect(ball, (math.cos(angle) * pace, math.sin(angle) * pace, 5.0), tick)
        self._ricochet = True
        return {"event": "parried", "by": pid, "push_wide": False, "punch": True}

    def _awkward(self, ball: BallState, player: dict, on_pitch: dict) -> float:
        """How much harder this ball is to head than one he meets alone and in good time: 1 or more."""
        nearest = min((math.hypot(p["position"][0] - ball.x, p["position"][1] - ball.y)
                       for p in on_pitch.values() if p["team"] != player["team"]), default=HEADER_ROOM)
        stretched = 1.0 - max(0.0, min(1.0, (self._reach(player) - ball.z) / COMFORTABLE_MARGIN))
        return 1.0 + HEADER_PRESSED * max(0.0, 1.0 - nearest / HEADER_ROOM) + HEADER_STRETCHED * stretched

    def _header_at_goal(self, ball: BallState, pid: str, player: dict, goal_x: float, pitch: Pitch,
                        distance: float, tick: int, wish: Shoot | None = None, awkward: float = 1.0) -> dict:
        spread = 1.0 - (2.0 * player["heading"] + player["skill"]) / 75.0
        side = (self._draw(tick, pid, "header_side") - 0.5) * 2.0 * awkward
        up = self._draw(tick, pid, "header_height")
        centre_y = (pitch.goal_bottom + pitch.goal_top) / 2.0
        half = (pitch.goal_top - pitch.goal_bottom) / 2.0
        # A short match helps a header much less than a shot with the foot (see engine._finishing()): in real matches one header in nine goes
        # in, and there is no time to pick a corner.
        strays = self.are._helps_to_aim(distance) ** -HEADER_HELPED
        target = (goal_x, centre_y + side * (0.8 * half + strays * (0.2 + 0.5 * spread) * distance))
        aim = up * awkward * (0.66 * pitch.crossbar + strays * (0.05 + 0.3 * spread) * distance)
        if wish is not None:
            # He picks his spot; how close he comes to it is a matter of ability and distance.
            turn = max(-1.2, min(1.2, math.atan2(centre_y - ball.y, abs(goal_x - ball.x))
                                 + math.copysign(1.0, goal_x - ball.x) * math.radians(wish.angle)))
            target = (goal_x, ball.y + math.tan(turn) * abs(goal_x - ball.x)
                      + side * (0.15 * half + strays * (0.2 + 0.5 * spread) * distance))
            if wish.height is not None:
                aim = max(0.0, min(pitch.crossbar, wish.height)) + (up - 0.42) * awkward * (0.5 + strays * (0.1 + 0.6 * spread) * distance)
        speed = 12.0 + 0.25 * player["strength"]
        vx, vy, vz = kicks.shot_velocity((ball.x, ball.y), target, 0.0, speed)
        # The solver starts on the ground; a header starts at head height.
        vz += (aim - ball.z) * speed / max(1.0, distance)
        self._redirect(ball, (vx, vy, vz), tick)
        return {"event": "header", "by": pid, "kind": "Shoot", "distance": distance,
                "contact": ball.z}

    def _defensive_header(self, ball: BallState, pid: str, player: dict, goal_x: float,
                          centre_y: float, tick: int, wish: Clear | None = None) -> dict:
        speed = 9.0 + 0.3 * player["strength"]
        if wish is not None:
            error = math.radians(50.0) * (self._draw(tick, pid, "header_side") - 0.5) * (1.4 - player["heading"] / 20.0)
            heading = self._away(player, wish) + error
            self._redirect(ball, (math.cos(heading) * speed, math.sin(heading) * speed, 5.0), tick)
            return {"event": "header", "by": pid, "kind": "Clear", "contact": ball.z}
        depth = self._pitch().width - abs(goal_x - ball.x)
        if self._draw(tick, pid, "header_behind") < 0.2 * (1.0 - depth / DANGER_DEPTH):
            heading = self._behind(ball, player["team"], pid, tick)
            self._redirect(ball, (math.cos(heading) * speed, math.sin(heading) * speed, 2.0), tick)
            return {"event": "header", "by": pid, "kind": "Clear", "contact": ball.z}
        upfield = 0.0 if goal_x > ball.x else math.pi
        # Head it away from the middle.
        outward = 1.0 if (ball.y >= centre_y) == (upfield == 0.0) else -1.0
        heading = upfield + outward * math.radians(15.0 + 60.0 * self._draw(tick, pid, "header_side"))
        self._redirect(ball, (math.cos(heading) * speed, math.sin(heading) * speed, 5.0), tick)
        return {"event": "header", "by": pid, "kind": "Clear", "contact": ball.z}

    def _away(self, player: dict, wish: Clear) -> float:
        """Direction of a clearance: upfield, turned so that a positive angle always leads to larger y."""
        turn = math.radians(wish.angle)
        return turn if self._opponent_goal_x(player["team"]) > 0.0 else math.pi - turn

    def _flick_on(self, ball: BallState, pid: str, player: dict, on_pitch: dict, tick: int,
                  wish: Pass | None = None) -> dict:
        """Head the ball where he wants, or to the nearest team-mate at least a few metres away."""
        options = sorted(
            (abs(math.hypot(p["position"][0] - ball.x, p["position"][1] - ball.y) - 8.0), other)
            for other, p in on_pitch.items() if p["team"] == player["team"] and other != pid)
        goal_x = self._opponent_goal_x(player["team"])
        target = (tuple(wish.target_pos) if wish is not None
                  else on_pitch[options[0][1]]["position"] if options else (goal_x, ball.y))
        dx, dy = target[0] - ball.x, target[1] - ball.y
        distance = max(1.0, math.hypot(dx, dy))
        error = (self._draw(tick, pid, "header_side") - 0.5) * 0.7 * (1.2 - player["heading"] / 20.0)
        heading = math.atan2(dy, dx) + error
        # Time to fall from head height decides the speed that lands it there.
        speed = min(12.0, distance / 0.95)
        self._redirect(ball, (math.cos(heading) * speed, math.sin(heading) * speed, 2.0), tick)
        return {"event": "header", "by": pid, "kind": "Pass", "target": target,
                "contact": ball.z}

    # ── goalkeeper ───────────────────────────────────────────────────

    def _keeper_facing(self, ball: BallState, pitch: Pitch, on_pitch: dict) -> str | None:
        """The keeper who must stop this ball: it is on its way into the goal."""
        if ball.speed < 1.0 or abs(ball.vx) < 0.5:
            return None
        goal_x = pitch.width if ball.vx > 0 else 0.0
        if abs(goal_x - ball.x) > 45.0:
            return None
        ahead, surface = ball.copy(), self._surface
        for _ in range(400):
            x, y, z = ahead.x, ahead.y, ahead.z
            step(ahead, STEP, surface)
            leaves = self._left_pitch(BallState(x, y, z), ahead, pitch) if self._outside(ahead, pitch) else None
            if leaves:
                if leaves != "goal":
                    return None
                side = "team_a" if abs(self.gsm.state.field["team_a_goal_x"] - goal_x) < 1e-6 else "team_b"
                return next((pid for pid, p in on_pitch.items()
                             if p["team"] == side and p["role"] == "GK"), None)
            if ahead.speed < 0.2:
                return None
        return None

    @staticmethod
    def _closest_to_keeper(path: list[BallState], keeper: tuple[float, float],
                           leaves: str | None) -> int | None:
        """Index where the ball passes the keeper, or None if that is later."""
        distances = [math.hypot(b.x - keeper[0], b.y - keeper[1]) for b in path]
        nearest = min(range(len(path)), key=distances.__getitem__)
        if nearest == len(path) - 1 and leaves is None:
            return None
        # Already past him and out of reach: only the line is left.
        if nearest == 0 and distances[0] > KEEPER_FULL_STRETCH:
            return len(path) - 1 if leaves else None
        return nearest

    def _keeper_save(self, ball: BallState, keeper: str, player: dict, tick: int,
                     crossing: bool) -> dict | None:
        """Can he get there in time, and does he hold it?"""
        self._save_tried = True
        if self._penalty == "goal":
            return None
        rating = ((2.0 * player["save"] + player["skill"]) / 3.0
                  * self.are._health_factor(player))
        kx, ky = player["position"]
        (vx, vy), away_from = self._keepers[1].get(keeper, ((0.0, 0.0), 99.0))
        gap = math.hypot(ball.x - kx, ball.y - ky)
        wrong = max(0.0, -(vx * (ball.x - kx) + vy * (ball.y - ky)) / gap) if gap > 0.3 else 0.0
        late = min(0.25, KEEPER_NOT_SET * math.hypot(vx, vy) + KEEPER_WRONG_FOOTED * wrong)
        reaction = KEEPER_REACTION - KEEPER_QUICKER * (rating - KEEPER_ORDINARY)
        elapsed = max(0.0, (tick - self._touch_tick) * self._dt - reaction - late - 0.5 * self._surprise)
        height, middle = player["height_cm"] / 100.0, ball.z + BALL_RADIUS
        big = max(0.0, 1.0 - away_from / KEEPER_SPREADS) * max(0.0, 1.0 - math.hypot(vx, vy) / 3.0)
        reach = limbs.save(height, middle, body.jump_height(player["jumping"]), elapsed,
                           KEEPER_DIVE_TAKES - KEEPER_SPRING * (rating - KEEPER_ORDINARY), big)
        margin = reach - gap
        pace = ball.speed / 10.0
        chance = 0.0
        if margin >= 0.0:           # what his hands do not get to is no save, however lucky he is
            clean = min(1.0, 0.65 + 0.025 * rating)          # a poor one drops or misjudges a ball he has his hands at
            chance = clean * (0.6 + 0.4 * min(1.0, margin / KEEPER_SURE)) * rating / (rating + self.save_difficulty(pace) * self.surprise(elapsed))
        if self._penalty is None:
            # He saves as a real one does. In a short match he gives a little of what he would have to stretch for; a ball
            # that comes at him he has in every match.
            easier = max(0.1, self.are._finishing()) ** (KEEPER_GIVES * max(0.0, min(1.0, gap - 0.5)))
            chance = chance / (chance + (1.0 - chance) * easier)
        if self._penalty == "saved":
            chance = 1.0
        draw = self._draw(tick, keeper, "goalkeeper_save")
        if draw >= chance:
            return None
        if math.hypot(ball.x - kx, ball.y - ky) > DIVE_DISTANCE:
            self._shaken[keeper] = [round(DIVE_SECONDS / self._dt), True]      # he has to get up again, with the ball or without
        hold = self.are._gk_caught_share() * max(0.2, min(1.4, 1.35 - 0.35 * pace + 0.2 * margin))
        if self._penalty == "saved":
            hold = set_pieces.PENALTY_HELD_SHARE
        if draw < chance * hold:
            self._penalty = None
            return {"event": "caught", "by": keeper}
        pitch = self._pitch()
        centre_y = (pitch.goal_bottom + pitch.goal_top) / 2.0
        near_post = min(1.0, abs(ball.y - centre_y) / (pitch.goal_top - centre_y))
        away = 1.0 if kx < pitch.width / 2.0 else -1.0
        push_wide = self._draw(tick, keeper, "save_block_oob") < 0.5 + 0.4 * near_post
        turn = self._draw(tick, keeper, "save_block_angle")
        side = 1.0 if ball.y >= centre_y else -1.0
        if push_wide:
            # Round the post: sideways, hardly slowed towards the line.
            post_y = pitch.goal_top + 1.0 if side > 0 else pitch.goal_bottom - 1.0
            run = max(0.6, abs(ball.x - (0.0 if away > 0 else pitch.width)))
            pace_out = 7.0 + 4.0 * turn
            dx, dy = -away * run, post_y - ball.y
            scale = pace_out / math.hypot(dx, dy)
            velocity = (dx * scale, dy * scale, 1.0)
        else:
            out = max(4.0, ball.speed * self.are._gk_block_speed_factor())
            # To the side, not in front of the next striker: the better he is the more surely.
            sideways = side * (0.5 + 0.025 * rating) + (turn - 0.5) * math.radians(150.0 - 5.0 * rating)
            angle = sideways if away > 0 else math.pi - sideways
            velocity = (math.cos(angle) * out, math.sin(angle) * out, 1.5)
        spot = ball.copy()
        if crossing:
            spot.x += away * 0.3
        self._redirect(spot, velocity, tick)
        self._ricochet = True
        return {"event": "parried", "by": keeper, "push_wide": push_wide}

    @staticmethod
    def surprise(elapsed: float) -> float:
        """Share of a shot's pace that still beats a keeper who had time to see it.

        1 for shots from close range, falling with the time since the kick
        (after his reaction): about 0.5 from 20 m and 0.3 from 30 m.
        """
        return min(1.0, (KEEPER_FULL_VIEW / max(elapsed, 1e-6)) ** 1.5)

    @staticmethod
    def save_difficulty(pace: float) -> float:
        """Rating points a shot of `pace` (tens of m/s) takes off the keeper."""
        return 0.4 * pace * pace

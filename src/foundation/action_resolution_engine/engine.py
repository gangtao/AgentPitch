"""Action Resolution Engine — 7-phase tick orchestrator.

Implements the Feature-layer integration hub that coordinates GameStateManager,
Player Movement System, Ball Physics System, Sandbox, and FallbackHandler to
resolve one simulation tick through 7 phases per ADR-0009.

This story implements only the class scaffold + Phase 1 (snapshot collection).
Stories 002-008 will add the remaining phases.
"""

from __future__ import annotations
import logging
import math
from dataclasses import replace
from typing import Any

from src.core.player_movement_system import compute_move_result
from src.foundation.action import Clear, Hold, Move, Pass, Shoot, Substitute, Tackle, Take
from src.foundation.action_resolution_engine import advantage, set_pieces
from src.foundation.action_resolution_engine.physics3d import FLAIR_DUEL, HARRIED, Physics3D
from src.foundation.sandbox import ExecutionStatus
from src.foundation.simulation_utils import hash_01
from src.core.physics.players import kick_power, rating_for, top_speed
from src.core.injury_model import (
    CHALLENGE_FORCE, NONE, SPRINT_SPEED, performance_factor, roll_injury, vulnerability,
)

logger = logging.getLogger(__name__)

# Weight of the keeper's rating when an opponent runs into the goal with the ball
# at his feet. Shots are saved by reaction time and reach (physics3d.py).
GK_SAVE_WEIGHT = 1.2

# Issue #38 (IFAB Law 12/13/14) — foul-system constants. Geometry matches
# the real FIFA pitch (and the UI markings in static/app.js): penalty area
# 16.5 u deep, penalty mark 11.0 u from the goal line. The offensive rating
# weights tackle effectiveness: ±15% at the rating extremes.
PENALTY_AREA_DEPTH = 16.5
# How long a keeper may keep the ball in his hands (Law 12 since 2025).
HANDS_SECONDS = 8.0
PENALTY_MARK_DIST = 11.0
OFFENSIVE_TACKLE_WEIGHT = 0.15
# A duel this soon after a player got the ball is a challenge at his first touch, not a take-on.
FIRST_TOUCH_SECONDS = 0.5
# Even the best do not place a ball they hit without controlling it to the centimetre.
FIRST_TIME_LEAST = 0.06
# How much harder it is to pass a ball as it comes: always, per 10 m/s of its pace, per metre of its height, and when it
# has to go on behind him instead of back to where it came from. For the best it counts half, for a poor player one and a half times.
FIRST_TIME_HARDER, FIRST_TIME_PACE, FIRST_TIME_HEIGHT, FIRST_TIME_TURN = 0.15, 0.3, 0.4, 0.35

# Issue #30 — opponents' minimum distance at restarts that had no exclusion
# zone before walk-in restarts (Law 17 corners, Law 15 throw-ins).
CORNER_EXCLUSION_RADIUS = 9.15
THROW_IN_EXCLUSION_RADIUS = 2.0
# Law 15: the thrower has both feet on the touchline or outside. He stands so far behind it, and his hands let the ball go so far in
# front of it.
THROW_IN_OUTSIDE, THROW_IN_INSIDE = 0.45, 0.15
# Law 8: everyone else stays 4 m away from a dropped ball (issue #102).
DROPPED_BALL_EXCLUSION_RADIUS = 4.0
# A walking restart taker this close to the ball has arrived.
RESTART_ARRIVAL_RADIUS = 0.5
MEANS_IT = 0.5                # seconds within which he has to be at a ball that he kicks in his stride; so long the kick is settled
STRIDE_SHOT, STRIDE_PASS = 5.0, 3.5     # metres a second: faster than that he does not arrive at a ball he wants to strike, if he need not
NOT_HIS = 3.8                 # further away than that he was given the ball without having played it
PUT_AT_THE_BALL = 0.9         # metres: a taker further away than this has not come by himself and is put there
RESTART_STUCK_TICKS = 10
BALL_COMES_TICKS = 40          # so much longer everybody waits for a ball that is on its way back
NEW_BALL_TICKS = 20            # a ball that has left the pitch is not fetched: by now a ball boy has rolled in another one
TAKER_LAYS_IT = 4.0            # metres from its place: from there the taker brings the ball himself
BALL_ROLLS_ON = 8              # ticks after the whistle before somebody bothers to bring the ball back
# With time before the kick the taker waits this far behind the ball, and starts his run this long before it.
RUN_UP = 2.5
# Condition (of 100) that an ordinary match costs a player of stamina 14 per second of the reference
# length, a sixth of it in all, and the speed (m/s, root of the mean square) of an ordinary match.
TIRING = 0.028
USUAL_PACE = 3.3
RUN_UP_TICKS = 8
BRAKING = 7.0            # m/s² of a man who runs and has to stop
# How long a man who was fouled stays down.
DOWN_SECONDS = 1.5
RESTART_GRACE_TICKS = 100
# A man on the ball who moves slower than this (m/s) shields it: he does not take anybody on.
TAKE_ON_SPEED = 2.0
# Getting a toe to the ball is easier than keeping it: half of all real take-ons fail.
POKE = 1.15
# An opponent this close puts the player on the ball under pressure.
PRESSURE_RADIUS = 3.0
# What a point of composure above his other skills is worth with an opponent on him: when he passes, and when he shoots.
CALM_PASS = 0.09
CALM_SHOT = 0.03
# So close (m) to the man with the ball it is worth asking whether somebody gets a foot to it.
DUEL_RANGE = 2.6
# Who tackles throws himself into it: so much further (m) his foot gets than that of one who only pokes at the ball.
LUNGE = 0.2
# A keeper who has won the ball at a man's feet has it in his arms once it is this near (m).
GATHERED = 1.0
# Who goes in from this near (m) and has the man between himself and the ball by this much (0 to 1), hits the man if he misses the ball.
CONTACT = 1.2
FROM_BEHIND = 0.7
# Issue #135 — a pass of this length has the full error, and
# an opponent closer than this to the passer adds to it.
PASS_ERROR_REFERENCE = 25.0
# How fast the error of a kick shrinks with the rating (8 misses by three times as much as 18), its
# size for an ordinary player, and the worst pass compared with his usual one times two.
KICK_CONTRAST = 1.2
KICK_ERROR = 1.8
PASS_WORST = 2.2
# The same for shots: the error of a perfect shooter, and what a man without any gift for it adds.
SHOT_ERROR, SHOT_ERROR_POOR = 0.45, 1.1


def kick_spread(skill: float) -> float:
    """How far a kick goes astray for this rating: 0 for a perfect one."""
    return KICK_ERROR * max(0.0, 1.0 - skill / 20.0) ** KICK_CONTRAST


def shot_spread(skill: float) -> float:
    """How far a shot goes astray: hit with all he has, it is never as sure as a pass, not even from the best."""
    return SHOT_ERROR + SHOT_ERROR_POOR * max(0.0, 1.0 - skill / 20.0) ** KICK_CONTRAST


def pass_miss(draw: float) -> float:
    """Most passes are nearly right and a few go badly wrong. `draw` is from 0 to 1, the mean about 0.5."""
    return min(PASS_WORST, -0.5 * math.log(1.0 - 0.9999 * draw))


# How much easier scoring is at the reference length, and how that changes with the length.
FINISHING = 90.0
FINISHING_BY_LENGTH = 3.0
# From this length of the pitch (metres) on shots are helped, and at the other one as much as FINISHING says.
SMALL_LENGTH, FULL_LENGTH = 60.0, 105.0
# Shots from here (metres) get all of that help, and from there on hardly any.
CLOSE_IN, FAR_OUT = 12.0, 26.0
PASS_PRESSURE_RANGE = 3.0
# Clearance flight distance (u) = base + per_power * power: 28 u to 50 u.
CLEAR_BASE_DISTANCE = 20.0
CLEAR_DISTANCE_PER_POWER = 1.5
CLEAR_MAX_ANGLE_SPREAD = 0.35


CONTACT_FOUL_RANGE = 3.0      # m from the ball; a bump further away is nobody's business
# Whoever keeps his head commits a tenth of the fouls less for every point above this.
ORDINARY_TEMPER = 13
CLIMBS = 0.3           # chance that a man who goes up right behind another is whistled for it: a seventh of all fouls are in the air
SHOVES_IN_HIS_BOX = 0.5     # the same on the ground, where there is less to see
IN_HIS_OWN_BOX = 0.15  # there a defender keeps his arms down, and the referee wants to be sure
# Whoever has just lost the ball is caught on the wrong foot: so long (seconds) he can only run, less for each point of anticipation.
WRONG_FOOT, READS_IT = 0.95, 0.02
LETS_HIM_GO = 0.12     # fouls of a beaten defender who did not tackle, compared with one who did


def _force(tackle: Any) -> float:
    """How hard a tackle is, within what is possible."""
    return max(0.2, min(1.5, tackle.force)) if _is_finite_number(tackle.force) else 1.0


def _challenge_risk(defender: dict, carrier: dict, rate: float, cover: float | None = None) -> float:
    """How easily a challenge becomes a foul, 1.0 on average.

    From behind the man is between the defender and the ball; from the front the
    ball comes first. `cover` says how far the man is in between, 0 to 1, if he has the ball.
    Whoever arrives fast cannot pull out, and nobody can who is still a step away.
    """
    v, w = ([rate * c for c in p.get("velocity") or (0.0, 0.0)] for p in (carrier, defender))      # m/s
    away = (defender["position"][0] - carrier["position"][0], defender["position"][1] - carrier["position"][1])
    speed, reach = math.hypot(v[0], v[1]), math.hypot(*away)
    front = 0.0
    if speed > 0.5 and reach > 0.05:
        front = (away[0] * v[0] + away[1] * v[1]) / (speed * reach) * min(1.0, speed / 3.0)
    if cover is not None:
        front = 0.65 - 1.5 * cover
    lunge = math.hypot(w[0] - v[0], w[1] - v[1])
    return (1.0 - 0.6 * front) * (0.7 + 0.1 * min(lunge, 9.0)) * (0.75 + 0.2 * min(reach, 2.5))


def _player_available(player: Any) -> bool:
    """True if a GSM player record belongs to someone currently on the pitch."""
    return isinstance(player, dict) and not player.get("sent_off", False)


def expected_goals(distance: float, mouth_angle: float) -> float:
    """Chance quality of a shot from its distance and the visible goal angle.

    A logistic curve fitted to 1,500 simulated shots, so that expected and
    scored goals agree. About 0.19 from the penalty spot, 0.09 at the edge of
    the area and 0.03 from 25 u, close to reported open-play values.
    """
    logit = -1.45 - 0.0925 * distance + 1.56 * mouth_angle
    return 1.0 / (1.0 + math.exp(-logit))


def _is_finite_number(value: Any) -> bool:
    """True only for a real, finite int/float.

    Action fields originate in untrusted, LLM-generated sandbox code and may be
    any type (e.g. a (dx, dy) tuple mistakenly passed as a scalar angle). Guard
    numeric validation with this before math.isfinite(), which raises TypeError
    on non-real inputs. bool is excluded — it is not a meaningful coordinate.
    """
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


class ActionResolutionEngine:
    """GDD Rule 1 — stateless 7-phase tick orchestrator.

    The Action Resolution Engine (ARE) is the central coordinator that orchestrates
    all gameplay systems to resolve one simulation tick. It follows a stateless
    design where no tick-level data persists between resolve_tick() calls.

    The ARE implements ADR-0009's 7-phase resolution order:
    1. Snapshot collection (this story)
    2. Player action generation (story 002)
    3. Action validation (story 003)
    4. Player movement (story 004)
    5. Ball physics (story 005)
    6. Goal detection (story 006)
    7. Phase transitions (story 007)

    Each phase operates on the snapshot from Phase 1, maintaining consistency
    throughout the tick resolution process.
    """

    def __init__(self, gsm: Any, pms: Any, sandbox: Any, fallback_handler: Any) -> None:
        """Initialize Action Resolution Engine with injected dependencies.

        Args:
            gsm: GameStateManager instance for state access and mutations
            pms: Player Movement System for computing movement results
            sandbox: Sandbox for safe LLM code execution
            fallback_handler: FallbackHandler for handling execution failures
        """
        self.gsm = gsm
        self.pms = pms
        self.sandbox = sandbox
        self.fallback_handler = fallback_handler
        self._hands_since = 0
        # Tracks the most-recent player to Pass or Shoot — used for goal
        # attribution when the ball later crosses the goal line. Per the
        # ADR-0015 amendment (2026-04-22) this no longer blocks pickup;
        # the unified per-player cooldown handles that role.
        self._last_ball_action_pid: str | None = None
        # Tick-local state variables
        self._ball_just_passed = False
        self._cooldown_blocked: dict[str, str] = {}
        self._gathers: str | None = None        # the keeper who is pulling in a ball he has won at a man's feet
        self._dribble_records: dict[str, dict] = {}
        self._lost_it: dict[str, int] = {}          # who had the ball taken off him, and when
        self._last_touching_team: str | None = None
        self._comes_on: dict[str, int] = {}      # substitutes at the touchline, and the tick in which they may run on
        # After a whistle: where the ball has to go back to, who fetches it, and whether it is on its way.
        self._ball_back: dict[str, Any] | None = None
        self._down: dict[str, int] = {}      # who has been brought down, and until which tick
        # Law 5: the foul after which the referee has let play go on and still waits, and the cards
        # he has to show when play stops: (player, card).
        self._advantage: dict[str, Any] | None = None
        self._cards_due: list[tuple[str, str, int, str | None]] = []      # who, which, not before this tick, for the foul on whom if play stopped for it
        # Issue #31 (IFAB Law 11): player ids flagged in an OFFSIDE POSITION
        # at the moment of the most recent Pass. Persists across ticks while
        # the pass travels; the offence fires in Phase 7 only if a flagged
        # player is the one who controls the ball. Cleared on any touch,
        # restart, or possession change.
        self._offside_pids_at_pass: set[str] = set()
        # Law 11 exemption: no offside directly from a goal kick, throw-in,
        # or corner. _apply_oob_restart records the kicker here; their next
        # Pass skips the offside snapshot, then the marker clears.
        self._restart_kick_pid: str | None = None
        # Issue #38 (Law 13): pending free-kick taker as (pid, awarded_tick),
        # or None. While set, that player must put the ball in play with
        # Pass/Shoot (Move blocked, opponents cannot tackle them); past
        # restart_auto_kick_ticks the engine auto-passes for them.
        # Set by foul and offside free kicks; cleared on the kick or any
        # possession change. Persists across ticks while the kick is pending.
        self._pending_kick: tuple[str, int] | None = None
        # Issue #30: a restart whose taker is still running to the ball.
        # Keys: kicker, spot, tick, offside_exempt. The ball is dead (nobody
        # can control it) until the taker arrives and _pending_kick is set.
        self._restart_walk: dict[str, Any] | None = None
        # Issue #30: (spot, team that must retreat, radius), active from the
        # award of a restart until the kick is taken.
        self._blocked_by: tuple[str | None, str | None] = (None, None)      # whose kick was blocked last, and by whom
        self._restart_exclusion: tuple[tuple[float, float], str, float] | None = None
        # Issue #169: defender -> spot in the wall, until the free kick is taken.
        # What the waiting restart is: type, team, spot. Strategies see it as `restart`.
        self._restart: dict[str, Any] | None = None
        self._new_taker: str | None = None
        # What players want to do with the ball if it reaches them this tick (Move.touch).
        self._touches: dict[str, Any] = {}
        # The kick he has made up his mind to while the ball still rolls in front of him: who, which, until when, for whom and where that man was.
        self._meant: tuple[str, Any, int, str | None, tuple[float, float]] | None = None
        self._states: dict[str, dict] = {}     # what each player knew about himself this tick, until everybody has moved
        # Set by the tick engine while play is stopped: whom each team can bring on.
        self.benches: dict[str, dict | None] = {}
        # Who asked to come off this tick → the man who shall replace him, or None.
        self.substitution_requests: dict[str, str | None] = {}
        # Issue #170: a penalty that is being prepared: taker, keeper, goal_x.
        self._penalty: dict[str, Any] | None = None
        # Distance of the most recent shot; None when the ball in play is no shot.
        self._last_shot_distance: float | None = None
        self.physics = Physics3D(self)

    def resolve_tick(self, tick: int, history: list[dict]) -> dict[str, dict]:
        """Resolve one simulation tick through 7-phase orchestration.

        This is the only public method of the Action Resolution Engine. It coordinates
        all gameplay systems to advance the simulation state by exactly one tick.

        Phase 1 (this story): Collect the tick snapshot from GameStateManager
        Phases 2-7 (future stories): Player actions, validation, movement, ball physics,
        goal detection, and phase transitions.

        Args:
            tick: Current simulation tick number
            history: List of previous tick snapshots for context

        Returns:
            Dict mapping player_id to ActionRecord dict. Each ActionRecord contains:
                - action: str — the action taken ("Hold", "Move", "Pass", etc.)
                - result: str — execution result ("ok", "failed", "fallback")
                - tick: int — the tick this action was resolved

        Note:
            This implementation returns placeholder records until phases 2-7 are added.
            The tick-local state variables are initialized fresh each call to maintain
            statelessness between ticks.
        """
        # Tick-local state — initialized fresh each call (Rule 1 statelessness)
        self._ball_just_passed = False
        # NOTE: _last_touching_team is intentionally PERSISTENT across ticks
        # (initialised in __init__). The 2026-04-23 OOB-restart code reads it
        # to award throw-ins to the opposing team — resetting it per tick
        # made every restart attribute to the default fallback.
        # Per ADR-0015 (amended 2026-04-22): tracks pids whose Pass/Shoot/
        # Tackle was blocked by the unified cooldown so the action_record
        # can restore the LLM's intent name (otherwise it would show as
        # "Hold" after substitution). Replaces the old _last_ball_action_pid
        # mechanism — cooldown subsumes passer self-collect prevention.
        self._cooldown_blocked = {}

        self._new_taker = None

        # Issue #38 (Law 13): a pending free kick survives only while its
        # taker still holds the ball — any possession change (kickoff reset,
        # stalemate turnover, the kick itself) voids it.
        if self._pending_kick is not None:
            ball = getattr(self.gsm.state, "ball", None)
            live_cid = ball.get("carrier_id") if isinstance(ball, dict) else None
            if live_cid != self._pending_kick[0]:
                self._pending_kick = None

        # Phase 1: build snapshot once
        snap = self.gsm.build_tick_snapshot()
        self._void_stale_restart(snap)

        # Issue #38 (Law 8): a kickoff is a restart too — the kicker at the
        # center spot must put the ball in play with a kick, not dribble off
        # with it. Detected from the phase (every kickoff — match start,
        # post-goal, second half — passes through one KICK_OFF tick with the
        # kicker already carrying) instead of plumbing ARE state through the
        # Tick Engine's kickoff setup.
        self._arm_kickoff_restart(snap, tick)
        if snap.get("match_phase") == "kick_off":
            self._advantage = None
        cards = self._show_cards(snap, tick)
        if any(card["sent_off"] for card in cards):
            snap = self.gsm.build_tick_snapshot()

        self.physics.now = tick
        snap["ball"]["path"] = self.physics.ball_path(snap)

        # Phase 2: callback invocation + fallback routing
        actions: dict[str, Any] = {}
        failures: dict[str, dict] = {}

        pending_kicker = self._pending_kick[0] if self._pending_kick else None
        if self._restart_walk is not None:
            pending_kicker = self._restart_walk["kicker"]
        restart = {**self._restart, "taker": pending_kicker} if pending_kicker and self._restart else None
        for player in snap["players"].values():
            pid = player["player_id"]
            team = player["team"]

            # Build per-player game_state with my_player_id and my_team
            # injected. restart_kicker (issue #38, Laws 13/15/16/17) tells strategies
            # who must put the ball in play — that player's Move is blocked.
            game_state = {**snap, "my_player_id": pid, "my_team": team,
                          "restart_kicker": pending_kicker, "restart": restart,
                          "substitutions": self.benches.get(team)}
            player_state = self.gsm.build_player_state(pid)
            self._states[pid] = dict(player_state)
            result = self.sandbox.execute(pid, game_state, player_state, history)

            if result.status != ExecutionStatus.SUCCESS:
                # Route to fallback handler
                provider = self._provider_for_team(team)
                fr = self.fallback_handler.handle(result, pid, team, provider, tick)
                actions[pid] = fr.action
                failures[pid] = self._failure_details(result)
            else:
                # Use sandbox result action
                actions[pid] = result.action

        # Phase 3: Action validation + normalization (Story 003)
        # Pass `tick` per ADR-0015 so cooldown checks can compare against
        # gsm.get_last_action_tick(pid, action_type).
        self._choose_taker(actions, snap)
        self._watch_penalty_keeper(actions, snap)
        validated_actions, validation_reasons = self._validate_actions(actions, snap, tick)

        engine_moves = self._restart_moves(snap, actions, tick)
        for pid, (move, _) in engine_moves.items():
            validated_actions[pid] = move
            validation_reasons.pop(pid, None)
            self._cooldown_blocked.pop(pid, None)

        # Phase 4: Movement compute-all-then-commit + dribble contest (Story 004)
        self._resolve_phase4(validated_actions, snap, tick)
        self._states = {}
        self._advance_restart_walk(tick)

        # Phase 5: Ball action (Pass + Shoot resolution) (Story 005)
        # Phase 4 may have changed possession via dribble contests. Since GSM doesn't expose
        # get_carrier_id(), we find current carrier by checking who has has_ball=True after Phase 4.
        current_carrier = None
        for pid in snap["players"]:
            if self.gsm.state.players[pid]["has_ball"]:
                current_carrier = pid
                break

        ball_action_records = self._resolve_phase5(validated_actions, snap, tick, current_carrier)

        # Phase 6: Tackle resolution (Story 006)
        tackle_records = self._resolve_phase6(validated_actions, snap, tick)

        # Phase 7: Ball physics + offside + Goal attempt (Story 007)
        ball_physics_records, goal_records = self._resolve_phase7(snap, tick)

        # Convert validated actions to action records.
        action_records = {}
        for pid, action in validated_actions.items():
            record = {
                "action": type(action).__name__,
                "result": validation_reasons.get(pid, "ok"),
                "tick": tick
            }
            # Add effective_power for Pass/Shoot actions when capped
            if hasattr(action, 'power') and validation_reasons.get(pid) == "power_capped":
                record["effective_power"] = action.power
            # Issue #38 (Law 13): keep the auto-kick marker as a dedicated
            # key — the Phase 5 merge below overwrites `result` with "ok",
            # which would hide engine-forced kicks from the event log.
            if validation_reasons.get(pid) == "restart_auto_kick":
                record["restart_auto_kick"] = True
            # Per ADR-0015: cooldown-blocked actions were substituted with
            # Hold(). Keep action="Hold" (effective action) and surface the
            # LLM's intent as intended_action so the event log can distinguish
            # "system cooldown" from "blocked by opponent".
            if pid in self._cooldown_blocked:
                record["intended_action"] = self._cooldown_blocked[pid]
            if pid in engine_moves:
                record["engine_move"] = engine_moves[pid][1]
            if pid == self._new_taker:
                record["restart_taker"] = True
            action_records[pid] = record

        for pid, failure in failures.items():
            if pid in action_records:
                action_records[pid].update(failure)

        # Merge dribble records from Phase 4 (per-carrier outcome of any
        # dribble contest that fired during their move). The carrier's base
        # action stays "Move" — we add `dribble_result` + `dribble_target`
        # alongside, and the tick-engine classifier surfaces the event.
        for pid, drib_record in self._dribble_records.items():
            if pid in action_records:
                action_records[pid].update(drib_record)

        # Who stumbled or went down in this tick: nothing else in the recording shows it.
        for hit in self.physics.hits:
            action_records[hit["player"]]["knocked"] = "down" if hit["down"] else "stumble"
            action_records[hit["player"]]["knocked_by"] = hit["by"]

        # Merge ball action records from Phase 5
        for pid, ball_record in ball_action_records.items():
            action_records[pid].update(ball_record)

        # Merge tackle records from Phase 6. A foul (issue #38) adds a
        # synthetic "system" restart record that has no base action record —
        # create it like the Phase 7 merges below do.
        for pid, tackle_record in tackle_records.items():
            if pid not in action_records:
                action_records[pid] = {"action": "Hold", "result": "ok", "tick": tick}
            action_records[pid].update(tackle_record)

        self.physics.step_dead_ball()
        self._bring_the_ball_back(tick, action_records)

        # Merge ball physics records from Phase 7
        for pid, bp_record in ball_physics_records.items():
            if pid not in action_records:
                action_records[pid] = {"action": "Hold", "result": "ok", "tick": tick}
            action_records[pid].update(bp_record)

        # Merge goal records from Phase 7
        for pid, goal_record in goal_records.items():
            if pid not in action_records:
                action_records[pid] = {"action": "Hold", "result": "ok", "tick": tick}
            action_records[pid].update(goal_record)

        self._resolve_injuries(validated_actions, snap, tackle_records, action_records, tick)
        self._follow_advantage(snap, tick, action_records)
        if cards:
            action_records.setdefault("system", {"action": "Hold", "result": "ok", "tick": tick})["cards"] = cards

        # Stamina / health drain + recovery (added 2026-04-23). Runs
        # AFTER all phases so the formulas this tick used the players'
        # pre-tick health.
        self._apply_health_drain(snap, tick)

        return action_records

    @staticmethod
    def _failure_details(result: Any) -> dict:
        """What the match log says about a decide() call that failed."""
        status = getattr(result.status, "name", str(result.status))
        details = {"fallback_substituted": True, "failure_status": status}
        kind, message = getattr(result, "error_type", None), getattr(result, "error_message", None)
        if isinstance(kind, str):
            details["error"] = " ".join(f"{kind}: {message}".split())[:200] if message else kind
        return details

    def ball_out_of_play(self) -> tuple[tuple[float, float], float] | None:
        """Where a ball that has left the pitch is to be seen, or None."""
        if self.gsm.state.ball["carrier_id"] is not None:
            self.physics.clear_dead_ball()       # play has restarted
        return self.physics.dead_ball()

    def pause_tick(self) -> None:
        """One tick of the pause after a goal: the ball settles in the net and
        the players run out."""
        self.physics.step_dead_ball()
        self.physics.move_players({}, set(), self.gsm.build_tick_snapshot(), self._min_player_separation())

    def _validate_actions(self, actions: dict[str, Any], snap: dict, tick: int = 0) -> tuple[dict[str, Any], dict[str, str]]:
        """GDD Rule 5 — per-action-type validation/normalization.

        Per ADR-0015 (amended 2026-04-22): unified per-player cooldown.
        Pass/Shoot/Tackle on cooldown are substituted with Hold() and the
        player_id is added to self._cooldown_blocked so the action_record
        can restore the intended action type. Pass/Shoot/Tackle that survive
        validation record the cooldown via gsm.record_action_cooldown(pid, tick).

        Args:
            actions: Dict mapping player_id to Action objects from Phase 2
            snap: Game state snapshot from Phase 1
            tick: Current tick (for cooldown comparisons). Default 0 for
                backward compatibility with tests that pre-date ADR-0015.

        Returns:
            Tuple of (validated_actions, validation_reasons) where:
            - validated_actions: Dict mapping player_id to validated Action objects
            - validation_reasons: Dict mapping player_id to reason string for logging
        """
        validated: dict[str, Any] = {}
        reasons: dict[str, str] = {}
        carrier_id = snap["ball"].get("carrier_id")

        # Build player lookup for strength and team info
        # Since the snapshot players dict doesn't include strength, we need to get it
        # via build_player_state for each player as needed
        players_by_id = {p["player_id"]: p for p in snap["players"].values()}

        # Pids to record on successful Pass/Shoot/Tackle. Collected here,
        # applied at end of validation (intent-based pacing — the cooldown
        # clock starts when the player attempts the action, regardless of
        # whether downstream phases succeed).
        to_record_cooldowns: list[str] = []
        self._touches = {}
        self.substitution_requests = {}

        for pid, action in actions.items():
            player_record = players_by_id[pid]
            if self._meant is not None and pid == self._meant[0]:
                action = self._as_he_meant(action, carrier_id, tick)

            # Issue #38 (Law 13): the pending free-kick taker must put the
            # ball in play with Pass or Shoot — running with the ball is not
            # part of a free kick. Move/Tackle/zero-intent are substituted
            # with Hold; past restart_auto_kick_ticks of stalling the
            # engine kicks for them (pass to the nearest teammate) so a
            # strategy unaware of the rule never deadlocks into the
            # stalemate turnover (which would hand the ball to the team
            # that committed the foul).
            pending = self._pending_kick
            is_pending_kicker = pending is not None and pid == pending[0]
            if is_pending_kicker and self._penalty is not None:
                # Where it goes is up to the taker. If he does not shoot, chance decides for him.
                aimed = isinstance(action, Shoot) and _is_finite_number(action.angle)
                if aimed or tick - pending[1] >= self._restart_auto_kick_ticks():
                    self._penalty["angle"] = action.angle if aimed else None
                    validated[pid] = Shoot(angle=0.0, power=20)
                else:
                    validated[pid] = Hold()
                continue
            if is_pending_kicker and not isinstance(action, (Pass, Shoot, Clear)):
                auto_after = self._restart_auto_kick_ticks()
                target_pos = (self._nearest_teammate_pos(pid, snap)
                              if tick - pending[1] >= auto_after else None)
                if target_pos is not None:
                    pstate = self.gsm.build_player_state(pid)
                    strength = pstate.get("strength", 10)
                    if not isinstance(strength, int):
                        strength = 10
                    action = Pass(target_pos=target_pos,
                                  power=max(1, min(12, strength)))
                    reasons[pid] = "restart_auto_kick"
                else:
                    if not isinstance(action, Hold):
                        validated[pid] = Hold()
                        reasons[pid] = "restart_must_kick"
                        continue
                    validated[pid] = action  # Hold while deciding is fine
                    continue

            if isinstance(action, (Pass, Shoot, Clear, Tackle)) and not is_pending_kicker and self.physics.is_down(pid):
                validated[pid] = Hold()
                reasons[pid] = "on_the_ground"
                continue

            # Unified cooldown check (per ADR-0015 amended 2026-04-22): any
            # of Pass/Shoot/Tackle is blocked while the player's single
            # action cooldown is active. Substitute Hold() but preserve
            # intent for the action_record. The pending free-kick taker is
            # exempt (issue #38) — a free kick is not delayed by whatever
            # the player did before the foul.
            if isinstance(action, (Pass, Shoot, Clear, Tackle)):
                action_type = type(action).__name__
                if self._is_on_cooldown(pid, tick) and not is_pending_kicker:
                    validated[pid] = Hold()
                    reasons[pid] = "cooldown_blocked"
                    self._cooldown_blocked[pid] = action_type
                    continue

            # Nobody kicks a ball that is two metres away: he has to get to it first.
            if isinstance(action, (Pass, Shoot, Clear)) and pid == carrier_id and self._at_his_feet(pid):
                (x, y), (bx, by) = self.gsm.state.players[pid]["position"], self.gsm.state.ball["position"]
                if self.physics.kick_reach(pid) < math.hypot(bx - x, by - y) < NOT_HIS:
                    left = self._meant[2] - tick if self._meant is not None else round(MEANS_IT * self._ticks_per_second())
                    pace = self.physics.runs_onto(pid, STRIDE_SHOT if isinstance(action, Shoot) else STRIDE_PASS, left)
                    if pace is not None:
                        self._means_to(pid, action, snap, tick)
                    validated[pid] = Move(dx=bx - x, dy=by - y, speed=0.8 if pace is None else pace)
                    reasons[pid] = "ball_out_of_reach" if pace is None else "runs_onto_it"
                    continue

            if isinstance(action, Substitute):
                self.substitution_requests[pid] = action.on if isinstance(action.on, str) else None
                validated[pid] = Hold()
            elif isinstance(action, Take):
                validated[pid] = Hold()
            elif isinstance(action, Move):
                # Reject non-real / non-finite values from sandbox output
                if not (_is_finite_number(action.dx) and _is_finite_number(action.dy) and _is_finite_number(action.speed)):
                    validated[pid] = Hold()
                    reasons[pid] = "non_finite_move"
                    continue
                if self._valid_touch(action.touch):
                    self._touches[pid] = action.touch
                # Clamp speed to [0.0, 1.0]
                speed = max(0.0, min(1.0, action.speed))
                # If speed becomes 0.0 OR direction is zero, substitute Hold
                if speed == 0.0 or (action.dx == 0.0 and action.dy == 0.0):
                    validated[pid] = Hold()
                    reasons[pid] = "zero_move_substituted"
                else:
                    # Replace with clamped Move (frozen dataclass — construct new)
                    validated[pid] = Move(dx=action.dx, dy=action.dy, speed=speed)

            elif isinstance(action, Pass):
                if pid != carrier_id:
                    validated[pid] = Hold()
                    reasons[pid] = "not_carrier"
                elif not (
                    isinstance(action.target_pos, (tuple, list))
                    and len(action.target_pos) == 2
                    and _is_finite_number(action.target_pos[0])
                    and _is_finite_number(action.target_pos[1])
                ):
                    validated[pid] = Hold()
                    reasons[pid] = "invalid_target_pos"
                else:
                    # Get player strength from player_state
                    player_state = self.gsm.build_player_state(pid)
                    player_strength = player_state["strength"]

                    # Floor power to 1, then cap by strength
                    floored_power = max(1, action.power)
                    effective_power = min(floored_power, kick_power(player_strength, pid == self._restart_kick_pid))

                    loft = action.loft if _is_finite_number(action.loft) else None
                    validated[pid] = Pass(target_pos=action.target_pos, power=effective_power,
                                          loft=loft)

                    # Track reason if power was capped
                    if effective_power < action.power:
                        reasons[pid] = "power_capped"

            elif isinstance(action, Shoot):
                if pid != carrier_id:
                    validated[pid] = Hold()
                    reasons[pid] = "not_carrier"
                elif not _is_finite_number(action.angle):
                    validated[pid] = Hold()
                    reasons[pid] = "invalid_angle"
                else:
                    # Get player strength from player_state
                    player_state = self.gsm.build_player_state(pid)
                    player_strength = player_state["strength"]

                    validated[pid] = self._possible_shot(action, player_strength)

                    # Track reason if power was capped
                    if validated[pid].power < action.power:
                        reasons[pid] = "power_capped"

            elif isinstance(action, Clear):
                if pid != carrier_id:
                    validated[pid] = Hold()
                    reasons[pid] = "not_carrier"
                elif not (_is_finite_number(action.angle) and _is_finite_number(action.power)):
                    validated[pid] = Hold()
                    reasons[pid] = "invalid_angle"
                else:
                    strength = self.gsm.build_player_state(pid)["strength"]
                    effective_power = min(max(1, action.power), kick_power(strength))
                    validated[pid] = Clear(angle=action.angle, power=effective_power)
                    if effective_power < action.power:
                        reasons[pid] = "power_capped"

            elif isinstance(action, Tackle):
                target_player = players_by_id.get(action.target_player_id)
                if target_player is None:
                    # Unknown target
                    validated[pid] = Hold()
                    reasons[pid] = "unknown_target"
                elif target_player["team"] == player_record["team"]:
                    # Same team tackle
                    validated[pid] = Hold()
                    reasons[pid] = "same_team_tackle"
                else:
                    # Valid opposing team target - pass through (range check in Phase 6)
                    validated[pid] = action

            else:  # Hold or other actions
                validated[pid] = action

            # Per ADR-0015 amended: queue cooldown recording for any
            # Pass/Shoot/Tackle that survived validation (not Hold()).
            v = validated.get(pid)
            if isinstance(v, (Pass, Shoot, Clear, Tackle)):
                to_record_cooldowns.append(pid)

        # Apply cooldown recordings after the loop so we don't conflict with
        # iteration. Even Pass/Shoot/Tackle that fails downstream (e.g.
        # Phase 6 out_of_range) still counts toward cooldown — the player
        # attempted the action and that's what the cooldown tracks.
        for pid in to_record_cooldowns:
            self.gsm.record_action_cooldown(pid, tick)

        return validated, reasons

    def _means_to(self, pid: str, kick: Any, snap: dict, tick: int) -> None:
        """He runs onto the ball and strikes it as he arrives. Until then the kick is settled."""
        until = self._meant[2] if self._meant is not None and self._meant[0] == pid else tick + round(MEANS_IT * self._ticks_per_second())
        mate, place = None, (0.0, 0.0)
        if isinstance(kick, Pass) and isinstance(kick.target_pos, (tuple, list)) and len(kick.target_pos) == 2 and all(map(_is_finite_number, kick.target_pos)):
            mates = [(math.dist(p["position"], kick.target_pos), q) for q, p in snap["players"].items() if q != pid and p["team"] == pid[:6]]
            if mates and min(mates)[0] < 12.0:
                mate = min(mates)[1]
                place = snap["players"][mate]["position"]
        self._meant = (pid, kick, until, mate, place)

    def _as_he_meant(self, action: Any, carrier_id: str | None, tick: int) -> Any:
        """He is on his way to the ball to kick it: he does not think again, unless it is a better kick."""
        pid, kick, until, mate, place = self._meant
        if pid != carrier_id or tick > until + 1:
            self._meant = None
            return action
        if isinstance(action, (Pass, Shoot, Clear)):
            return action
        if mate is not None:
            # The man it is for has run on since then.
            x, y = self.gsm.state.players[mate]["position"]
            kick = replace(kick, target_pos=(kick.target_pos[0] + x - place[0], kick.target_pos[1] + y - place[1]))
        return kick

    def _is_on_cooldown(self, player_id: str, current_tick: int) -> bool:
        """Per ADR-0015 amended (2026-04-22): True if the player took any
        non-trivial action within `action_cooldown_ticks`. Reads the unified
        cooldown value from gsm.config.simulation."""
        cooldown = self._action_cooldown()
        if cooldown <= 0:
            return False  # cooldown disabled
        last_tick = self.gsm.get_last_action_tick(player_id)
        if not isinstance(last_tick, int):
            return False  # mocked GSM in tests; treat as never-performed
        own = self.gsm.cooldown_ticks(player_id, cooldown)
        return current_tick - last_tick < (own if isinstance(own, int) else cooldown)

    def _min_player_separation(self) -> float:
        """Per ADR-0017: read configured min separation. Defensive: returns 0
        (= disabled) if config or simulation block is missing (mock-based tests)."""
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return 0.0
        v = getattr(sim, "min_player_separation", 0.0)
        return v if isinstance(v, (int, float)) else 0.0

    def _action_cooldown(self) -> int:
        """Resolve the configured unified action cooldown (ticks).

        Defensive: if gsm.config is unavailable or returns non-int (mock-based
        unit tests where gsm is a MagicMock), return 0 so cooldowns are inert.
        Real GSM (post-ADR-0015 amendment init) always has the int value.
        """
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return 0
        value = getattr(sim, "action_cooldown_ticks", 0)
        # Mock-friendly: only honor real ints. MagicMock attributes return
        # other MagicMocks which would crash arithmetic comparisons.
        return value if isinstance(value, int) else 0

    # --- ADR-0018 realism knob accessors (defensive vs mock GSM) ----------
    def _sim_float(self, name: str, default: float) -> float:
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return default
        v = getattr(sim, name, default)
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else default

    def _match_scale(self) -> float:
        """Reference length / length of this match: 0.5 when it lasts twice as long, 1.0 when switched off.

        Physics never changes. Only what should happen a certain number of
        times in a match, however long it is, uses this factor.
        """
        reference = self._sim_float("reference_minutes", 0.0)
        minutes = getattr(getattr(getattr(self.gsm, "config", None), "match", None), "duration_minutes", None)
        if reference <= 0.0 or not isinstance(minutes, (int, float)) or minutes <= 0:
            return 1.0
        return max(0.1, min(2.0, reference / minutes))

    def _finishing(self) -> float:
        """How much easier it is to score than in a real match (issue #319).

        Players and ball move as in reality, so a short match has fewer chances
        than 90 minutes. It should still bring as many goals. This is the only
        number that sees to that: above 1 shots go nearer to where they were
        aimed and keepers save fewer of them.
        """
        level = self._sim_float("goals_level", 1.0)
        reference = self._sim_float("reference_minutes", 0.0)
        minutes = getattr(getattr(getattr(self.gsm, "config", None), "match", None), "duration_minutes", None)
        if reference <= 0.0 or not isinstance(minutes, (int, float)) or minutes <= 0:
            return level
        easier = FINISHING * max(0.15, min(4.0, reference / minutes)) ** FINISHING_BY_LENGTH
        # On a small pitch one goal is near the other: chances come all the time and need no help.
        field = self.gsm.state.field
        length = abs(field.get("team_b_goal_x", FULL_LENGTH) - field.get("team_a_goal_x", 0.0))
        share = max(0.0, min(1.0, (length - SMALL_LENGTH) / (FULL_LENGTH - SMALL_LENGTH)))
        return level * easier ** share

    def _helps_to_aim(self, distance: float) -> float:
        """How much nearer to where it was aimed a shot or a header goes, `distance` metres from the goal, than in a real match.

        The help a short match gives goes to the good chances. From far out a shot goes wide as often as in a long one. Most of
        it is the keeper's: a poor shot stays one.
        """
        close = max(0.15, min(1.0, (FAR_OUT - distance) / (FAR_OUT - CLOSE_IN)))
        return self._finishing() ** (0.35 * close)

    def _pass_max_deviation(self) -> float:
        return self._sim_float("pass_max_deviation", 8.0)

    def _shot_max_angle(self) -> float:
        return self._sim_float("shot_max_angle", 0.25)

    def _duel(self, a: float, b: float) -> float:
        """Chance that rating `a` beats rating `b` (issue #135)."""
        contrast = self._sim_float("duel_contrast", 1.0)
        a, b = max(a, 1e-6) ** contrast, max(b, 1e-6) ** contrast
        return a / (a + b)

    @staticmethod
    def _defending(man: dict) -> float:
        """How well he takes the ball off a man: body, technique, and being in the right place."""
        parts = [man["strength"], man.get("skill"), man.get("positioning")]
        parts = [p for p in parts if isinstance(p, (int, float))]
        return sum(parts) / len(parts)

    @staticmethod
    def _ball_security(carrier: dict) -> float:
        """How well a carrier keeps the ball in a tackle: body and technique."""
        parts = [carrier["strength"], carrier.get("dribbling"), carrier.get("skill")]
        parts = [p for p in parts if isinstance(p, (int, float))]
        return sum(parts) / len(parts)

    def _pass_error_scale(self, passer: dict, snap: dict, target: tuple[float, float]) -> float:
        """Share of the maximum pass error that applies to this pass (issue #135).

        Grows with distance, and with an opponent next to the passer. Skilled
        players notice the pressure less.
        """
        x, y = passer["position"]
        distance = ((target[0] - x) ** 2 + (target[1] - y) ** 2) ** 0.5
        nearest = min((((p["position"][0] - x) ** 2 + (p["position"][1] - y) ** 2) ** 0.5
                       for p in snap["players"].values() if p["team"] != passer["team"]), default=99.0)
        pressure = max(0.0, 1.0 - nearest / PASS_PRESSURE_RANGE) * (1.5 - passer["skill"] / 20.0)
        return max(0.2, min(1.6, distance / PASS_ERROR_REFERENCE)) * (1.0 + pressure)

    def _tackle_clean_share(self) -> float:
        return self._sim_float("tackle_clean_share", 0.55)

    def _tackle_blocked_floor(self) -> float:
        return self._sim_float("tackle_blocked_floor", 0.15)

    def _tackle_block_speed_min(self) -> float:
        return self._sim_float("tackle_block_speed_min", 0.4)

    def _tackle_block_speed_max(self) -> float:
        return self._sim_float("tackle_block_speed_max", 1.2)

    def _gk_block_speed_factor(self) -> float:
        return self._sim_float("gk_block_speed_factor", 0.4)

    def _gk_caught_share(self) -> float:
        return self._sim_float("gk_caught_share", 0.60)

    def _tackle_range(self) -> float:
        return self._sim_float("tackle_range", 2.0)

    def _offside_enabled(self) -> bool:
        """Issue #31: IFAB Law 11 toggle. Defensive vs mock GSM — only an
        explicit True enables the rule (MagicMock attrs are truthy but not
        `is True`), so legacy mock-based tests stay on the old behavior."""
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return False
        return getattr(sim, "offside_enabled", False) is True

    def _fouls_enabled(self) -> bool:
        """Issue #38: IFAB Law 12 toggle. Same mock-defensive pattern as
        _offside_enabled — only explicit True enables."""
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return False
        return getattr(sim, "fouls_enabled", False) is True

    def _tackle_foul_base(self) -> float:
        return self._sim_float("tackle_foul_base", 0.34)

    def _foul_yellow_share(self) -> float:
        return self._sim_float("foul_yellow_share", 0.18)

    def _foul_red_share(self) -> float:
        return self._sim_float("foul_red_share", 0.006)

    def _penalty_goal_base(self) -> float:
        return self._sim_float("penalty_goal_base", 0.60)

    def _penalty_goal_per_point(self) -> float:
        return self._sim_float("penalty_goal_per_point", 0.015)

    def _penalty_save_per_point(self) -> float:
        return self._sim_float("penalty_save_per_point", 0.01)

    def _free_kick_exclusion_radius(self) -> float:
        return self._sim_float("free_kick_exclusion_radius", 9.15)

    def _restart_auto_kick_ticks(self) -> int:
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return 20
        v = getattr(sim, "restart_auto_kick_ticks", 20)
        ticks = v if isinstance(v, int) and not isinstance(v, bool) else 20
        kind = (self._restart or {}).get("type")
        if kind == "free_kick" and self._live_set_pieces():
            ticks += set_pieces.FREE_KICK_TICKS - set_pieces.QUICK_FREE_KICK_TICKS      # what he did not wait before he had the ball
        ticks += set_pieces.MAY_WAIT_TICKS.get(kind, 0)
        if kind == "throw_in" and min(x := self._restart["spot"][0], self.gsm.state.field["width"] - x) > set_pieces.QUIET_THROW_FROM:
            ticks += set_pieces.QUIET_THROW_TICKS
        return round(ticks * max(1.0, 1.0 / self._match_scale()))      # a longer match has more time, as in reality

    def _arm_kickoff_restart(self, snap: dict, tick: int) -> None:
        """Issue #38 (Law 8): arm the must-kick rule for the kickoff kicker.

        Called once per tick right after the snapshot is built. On a
        KICK_OFF tick the ball carrier IS the kickoff kicker — the same
        pending-restart rule as free kicks / throw-ins applies until they
        kick. No-op outside KICK_OFF or when already armed for this kicker.
        """
        if snap.get("match_phase") != "kick_off":
            return
        ball = snap.get("ball", {})
        carrier = ball.get("carrier_id") if isinstance(ball, dict) else None
        if isinstance(carrier, str) and (
                self._pending_kick is None or self._pending_kick[0] != carrier):
            self._pending_kick = (carrier, tick)
            self._restart = {"type": "kick_off", "team": snap["players"][carrier]["team"],
                             "spot": tuple(ball["position"])}

    def _nearest_teammate_pos(self, pid: str, snap: dict) -> tuple[float, float] | None:
        """Position of pid's nearest teammate in the snapshot, or None.
        Used as the auto-kick pass target (issue #38, Law 13)."""
        me = snap.get("players", {}).get(pid)
        if not isinstance(me, dict):
            return None
        team = me.get("team")
        my_pos = me.get("position", (0.0, 0.0))
        best_pos = None
        best_d = None
        for opid in sorted(snap.get("players", {})):
            p = snap["players"][opid]
            if opid == pid or not isinstance(p, dict) or p.get("team") != team:
                continue
            pos = p.get("position")
            if not isinstance(pos, (tuple, list)) or len(pos) != 2:
                continue
            d = (pos[0] - my_pos[0]) ** 2 + (pos[1] - my_pos[1]) ** 2
            if best_d is None or d < best_d:
                best_d = d
                best_pos = (float(pos[0]), float(pos[1]))
        return best_pos

    def _capture_offside_at_pass(self, passer: dict, snap: dict) -> None:
        """Issue #31 — snapshot team-mates in an OFFSIDE POSITION at the
        moment the ball is played (IFAB Law 11, x-axis judgement).

        A team-mate is flagged iff, measured as distance to the opponents'
        goal line (abs(x - opp_goal_x), half-time-swap safe):
          - strictly inside the opponents' half (on the halfway line = own
            half = onside), and
          - strictly nearer the goal line than the ball (= the passer), and
          - strictly nearer than the SECOND-LAST opponent, any role
            (level = onside).
        Being in an offside position is NOT an offence — Phase 7 penalises
        only the flagged player who actually controls this pass.
        """
        self._offside_pids_at_pass.clear()
        if not self._offside_enabled():
            return
        field = snap.get("field", {})
        width = field.get("width")
        goal_key = "team_b_goal_x" if passer["team"] == "team_a" else "team_a_goal_x"
        opp_goal_x = field.get(goal_key)
        if not isinstance(width, (int, float)) or not isinstance(opp_goal_x, (int, float)):
            return  # sparse test fixture — cannot judge geometry
        team = passer["team"]
        ball_dist = abs(passer["position"][0] - opp_goal_x)
        opp_dists = sorted(
            abs(p["position"][0] - opp_goal_x)
            for p in snap["players"].values() if p["team"] != team
        )
        # Degenerate rosters (<2 opponents) can't define a second-last
        # opponent; treat the line as infinitely deep (only ball + half
        # clauses apply). Real rosters are always 5-11 a side.
        second_last = opp_dists[1] if len(opp_dists) >= 2 else float("inf")
        half_width = width / 2.0
        for p in snap["players"].values():
            if p["team"] != team or p["player_id"] == passer["player_id"]:
                continue
            d = abs(p["position"][0] - opp_goal_x)
            if d < half_width and d < ball_dist and d < second_last:
                self._offside_pids_at_pass.add(p["player_id"])

    # ── Stamina / health (added 2026-04-23) ────────────────────────
    def _health_max(self) -> float:
        return self._sim_float("health_max", 100.0)

    def _health_drain_factor(self) -> float:
        return self._sim_float("health_drain_factor", 1.0)

    def _health_floor(self) -> float:
        return self._sim_float("health_floor", 0.6)

    def _health_factor(self, player_state_or_snap: dict) -> float:
        """Skill multiplier from current_health.

        floor + (1-floor) × current_health/max. Returns 1.0 if either
        field is missing — keeps mock-based unit tests behaving as before.
        """
        ch = player_state_or_snap.get("current_health")
        if ch is None:
            return 1.0
        floor = self._health_floor()
        max_h = max(1e-6, self._health_max())
        return (floor + (1.0 - floor) * (ch / max_h)) * self._injury_factor(player_state_or_snap)

    # ── Injuries (issue #102) ──────────────────────────────────────
    def _injury_factor(self, player: dict) -> float:
        """Performance multiplier for an injured player (1.0 when fit).

        Accepts a snapshot record or a build_player_state() dict; the latter
        does not carry the injury, so the live record is consulted instead.
        """
        if "injury_severity" not in player:
            live = getattr(self.gsm.state, "players", None)
            live = live.get(player.get("player_id")) if isinstance(live, dict) else None
            if not isinstance(live, dict):
                return 1.0
            player = live
        if player.get("injury_severity", NONE) == NONE:
            return 1.0      # nearly everybody, nearly always
        return performance_factor(
            player,
            self._sim_float("injury_knock_factor", 0.90),
            self._sim_float("injury_minor_factor", 0.75),
            self._sim_float("injury_major_factor", 0.45),
        )

    def _movement_state(self, pid: str) -> dict:
        """Player state for movement: injuries slow the player down."""
        state = self._states.get(pid) or self.gsm.build_player_state(pid)
        factor = self._injury_factor(state)
        return {**state, "speed": rating_for(factor * top_speed(state["speed"]))} if factor < 1.0 else state

    def _resolve_injuries(self, actions: dict[str, Any], snap: dict, tackle_records: dict,
                          records: dict, tick: int) -> None:
        """Roll for contact and non-contact injuries and log them.

        A major injury stops play with a dropped ball (Law 8) unless this
        tick already ended in a restart or a goal.
        """
        if not self._sim_flag("injuries_enabled"):
            return
        self.gsm.recover_knocks(tick)
        health_max = self._health_max()
        scale = self._match_scale()
        tackle_prob = self._sim_float("injury_tackle_prob", 0.0) * scale
        base_rate = self._sim_float("injury_base_rate", 0.0) * scale

        risks: list[tuple[str, float, str, str | None]] = []
        for tackler_id in sorted(tackle_records):
            rec = tackle_records[tackler_id]
            force = CHALLENGE_FORCE.get(rec.get("foul_severity") or rec.get("result"))
            if tackler_id != "system" and force is not None:
                risks.append((rec.get("fouled_player") or actions[tackler_id].target_player_id, tackle_prob * force,
                              "challenge", tackler_id))
        for pid in sorted(actions):
            action = actions[pid]
            if isinstance(action, Move) and action.speed >= SPRINT_SPEED:
                risks.append((pid, base_rate, "strain", None))

        stop_for = None
        for pid, probability, cause, by in risks:
            player = snap["players"].get(pid)
            if player is None or self.gsm.state.players[pid].get("sent_off", False):
                continue
            severity = roll_injury(
                probability * vulnerability(player, health_max), self.gsm.seed, tick, pid, cause,
                self._sim_float("injury_minor_share", 0.27),
                self._sim_float("injury_major_share", 0.10),
                position=player["position"])
            if severity == "none" or not self.gsm.injure(
                    pid, severity, tick, int(self._sim_float("injury_knock_ticks", 150))):
                continue
            entry = {"injury": severity, "injury_cause": cause}
            if by is not None:
                entry["injured_by"] = by
            records[pid].update(entry)
            if self._advantage is not None and pid == self._advantage["victim"]:
                self._advantage["hurt"] = severity      # play stops for the foul
            elif severity == "major":
                stop_for = pid

        if stop_for is not None and "system" not in records and self._restart_walk is None \
                and self._pending_kick is None and not any("goal_scored" in r for r in records.values()):
            self._stop_for_injury(stop_for, records, tick)

    def _stop_for_injury(self, injured: str, records: dict, tick: int) -> None:
        """Law 8 dropped ball for the team that had (or last touched) the ball."""
        ball = self.gsm.state.ball
        team = ball.get("possession") or self._last_touching_team or "team_a"
        fw, fh = self.gsm.state.field["width"], self.gsm.state.field["height"]
        spot = (max(2.0, min(fw - 2.0, ball["position"][0])),
                max(0.5, min(fh - 0.5, ball["position"][1])))
        self._offside_pids_at_pass.clear()
        self._last_ball_action_pid = None
        if ball.get("carrier_id") is not None:
            self.gsm.transfer_possession(ball["carrier_id"], None)
        self.gsm.update_ball_position(spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        taker = self._select_restarter(team, spot, exclude_role="GK", exclude_pid=injured)
        self._begin_restart(taker, spot, team, tick, kind="dropped_ball",
                            exclusion_radius=DROPPED_BALL_EXCLUSION_RADIUS)
        records["system"] = {
            "action": "Hold", "result": "ok", "tick": tick,
            "injury_stoppage": True, "injured_player": injured,
            "restart_type": "dropped_ball", "restart_team": team,
            "restart_spot": spot, "kicker_id": taker,
        }

    def _apply_health_drain(self, snap: dict, tick: int) -> None:
        """Running makes tired, and the tiredness stays (issue #355).

        Work grows with the square of the speed, so sprints count most and even
        standing about for a match costs a little. Stamina decides how much of it
        a player feels. Only the half-time break gives some of it back.
        """
        if not hasattr(self.gsm, "adjust_health"):
            return  # mock GSM in tests
        rate = self._ticks_per_second()
        # As tired after a short match as after 90 minutes.
        scale = TIRING * self._health_drain_factor() * self._match_scale() / rate
        for pid, player in snap.get("players", {}).items():
            velocity = player.get("velocity")
            if not isinstance(velocity, (tuple, list)):
                continue
            speed = math.hypot(*velocity) * rate
            work = 0.4 + 0.6 * (speed / USUAL_PACE) ** 2
            self.gsm.adjust_health(pid, -scale * work * (2.4 - 0.1 * player.get("stamina", 10)))

    # ── Movement the Laws ask for ─────────────────────────────────
    def _sim_flag(self, name: str) -> bool:
        """Boolean knob; only an explicit True counts (mock GSMs stay inert)."""
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        return getattr(sim, name, False) is True

    def _restart_moves(self, snap: dict, actions: dict[str, Any], tick: int) -> dict[str, tuple[Any, str]]:
        """The only movement the engine imposes: what the Laws ask for at a dead ball.

        The taker goes to the ball, opponents leave the exclusion zone. Everything else a player does is up to his strategy (#287).
        Returns {pid: (Move, reason)}.
        """
        moves: dict[str, tuple[Any, str]] = {pid: (Hold(), "down") for pid, until in self._down.items() if tick < until and pid in snap["players"]}
        if self._restart_exclusion is not None:
            spot, team, radius = self._restart_exclusion
            for pid, p in snap["players"].items():
                # Law 13: the keeper may stay on the goal line between the posts.
                if p["team"] != team or p.get("role") == "GK":
                    continue
                dx, dy = p["position"][0] - spot[0], p["position"][1] - spot[1]
                if (dx * dx + dy * dy) ** 0.5 >= radius:
                    continue
                own = actions.get(pid)
                if (isinstance(own, Move) and all(map(_is_finite_number, (own.dx, own.dy, own.speed))) and own.speed >= 0.5
                        and own.dx * dx + own.dy * dy > 0.3 * math.hypot(dx, dy) * math.hypot(own.dx, own.dy)):
                    continue      # he is leaving already, and he chooses where to
                dx, dy = set_pieces.way_out(dx, dy, (snap["field"][f"{team}_goal_x"] - spot[0], (snap["field"]["goal_top"] + snap["field"]["goal_bottom"]) / 2.0 - spot[1]))
                moves[pid] = (Move(dx=dx, dy=dy, speed=0.8), "restart_retreat")
        if self._restart is not None and self._restart["type"] == "goal_kick":
            moves.update({pid: (move, "restart_retreat") for pid, move in self._out_of_the_area(snap, self._restart["team"]).items()})
        if self._penalty is not None:
            moves.update(self._penalty_moves(snap, actions))
        fetcher = self._who_fetches_the_ball(snap, moves)
        if fetcher is not None:
            pid, way = fetcher
            x, y = snap["players"][pid]["position"]
            # The taker stays there, so he slows down in time; anybody else plays it back at a jog.
            own = self._restart_walk is not None and pid == self._restart_walk["kicker"]
            moves[pid] = (self._walk_to(snap["players"][pid], (x + way[0], y + way[1])) if own else Move(dx=way[0], dy=way[1], speed=0.75), "fetches_the_ball")
        if self._restart_walk is not None and (fetcher is None or fetcher[0] != self._restart_walk["kicker"]):
            kicker = self._restart_walk["kicker"]
            moves[kicker] = (self._taker_move(snap["players"][kicker], snap["field"], tick), "restart_walk")
        self._comes_on = {pid: until for pid, until in self._comes_on.items() if until > tick}
        moves.update({pid: (Hold(), "waits_to_come_on") for pid in self._comes_on if pid in snap["players"]})
        return moves

    def _who_fetches_the_ball(self, snap: dict, moves: dict) -> tuple[str, tuple[float, float]] | None:
        """After a whistle the ball lies or rolls somewhere else. The nearest man goes for it: (who, which way)."""
        back, dead = self._ball_back, self.physics.dead_ball()
        if back is None or dead is None or self._restart_walk is None or back["comes"] or self._ball_is_back():
            return None
        (x, y), _ = dead
        field = snap["field"]
        if not (-1.0 < x < field["width"] + 1.0 and -1.0 < y < field["height"] + 1.0):
            return None                 # there it is somebody else's job
        vx, vy = self.physics.dead_ball_motion()
        x, y = x + 0.8 * vx, y + 0.8 * vy
        kicker = self._restart_walk["kicker"]
        men = {pid: p for pid, p in snap["players"].items() if self._down.get(pid, 0) <= snap["tick"] and not self.physics.is_down(pid) and _player_available(p) and pid not in self._comes_on}
        if kicker in men and math.dist(dead[0], back["spot"]) < TAKER_LAYS_IT:
            back["who"] = kicker        # so near to its place he does it himself; nobody else runs up to him
        # Once a second they see who is nearest now: the first may have been left behind, or lies on the ground.
        far = math.dist(men[back["who"]]["position"], (x, y)) if back["who"] in men else math.inf
        if far > 1.5 and (snap["tick"] - back["tick"]) % 10 == 0 or back["who"] not in men:
            # Not the taker, he waits for it, unless he is much nearer than everybody else.
            back["who"] = min(sorted(men), key=lambda pid: math.dist(men[pid]["position"], (x, y)) + (8.0 if pid == kicker else 12.0 if men[pid].get("role") == "GK" else 0.0), default=None)
        if back["who"] is None:
            return None
        px, py = men[back["who"]]["position"]
        return back["who"], (x - px, y - py)

    def _ball_is_back(self) -> bool:
        dead = self.physics.dead_ball()
        # It has to lie there: a ball that still rolls ends up somewhere else.
        return dead is None or self._ball_back is None or (
            math.dist(dead[0], self._ball_back["spot"]) < 0.2 and math.hypot(*self.physics.dead_ball_motion()) < 0.3)

    def _bring_the_ball_back(self, tick: int, records: dict) -> None:
        """Whoever gets to the ball after the whistle plays it to where play goes on, and the taker stops it there."""
        back, dead = self._ball_back, self.physics.dead_ball()
        if back is None or dead is None or self._restart_walk is None:
            self._ball_back = None if self._restart_walk is None else back
            return
        (x, y), z = dead
        spot, players = back["spot"], self.gsm.state.players
        left, speed = math.dist((x, y), spot), math.hypot(*self.physics.dead_ball_motion())
        taker = players[self._restart_walk["kicker"]]["position"]
        field = self.gsm.state.field
        if not (-1.0 < x < field["width"] + 1.0 and -1.0 < y < field["height"] + 1.0) and tick - back["tick"] >= NEW_BALL_TICKS and not back["comes"]:
            edge = -2.5 if spot[1] < field["height"] / 2.0 else field["height"] + 2.5
            self.physics.new_dead_ball((spot[0], edge))
            self.physics.play_dead_ball(spot, taker)
            back["comes"] = True
            records.setdefault("system", {"action": "Hold", "result": "ok", "tick": tick})["new_ball"] = True
            return
        if left < 1.5 and math.dist(taker, (x, y)) < 1.5 and z < 0.8:
            self.physics.lay_dead_ball(spot)
            back["comes"] = True
            if left > 0.3 and not back.get("laid"):
                records[self._restart_walk["kicker"]].update(lays_the_ball=True, part="foot")
            back["laid"] = True
            return
        if back["comes"]:
            vx, vy = self.physics.dead_ball_motion()
            if speed > 0.6 and (spot[0] - x) * vx + (spot[1] - y) * vy > 0.0:
                return
            back.update(comes=False, who=None)          # it has gone past him, or did not get there
        who = back["who"]
        if tick - back["tick"] < BALL_ROLLS_ON or who is None or z > 0.8 or self._down.get(who, 0) > tick \
                or math.dist(players[who]["position"], (x, y)) > self.physics.kick_reach(who):
            return
        self.physics.play_dead_ball(spot, taker)
        back["comes"] = True
        records[who].update(brings_the_ball=True, part="foot")

    def _out_of_the_area(self, snap: dict, team: str) -> dict[str, Any]:
        """Law 16: until a goal kick of `team` is in play its opponents are outside the penalty area. They leave it the shortest way."""
        goal_x, moves = snap["field"][f"{team}_goal_x"], {}
        middle = (snap["field"]["goal_top"] + snap["field"]["goal_bottom"]) / 2.0
        upfield = 1.0 if goal_x < snap["field"]["width"] / 2.0 else -1.0
        for pid, p in snap["players"].items():
            x, y = p["position"]
            if p["team"] == team or not self._is_in_penalty_area((x, y), team, snap):
                continue
            aside = 1.0 if y > middle else -1.0
            sideways = not self._is_in_penalty_area((x, y + aside * (PENALTY_AREA_DEPTH - abs(x - goal_x))), team, snap)
            moves[pid] = Move(dx=0.0, dy=aside, speed=0.8) if sideways else Move(dx=upfield, dy=0.0, speed=0.8)
        return moves

    def _taker_move(self, taker: dict, field: dict, tick: int) -> Any:
        """He goes to the ball and stands there. If there is time he steps back for his run-up and starts it when he may kick."""
        walk = self._restart_walk
        spot = walk["spot"]
        ready = walk["tick"] + min(walk.get("wait", 0), int(self._longest_wait(walk)))
        kind = (self._restart or {}).get("type")
        steps_back = kind in ("free_kick", "penalty") and walk.get("wait", 0) > 2 * RUN_UP_TICKS and (kind == "penalty" or walk["wait"] > set_pieces.FREE_KICK_TICKS)       # in midfield he just plays it
        if steps_back and ready - tick > RUN_UP_TICKS and self._ball_is_back():
            side = "team_b" if taker["team"] == "team_a" else "team_a"
            goal = (field[f"{side}_goal_x"], (field["goal_top"] + field["goal_bottom"]) / 2.0)
            away = math.dist(goal, spot) or 1.0
            walk["nearest"] = math.inf      # the run-up is a new way to the ball
            start = (spot[0] - (goal[0] - spot[0]) / away * RUN_UP, spot[1] - (goal[1] - spot[1]) / away * RUN_UP)
            walk["runs_up"] = walk["kicker"] if math.dist(taker["position"], start) < 0.6 else None        # he stands behind the ball, ready for his run-up
            return self._walk_to(taker, start)
        if walk.get("runs_up") == walk["kicker"]:
            return Move(dx=spot[0] - taker["position"][0], dy=spot[1] - taker["position"][1], speed=1.0)
        return self._walk_to(taker, self._place_of_the_taker(spot), 0.12 if kind == "throw_in" else 0.3)       # he slows down in time and does not run past the ball

    @staticmethod
    def _walk_to(player: dict, spot: tuple[float, float], near: float = 0.3) -> Any:
        dx, dy = spot[0] - player["position"][0], spot[1] - player["position"][1]
        away = math.hypot(dx, dy)
        return Hold() if away < near else Move(dx=dx, dy=dy, speed=max(0.08 if near < 0.3 else 0.15, min(1.0, math.sqrt(away) / 3.0)))      # he brakes evenly, from 9 m on

    def _penalty_moves(self, snap: dict, actions: dict[str, Any]) -> dict[str, tuple[Any, str]]:
        """Law 14: everyone but the taker and the keeper stays out of the area."""
        goal_x, mark = self._penalty["goal_x"], self._penalty["mark"]
        upfield = 1.0 if mark[0] > goal_x else -1.0
        moves: dict[str, tuple[Any, str]] = {}
        for pid, p in snap["players"].items():
            if pid == self._penalty["taker"]:
                continue
            if pid == self._penalty["keeper"]:
                moves[pid] = (self._walk_to(p, (goal_x + upfield * 0.3, mark[1])), "penalty")
                continue
            depth = abs(p["position"][0] - goal_x)
            if depth < set_pieces.PENALTY_CLEAR_DEPTH or math.dist(p["position"], mark) < 9.15:
                moves[pid] = (Move(dx=upfield, dy=0.0, speed=1.0), "penalty")
            elif depth < set_pieces.PENALTY_CLEAR_DEPTH + 1.0 and isinstance(actions.get(pid), Move) and _is_finite_number(actions[pid].dx) and actions[pid].dx * upfield < 0:
                moves[pid] = (Hold(), "penalty")      # not a step further; along the line he may go where he likes
        return moves

    def _area_is_clear(self) -> bool:
        """Law 14: only the taker and the keeper are in the area, and nobody else within 9.15 m of the mark."""
        goal_x, mark, field = self._penalty["goal_x"], self._penalty["mark"], self.gsm.state.field
        half = PENALTY_AREA_DEPTH + abs(field["goal_bottom"] - field["goal_top"]) / 2.0
        return not any(pid not in (self._penalty["taker"], self._penalty["keeper"]) and _player_available(p)
                       and (abs(p["position"][0] - goal_x) < PENALTY_AREA_DEPTH and abs(p["position"][1] - mark[1]) < half
                            or math.dist(p["position"], mark) < 9.15)
                       for pid, p in self.gsm.state.players.items())

    def dead_ball(self) -> tuple[int, str] | None:
        """(tick awarded, taker) while a restart is waiting to be taken."""
        if self._restart_walk is not None:
            return (self._restart_walk["tick"], self._restart_walk["kicker"])
        if self._pending_kick is not None:
            return (self._pending_kick[1], self._pending_kick[0])
        return None

    def _choose_taker(self, actions: dict[str, Any], snap: dict) -> None:
        """Whoever of the team asks for it with `Take` takes the restart (issue #288).

        The engine's own choice only stands while nobody asks. Of several, the
        nearest goes, but a man who asked before and still asks keeps the ball.
        """
        walk = self._restart_walk
        if walk is None or self._restart is None:
            return
        asking = [pid for pid, action in actions.items() if isinstance(action, Take)
                  and snap["players"][pid]["team"] == self._restart["team"]]
        if not asking or walk["kicker"] in asking and (walk.get("asked") or len(asking) == 1):
            return
        taker = min(asking, key=lambda pid: (math.dist(snap["players"][pid]["position"], walk["spot"]), pid))
        walk["asked"] = True
        if taker == walk["kicker"]:
            return
        self._new_taker = walk["kicker"] = taker
        if self._penalty is not None:
            self._penalty.update(taker=taker, chance=self._penalty_chance(
                self.gsm.state.players[taker], self.gsm.state.players.get(self._penalty["keeper"])))

    def _watch_penalty_keeper(self, actions: dict[str, Any], snap: dict) -> None:
        """Where the keeper throws himself: a run along his line. Standing still, he waits for the kick."""
        keeper = (self._penalty or {}).get("keeper")
        if keeper is None:
            return
        action, dive = actions.get(keeper), 0
        if isinstance(action, Move) and all(map(_is_finite_number, (action.dx, action.dy, action.speed))):
            if action.speed >= 0.5 and abs(action.dy) > 2.0 * abs(action.dx):
                dive = 1 if action.dy > 0 else -1
        self._penalty["dive"] = dive

    def _void_stale_restart(self, snap: dict) -> None:
        """Drop restart state that play has moved past (kickoff, taker gone)."""
        walk = self._restart_walk
        if walk is not None and (
            snap["ball"].get("carrier_id") is not None
            or walk["kicker"] not in snap["players"]
        ):
            self._restart_walk = None
        if self._restart_walk is None and self._pending_kick is None:
            self._restart_exclusion = None
            self._restart = None
            self._penalty = None

    def _place_of_the_taker(self, spot: tuple[float, float]) -> tuple[float, float]:
        """Where he stands who takes the restart: at the ball, but outside the pitch for a throw-in."""
        if (self._restart or {}).get("type") != "throw_in":
            return spot
        height = self.gsm.state.field["height"]
        return (spot[0], -THROW_IN_OUTSIDE if spot[1] < height / 2.0 else height + THROW_IN_OUTSIDE)

    def _begin_restart(self, kicker_id: str | None, spot: tuple[float, float],
                       team: str, tick: int, *, kind: str = "free_kick", offside_exempt: bool = False,
                       exclusion_radius: float = 0.0, wait: int = 0) -> None:
        """Hand a dead ball at `spot` to `kicker_id` of `team`.

        With walk-in restarts the taker first has to run there, so nobody
        teleports (issue #30); otherwise they are placed on the ball at once.
        `wait` is the least number of ticks before play goes on.
        """
        if kicker_id is None:
            return
        self._last_touching_team = team
        self._restart = {"type": kind, "team": team, "spot": spot}
        walk_in = self._sim_flag("restart_walk_in_enabled")
        if walk_in and exclusion_radius > 0.0:
            self._restart_exclusion = (spot, self._get_attacking_team(team), exclusion_radius)
        if walk_in:
            pos = self.gsm.state.players[kicker_id]["position"]
            away = ((pos[0] - spot[0]) ** 2 + (pos[1] - spot[1]) ** 2) ** 0.5
            if away > RESTART_ARRIVAL_RADIUS or wait > 0:
                self.gsm.release_dead_ball()
                self._pending_kick = None
                self._restart_walk = {"kicker": kicker_id, "spot": spot, "tick": tick,
                                      "offside_exempt": offside_exempt, "wait": wait}
                return
        self._complete_restart(kicker_id, spot, tick, offside_exempt)

    def _complete_restart(self, kicker_id: str, spot: tuple[float, float],
                          tick: int, offside_exempt: bool) -> None:
        place = self._place_of_the_taker(spot)
        if math.dist(self.gsm.state.players[kicker_id]["position"], place) > PUT_AT_THE_BALL:
            self.gsm.apply_move(kicker_id, place)
            self.gsm.stop_player(kicker_id)
        self.gsm.transfer_possession(None, kicker_id)
        self.gsm.update_ball_position(spot)
        self.physics.clear_dead_ball()
        # Don't trigger cooldown for the restart — the taker hasn't ACTED yet.
        # Law 11: no offside directly from a goal kick, throw-in, or corner.
        if offside_exempt:
            self._restart_kick_pid = kicker_id
        # Laws 13/15/16/17: the taker must kick, cannot run with the ball and
        # cannot be tackled until the ball is in play.
        self._pending_kick = (kicker_id, tick)

    def _longest_wait(self, walk: dict) -> float:
        """Ticks after which a restart is taken whatever happens; a substitution has the time it needs."""
        return max(self._sim_float("restart_walk_max_ticks", 80), walk.get("changes", 0))

    @property
    def can_wait_for_changes(self) -> bool:
        """Is there still time for a substitution at this stoppage? Not when the taker stands ready with the ball."""
        return self._restart_walk is not None

    def wait_for_changes(self, changes: list[dict], tick: int) -> None:
        """Law 3: who is replaced leaves the pitch first, then the other one comes on, and nobody plays on before that.

        Adds to every change where the man goes off (`from`, `to`), when he is off (`off_tick`) and when the other starts (`on_tick`).
        """
        walk, field, players, line = self._restart_walk, self.gsm.state.field, self.gsm.state.players, {}
        for change in changes:
            here = change["from"]
            side = 0.0 if here[1] < field["height"] / 2.0 else field["height"]
            place = line[side] = line.get(side, -1) + 1
            x = field["width"] / 2.0 + set_pieces.CHANGE_APART * ((place + 1) // 2) * (1 if place % 2 else -1)
            players[change["slot"]]["position"] = (x, side)
            # He goes off by the shortest way, or past the man who comes on when that is not much further.
            off = (here[0] if abs(here[0] - x) > set_pieces.CHANGE_MEETS else x, side)
            far = math.dist(here, off)
            pace = set_pieces.CHANGE_WALK if change["reason"] == "injury" else set_pieces.CHANGE_JOG
            seconds = min(set_pieces.CHANGE_LONGEST, set_pieces.CHANGE_BOARD + far / pace)
            until = tick + round(seconds * self._ticks_per_second())
            change.update({"from": [round(v, 2) for v in here], "to": [round(v, 2) for v in off], "off_tick": until, "on_tick": until})
            self._comes_on[change["slot"]] = until
            walk["changes"] = max(walk.get("changes", 0), until + set_pieces.CHANGE_SETTLES - walk["tick"])
        walk["wait"] = max(walk.get("wait", 0), walk.get("changes", 0))

    def _dead_ball_wait(self, restart_type: str) -> int:
        """Ticks until a ball that went out is played again: at corners the tall players come forward, before a goal kick both teams move up."""
        ticks = int(self._sim_float("ball_out_ticks", 15))
        least = {"corner_kick": set_pieces.CORNER_TICKS, "goal_kick": set_pieces.GOAL_KICK_TICKS}.get(restart_type, 0)
        return max(ticks, least) if ticks else ticks

    def _advance_restart_walk(self, tick: int) -> None:
        """After movement: give the taker the ball once they reach it."""
        walk = self._restart_walk
        if walk is None:
            return
        kicker, spot = walk["kicker"], walk["spot"]
        pos = self.gsm.state.players[kicker]["position"]
        away = math.dist(pos, self._place_of_the_taker(spot))
        waited = tick - walk["tick"]
        if self._penalty is not None and (walk.get("runs_up") != kicker or waited < walk.get("wait", 0) - RUN_UP_TICKS) \
                and waited < self._sim_float("restart_walk_max_ticks", 80) + RESTART_GRACE_TICKS \
                and not (self._area_is_clear() and (walk.get("runs_up") == kicker or away > 6.0)):
            # The referee does not let him run up before the others are out and he himself stands behind the ball.
            walk["wait"] = walk["changes"] = max(walk.get("wait", 0), walk.get("changes", 0), waited + RUN_UP_TICKS + 2)
        # In his run-up he kicks when he is at the ball: he neither stops there nor runs past it.
        runs_up = walk.get("runs_up") == kicker
        arrived = away <= (0.8 if runs_up else 0.2 if self._restart and self._restart["type"] == "throw_in" else RESTART_ARRIVAL_RADIUS)
        # Whoever is on his way gets his time. Only a taker who comes no nearer is put on the ball.
        if away < walk.get("nearest", math.inf) - 0.05 or walk.get("runner") != kicker:
            walk.update(nearest=away, progress=tick, runner=kicker)
        limit = self._longest_wait(walk)
        on_his_way = tick - walk["progress"] < RESTART_STUCK_TICKS and waited < limit + RESTART_GRACE_TICKS and (self._penalty is None or away < 6.0)      # the few steps of his run-up he makes himself
        overdue = waited >= limit and (limit < RESTART_STUCK_TICKS or not on_his_way)
        coming = self._ball_back is not None and self._ball_back["comes"] and not self._ball_is_back() and waited < limit + BALL_COMES_TICKS
        arrived, overdue = arrived and (self._ball_is_back() or waited >= limit) and not coming, overdue and not coming
        if arrived and waited >= walk.get("wait", 0) - (RUN_UP_TICKS if runs_up else 0) or overdue:
            self._restart_walk = None
            self._complete_restart(kicker, spot, tick, walk["offside_exempt"])

    @staticmethod
    def _composure_factor(player: dict, snap: dict, point: float = CALM_SHOT) -> float:
        """Accuracy under pressure compared with a player of ordinary nerves."""
        usual = (player["skill"] + player.get("discipline", player["skill"])) / 2.0
        calm = player.get("composure")
        if not isinstance(calm, (int, float)):
            return 1.0
        x, y = player["position"]
        nearest = min((math.hypot(p["position"][0] - x, p["position"][1] - y)
                       for p in snap["players"].values() if p["team"] != player["team"]), default=99.0)
        close = max(0.0, 1.0 - nearest / PRESSURE_RADIUS)
        return max(0.4, 1.0 + point * close * (calm - usual)) if abs(calm - usual) >= 1.0 else 1.0

    def _resolve_phase4(self, validated_actions: dict[str, Any], snap: dict, tick: int) -> set[str]:
        """Phase 4: Movement compute-all-then-commit + dribble contest.

        Returns dribble_consumed_tacklers — defender ids consumed by dribble (Phase 6 skips them).

        Args:
            validated_actions: Dict mapping player_id to validated Action objects from Phase 3
            snap: Game state snapshot from Phase 1
            tick: Current simulation tick

        Returns:
            Set of defender player_ids that were targeted by dribble contests
        """
        # Players reach every part of the pitch, whatever its size.
        field = snap.get("field")
        pitch_w = field.get("width", 100.0) if isinstance(field, dict) else 100.0
        pitch_h = field.get("height", 60.0) if isinstance(field, dict) else 60.0

        # Compute all moves first
        move_results: dict[str, tuple[tuple[float, float], str | None]] = {}
        for pid, action in validated_actions.items():
            if isinstance(action, Move):
                # Convert Action object to dict for PMS
                action_dict = {
                    "type": "move",
                    "dx": action.dx,
                    "dy": action.dy,
                    "speed": action.speed
                }
                player_state = self._movement_state(pid)
                final_pos, dribble_target = self.pms.resolve_movement(
                    pid, action_dict, player_state, snap,
                    field_width=pitch_w, field_height=pitch_h, dribble_range=DUEL_RANGE)
                move_results[pid] = (final_pos, dribble_target)

        self._move_with_momentum(validated_actions, move_results, snap)

        # Dribble contests (after all moves committed)
        dribble_consumed: set[str] = set()
        # Per-carrier dribble outcome records, surfaced via resolve_tick into
        # the merged action_records so the Event Log shows dribble moments.
        # Was silent before 2026-04-22 (only classifier wiring existed; no
        # actual records produced — every dribble contest invisible in logs).
        self._dribble_records = {}
        players_by_id = {p["player_id"]: p for p in snap["players"].values()}
        seed = self.gsm.seed  # Get seed from GameStateManager

        for pid, (_, dribble_target) in move_results.items():
            if dribble_target is None or self.physics.is_down(pid) or self.gsm.state.ball.get("in_hands") is True:
                continue
            carrier = players_by_id[pid]
            # Somebody is near. Does he, or another of them, get a foot to the ball?
            dribble_target = self.physics.nearest_to_ball(carrier, players_by_id, tick)
            if dribble_target is None:
                continue
            defender = players_by_id[dribble_target]
            attacker_power = ((carrier["dribbling"] + carrier["speed"]) / 2
                              * self._injury_factor(carrier))
            attacker_power *= self.physics.running_control(pid, carrier)
            attacker_power *= self.physics.shielding(carrier, defender) * self.physics.hold(carrier, defender) * self.physics.balance(pid)
            if self.physics.inspired(pid, tick):
                attacker_power *= FLAIR_DUEL
            defender_power = ((self._defending(defender) if not self._with_his_hands(defender) else 1.1 * defender.get("save", 10)) * self._injury_factor(defender)
                              * self.physics.footing(carrier, defender) * self.physics.balance(dribble_target) * POKE)
            prob = self._duel(attacker_power, defender_power)
            draw = hash_01(seed, tick, pid, dribble_target)
            if draw >= prob:  # FAIL → defender steals
                poked = self.physics.poked_out(self.gsm.state.ball["position"], dribble_target, tick)
                self.gsm.transfer_possession(pid, None if poked else dribble_target)
                if not poked and self._with_his_hands(defender):
                    self._gathers = dribble_target      # down at his feet: he has a hand on it and pulls it in
                # Whoever has just lost the ball needs a moment before he can win it back, like a man who was beaten.
                self.physics.beat(dribble_target, pid, tick)
                self._caught_out(pid, tick)
                if poked:
                    self.gsm.update_ball_velocity(poked)
                    self._last_touching_team = defender["team"]
                self._dribble_records[pid] = {
                    "dribble_result": "failed",
                    "dribble_target": dribble_target,
                }
            else:  # SUCCESS → carrier dribbles past
                self.physics.beat(pid, dribble_target, tick)
                self._dribble_records[pid] = {
                    "dribble_result": "success",
                    "dribble_target": dribble_target,
                }
            if self._just_received(pid, tick) or not self._takes_on(carrier, defender, snap.get("field")):
                # He is challenged while he takes the ball, or shields it, or runs away from the man:
                # a tackle, nobody is taken on. ("first_touch" is the name of the mark since the first case.)
                self._dribble_records[pid]["first_touch"] = True
            dribble_consumed.add(dribble_target)

        self._lose_ball_in_fall(players_by_id, tick)

        # Store for Story 006 (Phase 6) to read
        self.dribble_consumed = dribble_consumed
        self.move_results = move_results
        return dribble_consumed

    def _caught_out(self, pid: str, tick: int) -> None:
        """The ball has been taken off him. His weight is on the wrong foot, and he has to see it first: until then no leg goes out."""
        reads = self.gsm.build_player_state(pid).get("anticipation", 10)
        seconds = WRONG_FOOT - READS_IT * (reads if isinstance(reads, (int, float)) else 10)
        self._lost_it[pid] = tick
        self.gsm.record_action_cooldown(pid, tick, round(seconds * self._ticks_per_second()))

    def _ticks_per_second(self) -> float:
        rate = getattr(getattr(getattr(self.gsm, "config", None), "match", None), "tick_rate", 10)
        return float(rate) if isinstance(rate, (int, float)) and not isinstance(rate, bool) else 10.0

    def _just_received(self, pid: str, tick: int) -> bool:
        """Less than half a second since the player got the ball?"""
        since = self.gsm.get_last_action_tick(pid)
        return isinstance(since, int) and 0 <= tick - since < FIRST_TOUCH_SECONDS * self._ticks_per_second()

    def _takes_on(self, carrier: dict, defender: dict, field: dict | None) -> bool:
        """Does he run at this man, or past him, towards the goal?"""
        if not field:
            return True
        ahead = 1.0 if field[f"{'team_b' if carrier['team'] == 'team_a' else 'team_a'}_goal_x"] > field["width"] / 2.0 else -1.0
        vx, vy = (v * self._ticks_per_second() for v in carrier["velocity"])
        speed = math.hypot(vx, vy)
        return (speed > TAKE_ON_SPEED and vx * ahead > 0.4 * speed
                and (defender["position"][0] - carrier["position"][0]) * ahead > -0.3)

    def _run_out(self, pid: str, tick: int) -> bool:
        """Whoever takes the ball over a line has put it out of play: the line decides, not his body."""
        if self._restart_kick_pid is not None or self._restart_walk is not None or not self.physics.run_out(pid, tick):
            return False
        self.gsm.transfer_possession(pid, None)
        self.physics.let_go()
        self.gsm.record_action_cooldown(pid, tick)
        self._last_touching_team = self.gsm.state.players[pid]["team"]
        self._last_ball_action_pid = pid
        self._last_shot_distance = None
        return True

    def _lose_ball_in_fall(self, players: dict, tick: int) -> None:
        """A carrier who is knocked down leaves the ball: it rolls on the way he was going (issue #329)."""
        pid = self.gsm.state.ball["carrier_id"]
        if pid is None or self._pending_kick is not None or not self.physics.is_down(pid) or self.gsm.state.ball.get("in_hands") is True:
            return
        self.gsm.transfer_possession(pid, None)
        self.gsm.record_action_cooldown(pid, tick)
        self.physics.spill(pid, players[pid], tick)
        self._last_touching_team = players[pid]["team"]
        self._last_ball_action_pid = None

    def _move_with_momentum(self, actions: dict[str, Any], move_results: dict,
                            snap: dict) -> None:
        """Issue #129: treat each move as an intent and let physics carry it out.

        Updates `move_results` in place with where everyone really ends up.
        """
        intents = {}
        for pid, (target, _) in move_results.items():
            pos = snap["players"][pid]["position"]
            if self._restart_walk is not None and pid == self._restart_walk["kicker"] and isinstance(actions.get(pid), Move):
                # The line does not stop who fetches the ball or takes the throw-in.
                dx, dy = compute_move_result((50.0, 50.0), {"type": "move", "dx": actions[pid].dx, "dy": actions[pid].dy, "speed": actions[pid].speed},
                                             snap["players"][pid]["speed"], 100.0, 100.0)
                target = (dx - 50.0 + pos[0], dy - 50.0 + pos[1])
            intents[pid] = (target[0] - pos[0], target[1] - pos[1])
        coasting = {pid for pid, a in actions.items() if isinstance(a, Tackle)}
        # Waiting out the cooldown after a first touch is not a full stop.
        coasting |= self._cooldown_blocked.keys()
        # Whoever kicks the ball, or waits to do so, plants his foot.
        settling = {pid for pid, a in actions.items() if isinstance(a, (Pass, Shoot, Clear))}
        settling |= {pid for pid, kind in self._cooldown_blocked.items() if kind != "Tackle"}
        positions = self.physics.move_players(intents, coasting, snap,
                                              self._min_player_separation(), settling)
        for pid, pos in positions.items():
            _, dribble_target = move_results.get(pid, (None, None))
            move_results[pid] = (pos, dribble_target)

    def _kick_off_ground(self, record: dict, launch: dict) -> dict:
        """Add flight details of a 3D kick to its action record."""
        if launch.get("loft"):
            record["loft"] = launch["loft"]
        if "aim_height" in launch:
            record["aim_height"] = launch["aim_height"]
        return record

    def _resolve_phase5(self, validated_actions: dict[str, Any], snap: dict, tick: int, current_carrier: str | None) -> dict[str, dict]:
        """GDD Rule 9, 10, 11 — ball action by current carrier.

        Phase 5: Pass and Shoot resolution. Only the player who holds ball possession
        after Phase 4 can execute Pass or Shoot actions. Sets ball velocity, landing zone,
        and transfers possession to None.

        Args:
            validated_actions: Dict mapping player_id to validated Action objects from Phase 3
            snap: Game state snapshot from Phase 1
            tick: Current simulation tick
            current_carrier: Player ID who currently has the ball (None if no carrier)

        Returns:
            Dict mapping player_id to ball action record dict with action details
        """
        if current_carrier is None:
            return {}

        action = validated_actions.get(current_carrier)
        if not isinstance(action, (Pass, Shoot, Clear)):
            return {}

        self._meant = None
        passer = next(p for p in snap["players"].values() if p["player_id"] == current_carrier)
        if self._at_his_feet(current_carrier):
            # The kick starts where the ball is, not where he is.
            passer = {**passer, "position": self.physics.before_the_kick(current_carrier)}
        elif self._pending_kick is not None and self._pending_kick[0] == current_carrier and isinstance(self.gsm.state.ball, dict):
            passer = {**passer, "position": self.gsm.state.ball["position"]}
        seed = self.gsm.seed
        skill = passer["skill"]
        # Specialised attributes (added 2026-04-23). Falls back to skill
        # when not set so old fixtures behave identically.
        passing_attr = passer.get("passing", skill)
        # Effective skill = (2 * specialised + skill) / 3. Specialist
        # dominates the result while skill still cushions a poor specialist
        # / lifts a good generalist by ~33%.
        pass_eff_skill = (2.0 * passing_attr + skill) / 3.0
        # Health multiplier (added 2026-04-23): a tired passer/shooter
        # gets a wider spread. Compounds with the specialised blend so
        # a fresh specialist still beats an exhausted specialist by a
        # lot, but a tired specialist still beats a fresh generalist.
        h_factor = self._health_factor(passer)
        pass_eff_skill *= h_factor
        # Issue #216: with an opponent close, a calm player loses less of it.
        calm = self._composure_factor(passer, snap, CALM_PASS)
        pass_eff_skill = min(20.0, pass_eff_skill * calm)

        # Per ADR-0018 (2026-04-22): continuous skill-based deviation. The
        # spread_factor exponent (0.7) flattens the high-skill tail so a
        # rating of ≥15 feels precise but not robotic. eff_skill=20 → 0
        # deviation. Pass and Shoot use their specialised effective skill;
        # fall back is identical to the prior behaviour.
        pass_spread = max(0.0, 1.0 - pass_eff_skill / 20.0) ** 0.7
        shot_error = shot_spread(self._shooting_skill(passer, snap))

        if isinstance(action, (Pass, Clear)):
            self._last_shot_distance = None

        if isinstance(action, Clear):
            # Issue #30: a clearance goes long and upfield, not at the goal.
            opp_goal_x = snap["field"]["team_b_goal_x"] if passer["team"] == "team_a" else snap["field"]["team_a_goal_x"]
            pos = passer["position"]
            upfield = 0.0 if opp_goal_x > pos[0] else math.pi
            # Mirror the angle when attacking -x so a positive angle always
            # steers toward larger y, whichever way the team plays.
            steer = math.radians(action.angle) * (1.0 if upfield == 0.0 else -1.0)
            draw = hash_01(seed, tick, current_carrier, "clear_dev_angle")
            heading = upfield + steer + (draw - 0.5) * 2.0 * pass_spread * CLEAR_MAX_ANGLE_SPREAD
            reach = CLEAR_BASE_DISTANCE + CLEAR_DISTANCE_PER_POWER * action.power
            landing_pos = (pos[0] + math.cos(heading) * reach, pos[1] + math.sin(heading) * reach)
            self._release_ball(passer, snap)
            record = {"action": "Clear", "result": "ok", "landing_pos": landing_pos}
            launch = self.physics.clear_velocity(heading, reach, action.power)
            self.physics.launch(current_carrier, launch, tick)
            self._kick_off_ground(record, launch)
            return {current_carrier: record}

        if isinstance(action, Pass):
            # ADR-0018 F1: continuous deviation, modulated by effective passing
            # skill; direction uniform on the circle.
            dev_mag_draw = hash_01(seed, tick, current_carrier, "pass_dev_mag")
            dev_ang_draw = hash_01(seed, tick, current_carrier, "pass_dev_angle")
            mag = kick_spread(pass_eff_skill) * pass_miss(dev_mag_draw) * self._pass_max_deviation()
            mag *= self._pass_error_scale(passer, snap, action.target_pos)
            px, py = passer["position"]
            heading = math.atan2(action.target_pos[1] - py, action.target_pos[0] - px)
            mag *= self.physics.kick_error(current_carrier, heading, pass_eff_skill)
            ang = dev_ang_draw * 2 * math.pi
            landing_pos = (
                action.target_pos[0] + math.cos(ang) * mag,
                action.target_pos[1] + math.sin(ang) * mag,
            )

            loft = (action.loft if action.loft is not None
                    else self.physics.choose_loft(passer, snap, action.target_pos))
            receiver = self.physics.intended_receiver(
                passer, snap, action.target_pos, action.power, loft)
            # Before _release_ball: it forgets that this is a restart.
            launch = self.physics.pass_velocity(passer, landing_pos, action.power, loft)
            self._release_ball(passer, snap)
            self.physics.launch(current_carrier, {**launch, "receiver": receiver}, tick)

            # Always "ok" (ADR-0018): landing_pos against target_pos shows how
            # far off the pass was.
            record = {"action": "Pass", "result": "ok", "landing_pos": landing_pos}
            self._kick_off_ground(record, launch)
            if receiver is not None:
                record["receiver"] = receiver
            return {current_carrier: record}

        else:  # Shoot
            aim = self._aim_shot(passer, snap, action, shot_error, tick)
            self.gsm.transfer_possession(current_carrier, None)
            self._ball_just_passed = True
            self._last_touching_team = passer["team"]
            self._last_ball_action_pid = current_carrier
            self._blocked_by = (None, None)

            # Issue #38 (Law 13): the kick puts the ball in play.
            if self._pending_kick is not None and current_carrier == self._pending_kick[0]:
                self._pending_kick = None

            # Issue #31: a shot is a fresh touch — void any pending offside
            # flags (v1 judges offside only at Pass moments) and consume any
            # restart-kick exemption.
            self._offside_pids_at_pass.clear()
            self._restart_kick_pid = None

            record = self._shot_record(aim)
            if self._penalty is not None and self._penalty["taker"] == current_carrier:
                launch = self.physics.penalty_velocity(passer, self._penalty, tick)
                self.physics.launch(current_carrier, launch, tick)
                self._kick_off_ground(record, launch)
                record["penalty_kick"] = True
                record["xg"] = set_pieces.PENALTY_XG
                self._penalty = None
            else:
                launch = self.physics.shot_velocity(passer, aim["heading"], action, aim["spread"], tick)
                self.physics.launch(current_carrier, launch, tick)
                self._kick_off_ground(record, launch)
            return {current_carrier: record}

    def _aim_shot(self, shooter: dict, snap: dict, action: Shoot, spread: float, tick: int) -> dict:
        """Where a shot goes: what he wants, plus his error. `spread` is the error of his ability alone.

        ADR-0018: the base direction is the middle of the goal, `action.angle` is relative to it.
        """
        pid, (x, y) = shooter["player_id"], shooter["position"]
        goal_x = snap["field"]["team_b_goal_x"] if shooter["team"] == "team_a" else snap["field"]["team_a_goal_x"]
        goal_top, goal_bottom = snap["field"].get("goal_top", 35.0), snap["field"].get("goal_bottom", 25.0)
        centre_y = (goal_top + goal_bottom) / 2.0
        wanted = math.atan2(centre_y - y, goal_x - x) + math.radians(action.angle)
        # A shot is hit through the run more often than a pass, so it suffers less.
        rush = self.physics.kick_error(pid, wanted, self._shooting_skill(shooter, snap))
        far = math.hypot(goal_x - x, centre_y - y)
        spread *= (1.0 + 0.3 * (rush - 1.0)) / self._helps_to_aim(far)
        spread *= 1.0 + HARRIED * self.physics.harried(shooter, snap["players"], wanted)
        draw = hash_01(self.gsm.seed, tick, pid, "shot_dev_angle")
        angle = abs(math.atan2(goal_top - y, abs(goal_x - x)) - math.atan2(goal_bottom - y, abs(goal_x - x)))
        return {"heading": wanted + (draw - 0.5) * 2.0 * spread * self._shot_max_angle(), "spread": spread,
                "distance": far, "goal_angle": angle}

    def _shot_record(self, aim: dict) -> dict:
        """Issue #30: chance quality for the event log and match reports."""
        self._last_shot_distance = aim["distance"]
        return {"action": "Shoot", "result": "ok", "shot_distance": round(aim["distance"], 2),
                "xg": round(expected_goals(aim["distance"], aim["goal_angle"]), 3)}

    def _shooting_skill(self, player: dict, snap: dict) -> float:
        """What counts when he shoots: `shooting` twice, `skill` once, less when he is tired or an opponent is close."""
        rating = (2.0 * player.get("shooting", player["skill"]) + player["skill"]) / 3.0 * self._health_factor(player)
        return min(20.0, rating * self._composure_factor(player, snap))

    def _release_ball(self, passer: dict, snap: dict) -> None:
        """Shared bookkeeping for a played (not shot) ball: Pass and Clear."""
        pid = passer["player_id"]
        self.gsm.transfer_possession(pid, None)
        self._ball_just_passed = True
        self._last_touching_team = passer["team"]
        self._last_ball_action_pid = pid
        self._blocked_by = (None, None)

        # Issue #38 (Law 13): the kick puts the ball in play.
        if self._pending_kick is not None and pid == self._pending_kick[0]:
            self._pending_kick = None

        # Issue #31 (Law 11): no offside directly from a goal kick, throw-in,
        # or corner. Any other kick snapshots offside positions now; the
        # offence (if any) fires in Phase 7 when a flagged player controls it.
        if pid == self._restart_kick_pid:
            self._offside_pids_at_pass.clear()
        else:
            self._capture_offside_at_pass(passer, snap)
        self._restart_kick_pid = None

    def _resolve_phase6(self, validated_actions: dict[str, Any], snap: dict, tick: int) -> dict[str, dict]:
        """GDD Rule 12 — Tackle resolution phase.

        Phase 6: For each player whose validated action is Tackle (excluding those in
        dribble_consumed from Phase 4), resolve in player_id ascending order:
        - Range check (post-move committed positions): > TACKLE_RANGE → out_of_range
        - If ball.carrier_id != target_player_id (ball changed hands): no-op
        - PAM F4: prob = tackler.strength / (tackler.strength + target.strength)
        - draw = hash_01(tick, tackler_id, target_id)
        - If draw < prob AND target has ball: transfer_possession(target_id, tackler_id)

        Args:
            validated_actions: Dict mapping player_id to validated Action objects from Phase 3
            snap: Game state snapshot from Phase 1
            tick: Current simulation tick

        Returns:
            Dict mapping player_id to tackle record dict with action details
        """
        # Per simulation config (was hard-coded 1.5u). Default 2.0u — see
        # SimulationConfig.tackle_range comment + tech-debt register.
        TACKLE_RANGE = self._tackle_range()

        tackle_records: dict[str, dict] = {}

        # Get all tacklers, excluding those consumed by dribble in Phase 4
        tacklers = [
            (pid, action) for pid, action in validated_actions.items()
            if isinstance(action, Tackle) and pid not in self.dribble_consumed
        ]

        # Sort by player_id ascending (string sort works for "team_a_0"..."team_b_4")
        tacklers.sort(key=lambda x: x[0])

        players_by_id = {p["player_id"]: p for p in snap["players"].values()}

        self._foul_in_contact(validated_actions, snap, tick, tackle_records)
        self._foul_beaten_defenders(validated_actions, snap, tick, tackle_records)

        for tackler_id, action in tacklers:
            target_id = action.target_player_id
            if tackler_id in tackle_records:
                continue            # he ran into a man and was penalised for it

            # Range check using POST-COMMIT positions from Phase 4
            # For movers: use move_results final_pos; for non-movers: use snap position
            if hasattr(self, 'move_results') and tackler_id in self.move_results:
                tackler_pos = self.move_results[tackler_id][0]  # (final_pos, dribble_target)
            else:
                tackler_pos = players_by_id[tackler_id].get("position", (0.0, 0.0))

            if hasattr(self, 'move_results') and target_id in self.move_results:
                target_pos = self.move_results[target_id][0]  # (final_pos, dribble_target)
            else:
                target_pos = players_by_id[target_id].get("position", (0.0, 0.0))

            # He goes for the ball: how far is it for his foot, round the man if he has to?
            dist = math.dist(tackler_pos, target_pos)
            if self.gsm.state.ball["carrier_id"] == target_id and self.gsm.state.ball.get("in_hands") is not True:
                dist = self.physics.way_to_ball(players_by_id[target_id], players_by_id[tackler_id])

            if dist > TACKLE_RANGE:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "out_of_range"}
                if self._only_the_man(action, players_by_id[tackler_id], players_by_id[target_id], math.dist(tackler_pos, target_pos), tick):
                    self._resolve_foul(tackler_id, target_id, snap, tick, tackle_records)
                continue

            # Re-read carrier_id (may have changed in Phase 4 dribble or Phase 5 pass)
            current_carrier = self.gsm.state.ball["carrier_id"]

            if current_carrier != target_id:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_carrier_changed"}
                continue
            if self.gsm.state.ball.get("in_hands") is True:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "in_hands"}
                continue

            # Issue #38 (Law 13): the ball is not in play while a free kick
            # is pending — the taker cannot be tackled.
            if self._pending_kick is not None and target_id == self._pending_kick[0]:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_restart_pending"}
                continue

            # Issue #38 (IFAB Law 12): foul check. An aggressive challenge
            # may be a foul instead of a clean contest — the foul preempts
            # the tackle outcome entirely. Probability scales linearly with
            # the tackler's `offensive` rating (neutral at 10).
            if self._fouls_enabled():
                foul_prob = self._foul_probability(
                    self._tackle_foul_base(), tackler_id,
                    _force(action) ** 2 * _challenge_risk(players_by_id[tackler_id], players_by_id[target_id], self._ticks_per_second(),
                                                          self.physics.cover(players_by_id[target_id], players_by_id[tackler_id])))
                foul_draw = hash_01(self.gsm.seed, tick, tackler_id, "foul")
                if foul_draw < foul_prob:
                    self._resolve_foul(tackler_id, target_id, snap, tick,
                                       tackle_records)
                    continue

            # PAM F4: tackle contest
            tackler = players_by_id[tackler_id]
            target = players_by_id[target_id]

            # Get strength from player_state since it's not in snap
            tackler_state = self.gsm.build_player_state(tackler_id)
            target_state = self.gsm.build_player_state(target_id)

            tackler_strength = self._defending(tackler_state)
            target_strength = self._ball_security(target_state)
            target_strength *= self.physics.running_control(target_id, target)
            # Who comes from behind has the man between himself and the ball: he has to go round him (issue #329).
            body_between = self.physics.shielding(target, tackler)
            holds = self.physics.hold(target, tackler, lunge=LUNGE)
            target_strength *= body_between * holds
            # Issue #38: offensive rating weights tackle effectiveness —
            # the other half of the aggression trade-off (more fouls, but
            # stronger challenges).
            t_off = tackler_state.get("offensive", 10)
            if isinstance(t_off, int):
                tackler_strength *= 1.0 + OFFENSIVE_TACKLE_WEIGHT * (t_off - 10) / 10.0
            # Health-factor multiplier (added 2026-04-23): a tired
            # tackler hits weaker; a tired carrier resists less. Both
            # sides of the contest get scaled.
            tackler_strength *= self._health_factor(tackler_state)
            target_strength *= self._health_factor(target_state)
            tackler_strength *= (0.6 + 0.4 * _force(action)) * self.physics.balance(tackler_id)

            # Per ADR-0018 (2026-04-22): 3-outcome resolution.
            # Base contest: how well the tackler defends against the carrier's hold
            # on the ball (issue #135).
            # Of that "win zone", `tackle_clean_share` is a clean take; the rest
            # is a deflection (ball squirts loose). Even on a "lose", a
            # `tackle_blocked_floor` chance of deflection accounts for physical
            # contact dislodging the ball without giving it cleanly.
            prob = self._duel(tackler_strength, target_strength * self.physics.balance(target_id))
            clean_share = self._tackle_clean_share()
            blocked_floor = self._tackle_blocked_floor() / (body_between * holds)
            controlled_prob = prob * clean_share
            blocked_prob = prob * (1.0 - clean_share) + blocked_floor
            # Clamp so we don't exceed 1.0 in extreme settings.
            if controlled_prob + blocked_prob > 1.0:
                blocked_prob = max(0.0, 1.0 - controlled_prob)

            draw = hash_01(self.gsm.seed, tick, tackler_id, target_id)

            if draw < controlled_prob:
                # CONTROLLED: clean take. Check that target still has ball
                # (an earlier tackle this tick may have already taken it).
                if self.gsm.state.ball["carrier_id"] == target_id:
                    self.gsm.transfer_possession(target_id, tackler_id)
                    self._caught_out(target_id, tick)
                    # Track for OOB attribution (FIFA Laws 15-17 restarts).
                    self._last_touching_team = tackler["team"]
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "controlled"}
                else:
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_carrier_changed"}
            elif draw < controlled_prob + blocked_prob:
                # BLOCKED: he gets a foot to it and it rolls away, at 4 to 12 m/s. Skip if
                # the target no longer has the ball.
                if self.gsm.state.ball["carrier_id"] == target_id:
                    self.gsm.transfer_possession(target_id, None)
                    self._caught_out(target_id, tick)
                    speed_min = self._tackle_block_speed_min()
                    speed_max = self._tackle_block_speed_max()
                    speed_draw = hash_01(self.gsm.seed, tick, tackler_id, "tackle_block_speed")
                    angle_draw = hash_01(self.gsm.seed, tick, tackler_id, "tackle_block_angle")
                    speed = speed_min + speed_draw * (speed_max - speed_min)
                    # The ball goes where the foot was going, more or less, not back through the man.
                    way = tackler.get("velocity") or (0.0, 0.0)
                    if math.hypot(*way) < 0.1:
                        way = (target_pos[0] - tackler["position"][0], target_pos[1] - tackler["position"][1])
                    angle = math.atan2(way[1], way[0]) + math.radians(160.0) * (angle_draw - 0.5)
                    angle = self.physics.deflection(self.gsm.state.ball.get("position", target_pos), angle, tackler_id, tick)
                    self.gsm.update_ball_velocity((math.cos(angle) * speed, math.sin(angle) * speed))
                    # Tackler deflected the ball — they're the last toucher
                    # for OOB-restart attribution.
                    self._last_touching_team = tackler["team"]
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "blocked"}
                else:
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_carrier_changed"}
            else:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "failed"}
                if self._only_the_man(action, tackler, target, math.dist(tackler_pos, target_pos), tick):
                    self._resolve_foul(tackler_id, target_id, snap, tick, tackle_records)

        return tackle_records

    def _only_the_man(self, action: Tackle, tackler: dict, target: dict, apart: float, tick: int) -> bool:
        """He went in from behind and did not get the ball: he has hit the man, unless he pulled out in time (Law 12)."""
        if (not self._fouls_enabled() or self.gsm.state.ball["carrier_id"] != target["player_id"] or self.gsm.state.ball.get("in_hands") is True
                or self._pending_kick is not None or apart > CONTACT or self.physics.cover(target, tackler) < FROM_BEHIND):
            return False
        temper = self._temper(self.gsm.build_player_state(tackler["player_id"]))
        (ax, ay), (bx, by) = tackler.get("velocity") or (0.0, 0.0), target.get("velocity") or (0.0, 0.0)
        faster = min(9.0, math.hypot(ax - bx, ay - by) * self._ticks_per_second())        # who arrives at speed cannot pull out
        pulls_out = max(0.1, min(0.95, 1.0 - _force(action) ** 2 * 0.1 * faster * (1.0 + 0.08 * (ORDINARY_TEMPER - temper))))
        return hash_01(self.gsm.seed, tick, tackler["player_id"], "only_the_man") >= pulls_out

    @staticmethod
    def _temper(player: dict) -> float:
        """How well he keeps his temper. Who was described before issue #458 has only `discipline`."""
        temper = player.get("temperament", player.get("discipline", ORDINARY_TEMPER))
        return temper if isinstance(temper, (int, float)) else ORDINARY_TEMPER      # mock GSM in legacy tests

    def _foul_probability(self, base: float, pid: str, force: float) -> float:
        """Chance that this player's challenge is a foul: his own aggression and
        temper count, how hard he chose to go in, and from where and how fast.

        It does not depend on the length of the match: a short match simply has
        fewer fouls."""
        player = self.gsm.build_player_state(pid)
        offensive = player.get("offensive", 10)
        if not isinstance(offensive, int):
            offensive = 10  # mock GSM in legacy tests
        return base * force * (offensive / 10.0) * (1.0 + 0.1 * (ORDINARY_TEMPER - self._temper(player)))

    def _foul_beaten_defenders(self, actions: dict[str, Any], snap: dict, tick: int, records: dict) -> None:
        """A defender who has just been dribbled past sometimes brings the man down, seldom if he did not tackle."""
        if not self._fouls_enabled():
            return
        base = self._sim_float("beaten_foul_base", 0.40)
        for carrier, record in self._dribble_records.items():
            if record.get("dribble_result") != "success" or self._pending_kick is not None:
                continue
            defender = record["dribble_target"]
            if self.gsm.state.ball["carrier_id"] != carrier:
                continue
            tackle = actions.get(defender)
            force = _force(tackle) ** 2 if isinstance(tackle, Tackle) else LETS_HIM_GO
            risk = _challenge_risk(snap["players"][defender], snap["players"][carrier], self._ticks_per_second())
            chance = self._foul_probability(base, defender, force * risk)
            if hash_01(self.gsm.seed, tick, defender, "foul_beaten") < chance:
                self._resolve_foul(defender, carrier, snap, tick, records)

    def _foul_in_contact(self, actions: dict[str, Any], snap: dict, tick: int, records: dict) -> None:
        """Whoever costs an opponent his footing in the fight for the ball may have fouled him (issue #329).

        Judged like a tackle: from behind and at speed more often, shoulder to shoulder seldom.
        One who runs into the man he tackles is judged for the tackle, not twice.
        """
        climbs, self.physics.climbs = self.physics.climbs, []
        if not self._fouls_enabled() or self._pending_kick is not None or self._restart_walk is not None:
            return
        for by, on, way in climbs:
            if self._is_in_penalty_area(tuple(snap["players"][by]["position"]), snap["players"][by]["team"], snap):
                way *= IN_HIS_OWN_BOX
            if self._pending_kick is None and self._restart_walk is None and hash_01(self.gsm.seed, tick, by, "foul_air") < self._foul_probability(CLIMBS, by, way):
                self._resolve_foul(by, on, snap, tick, records)
                if by in records:
                    records[by]["in_the_air"] = True
        ball = snap["ball"]["position"]
        for hit in self.physics.hits:
            victim, hitter = snap["players"][hit["player"]], snap["players"][hit["by"]]
            if not hit["was_hit"] or self._pending_kick is not None or self._restart_walk is not None:
                continue
            tackle = actions.get(hit["by"])
            if isinstance(tackle, Tackle) and tackle.target_player_id == hit["player"]:
                continue
            if min(math.dist(ball, victim["position"]), math.dist(ball, hitter["position"])) > CONTACT_FOUL_RANGE:
                continue
            if tick - self._lost_it.get(hit["by"], -10**9) < WRONG_FOOT * self._ticks_per_second():
                continue            # the ball was taken off him in this meeting of two bodies: he did not run into anybody
            risk = _challenge_risk(hitter, victim, self._ticks_per_second()) * min(1.5, hit["force"])
            if self._is_in_penalty_area(tuple(hitter["position"]), hitter["team"], snap):
                risk *= SHOVES_IN_HIS_BOX
            chance = self._foul_probability(self._tackle_foul_base(), hit["by"], risk)
            if hash_01(self.gsm.seed, tick, hit["by"], "foul_contact") < chance:
                self._resolve_foul(hit["by"], hit["player"], snap, tick, records)
                if hit["by"] in records:
                    records[hit["by"]]["push"] = True

    def _resolve_foul(self, tackler_id: str, target_id: str, snap: dict,
                      tick: int, tackle_records: dict) -> None:
        """Issue #38 — IFAB Law 12: a tackle has committed a foul.

        Severity (one hash_01 draw): excessive force → red card; reckless →
        yellow card; careless → no card (Law 12 disciplinary scale). A red
        card or a second yellow sends the player off via gsm.record_card.
        Restart (Laws 13/14): penalty kick if the foul is inside the fouling
        team's own penalty area, else a direct free kick at the foul spot.
        """
        players_by_id = {p["player_id"]: p for p in snap["players"].values()}
        tackler = players_by_id[tackler_id]
        target = players_by_id[target_id]
        fouling_team = tackler["team"]
        fouled_team = target["team"]

        # Foul spot = where the offence occurred = the carrier's position
        # (post-Phase-4 commit when available).
        if hasattr(self, "move_results") and target_id in self.move_results:
            foul_spot = self.move_results[target_id][0]
        else:
            foul_spot = target.get("position", (0.0, 0.0))

        # Severity roll (Law 12: careless / reckless / excessive force).
        red_share = self._foul_red_share()
        yellow_share = self._foul_yellow_share()
        sev_draw = hash_01(self.gsm.seed, tick, tackler_id, "foul_severity")
        if sev_draw < red_share:
            severity, card = "excessive_force", "red"
        elif sev_draw < red_share + yellow_share:
            severity, card = "reckless", "yellow"
        else:
            severity, card = "careless", None

        looks = self._looks_for(severity, "field" in snap and self._is_in_penalty_area(foul_spot, fouling_team, snap), tackler_id, tick)
        if looks and "field" in snap:
            record = self._wait_for_the_whistle(tackler_id, target_id, severity, card, foul_spot, snap, tick, looks)
            if record is not None:
                tackle_records[tackler_id] = record
            return

        stands = self._advantage_after(tackler_id, target_id, severity, foul_spot, snap, tick)
        if stands is not None:
            if card is not None:
                self._cards_due.append((tackler_id, card, tick, None))
            tackle_records[tackler_id] = {
                "action": "Tackle", "result": "foul", "foul_severity": severity, "fouled_player": target_id,
                "advantage": "played", "kept_his_feet": stands, **({"card_due": card} if card else {}),
            }
            return

        # One foul at a time: with a second one the referee stops, and the first is forgotten but for its card.
        self._advantage = None
        sent_off = False
        if card is not None and hasattr(self.gsm, "record_card"):
            try:
                sent_off = self.gsm.record_card(tackler_id, card) is True
            except Exception:
                sent_off = False  # mock GSM in legacy tests

        record = {
            "action": "Tackle",
            "result": "foul",
            "foul_severity": severity,
            "fouled_player": target_id,
        }
        if card is not None:
            record["card"] = card
        if sent_off:
            record["sent_off"] = True
        tackle_records[tackler_id] = record

        # He is brought down: he does not run on, and needs a moment to get up.
        self.gsm.stop_player(target_id)
        self._down[target_id] = tick + round(DOWN_SECONDS * self._ticks_per_second())

        # Restart: penalty (Law 14) vs direct free kick (Law 13).
        if self._is_in_penalty_area(foul_spot, fouling_team, snap):
            self._resolve_penalty_kick(fouling_team, fouled_team, foul_spot,
                                       tackler_id, snap, tick, tackle_records,
                                       card=card, sent_off=sent_off)
        else:
            self._apply_foul_free_kick(fouling_team, fouled_team, foul_spot,
                                       tackler_id, snap, tick, tackle_records,
                                       card=card, sent_off=sent_off, fouled=target_id)

    def _looks_for(self, severity: str, in_the_area: bool, offender: str, tick: int) -> int:
        """Ticks from the foul to the referee's decision. Before he gives a penalty he makes sure."""
        usual = self._sim_float("whistle_seconds", 0.0) * advantage.LOOKS[severity] * (advantage.LOOKS_IN_THE_AREA if in_the_area else 1.0)
        if usual <= 0.0:
            return 0
        spread = advantage.LOOK_SPREAD ** (2.0 * hash_01(self.gsm.seed, tick, offender, "whistle") - 1.0)
        return max(2, round(usual * spread * self._ticks_per_second()))

    def _wait_for_the_whistle(self, offender: str, victim: str, severity: str, card: str | None, spot: tuple[float, float],
                              snap: dict, tick: int, looks: int) -> dict | None:
        """The foul has happened and play goes on: the referee has seen it, but has not decided yet."""
        before = self._advantage
        if before is not None and before["looks_until"] is not None:
            # He is still busy with the foul before this one: all of it is one scramble to him.
            return None
        players = self.gsm.state.players
        team, others = players[victim]["team"], players[offender]["team"]
        stays = self._keeps_his_feet(victim, severity, tick)
        self._fouled_man(victim, stays, tick)
        goal_x = snap["field"][f"{others}_goal_x"]
        self._advantage = {"offender": offender, "victim": victim, "team": team, "fouling_team": others, "spot": tuple(spot), "tick": tick,
                           "looks_until": tick + looks, "until": None, "way": 1.0 if goal_x > snap["field"]["width"] / 2.0 else -1.0, "hurt": None,
                           "severity": severity, "card": card, "in_the_area": self._is_in_penalty_area(spot, others, snap)}
        return {"action": "Tackle", "result": "foul", "foul_severity": severity, "fouled_player": victim, "whistle": "waits", "kept_his_feet": stays}

    def _keeps_his_feet(self, victim: str, severity: str, tick: int) -> bool:
        """A light foul costs a strong man a stumble, a hard one brings most men down."""
        return not self.physics.is_down(victim) and hash_01(self.gsm.seed, tick, victim, "keeps_his_feet") \
            < (0.25 + 0.025 * self.gsm.build_player_state(victim).get("strength", 10)) * (1.0 if severity == "careless" else 0.4)

    def _fouled_man(self, victim: str, stays: bool, tick: int) -> None:
        """What the foul does to him and to the ball at his feet."""
        if stays:
            self.physics.unsettle(victim)
            return
        players = self.gsm.state.players
        if self.gsm.state.ball["carrier_id"] == victim:
            self.gsm.transfer_possession(victim, None)
            self.physics.spill(victim, players[victim], tick)
            self._last_touching_team = players[victim]["team"]
        self.physics.bring_down(victim)
        self.gsm.stop_player(victim)
        self._down[victim] = tick + round(DOWN_SECONDS * self._ticks_per_second())

    def _advantage_after(self, offender: str, victim: str, severity: str, spot: tuple[float, float], snap: dict, tick: int) -> bool | None:
        """Law 5. None: the referee stops play. Otherwise he lets it go on, and this says whether the fouled man stayed on his feet.

        Never for a foul that costs a red card, in the penalty area, or while he still waits for another advantage.
        """
        players = self.gsm.state.players
        if not self._sim_flag("advantage_enabled") or severity == "excessive_force" or self._advantage is not None \
                or not isinstance(players, dict) or "field" not in snap:
            return None
        team, others = players[victim]["team"], players[offender]["team"]
        if self._is_in_penalty_area(spot, others, snap):
            return None
        ball = self.gsm.state.ball
        has_it = ball["carrier_id"] == victim
        stays = self._keeps_his_feet(victim, severity, tick)
        down = {pid for pid in players if self.physics.is_down(pid) or self._down.get(pid, 0) > tick} | (set() if stays else {victim})
        # What he sees a moment later: a man who goes down leaves the ball rolling on.
        seen = {**ball, "carrier_id": None, "velocity": tuple(0.8 * v for v in players[victim]["velocity"])} if has_it and not stays else ball
        goal_x, width = snap["field"][f"{others}_goal_x"], snap["field"]["width"]
        if not advantage.promises(self._available_players(), seen, team, offender, down, goal_x, width, self._ticks_per_second()):
            return None
        self._fouled_man(victim, stays, tick)
        self._advantage = {"looks_until": None, "in_the_area": False, "offender": offender, "victim": victim, "team": team, "fouling_team": others, "spot": spot, "tick": tick,
                           "until": tick + round(advantage.WAIT_SECONDS * self._ticks_per_second()), "way": 1.0 if goal_x > width / 2.0 else -1.0, "hurt": None}
        return stays

    def _follow_advantage(self, snap: dict, tick: int, records: dict) -> None:
        """Has the advantage come? If it has not, the referee goes back to the foul."""
        waiting = self._advantage
        if waiting is None:
            return
        if tick <= waiting["tick"] and waiting["hurt"] is None and "system" not in records:
            return
        if waiting["looks_until"] is not None and not self._decides(waiting, snap, tick, records):
            return
        outcome = "whistle" if waiting.get("whistle") else advantage.verdict(waiting, tick, records, self.gsm.state.ball, self.gsm.state.players, self._last_touching_team)
        if outcome is None:
            return
        self._advantage = None
        if outcome == "came":
            records.setdefault("system", {"action": "Hold", "result": "ok", "tick": tick})["advantage"] = "came"
            return
        offender, victim = waiting["offender"], waiting["victim"]
        # Whatever happened since does not count.
        self._restart_walk = self._pending_kick = self._restart = self._penalty = self._restart_exclusion = self._restart_kick_pid = None
        if self.gsm.state.ball["carrier_id"] is not None:
            self.gsm.transfer_possession(self.gsm.state.ball["carrier_id"], None)
        self.physics.clear_dead_ball()
        card, sent_off, later = waiting.get("card"), False, "severity" in waiting
        if later:
            # He walks there and shows the card then, see _show_cards().
            self._cards_due = [due for due in self._cards_due if due[0] != offender]
            if card is not None:
                self._cards_due.append((offender, card, tick + round(advantage.CARD_AFTER * self._ticks_per_second()), victim))
            if self._down.get(victim, 0) > tick:
                self._down[victim] = waiting["tick"] + round(advantage.LIES[waiting["severity"]] * self._ticks_per_second())
            card_due, card = card, None
        else:
            card_due, card = None, next((due[1] for due in self._cards_due if due[0] == offender), None)
            if card is not None:
                self._cards_due = [due for due in self._cards_due if due[0] != offender]
                sent_off = self.gsm.record_card(offender, card) is True
        if waiting["in_the_area"]:
            self._resolve_penalty_kick(waiting["fouling_team"], waiting["team"], waiting["spot"], offender, snap, tick, records, card=card, sent_off=sent_off)
        else:
            still_down = victim if self._down.get(victim, 0) > tick or waiting["hurt"] else None
            self._apply_foul_free_kick(waiting["fouling_team"], waiting["team"], waiting["spot"], offender, snap, tick, records,
                                       card=card, sent_off=sent_off, fouled=still_down)
        records["system"].update(action="Hold", result="ok", tick=tick, offence_tick=waiting["tick"], victim=victim,
                                 **({"advantage": "called_back"} if outcome == "called_back" else {}), **({"card_due": card_due} if card_due else {}))
        if card_due and self._restart_walk is not None:
            self._restart_walk["wait"] = max(self._restart_walk["wait"], set_pieces.CARD_TICKS)

    def _decides(self, waiting: dict, snap: dict, tick: int, records: dict) -> bool:
        """The foul is some moments old. True when he whistles or when the advantage is over already, else he goes on looking or has let play go on."""
        seen = advantage.while_he_looks(waiting, records)
        if seen == "whistle":
            # Nothing is left to wait for, but he needs his moment all the same.
            waiting["over"] = True
            waiting["looks_until"] = min(waiting["looks_until"], waiting["tick"] + round(advantage.LEAST_LOOK * self._ticks_per_second()))
        if seen != "came" and tick < waiting["looks_until"]:
            return False
        waiting["looks_until"] = None
        if seen == "came":
            if waiting["card"]:
                self._cards_due.append((waiting["offender"], waiting["card"], tick, None))
            return True
        players, team = self.gsm.state.players, waiting["team"]
        down = {pid for pid in players if self.physics.is_down(pid) or self._down.get(pid, 0) > tick}
        better = not waiting.get("over") and self._sim_flag("advantage_enabled") and waiting["severity"] != "excessive_force" and not waiting["in_the_area"] \
            and advantage.promises(self._available_players(), self.gsm.state.ball, team, waiting["offender"], down,
                                   snap["field"][f"{waiting['fouling_team']}_goal_x"], snap["field"]["width"], self._ticks_per_second())
        if not better:
            waiting["whistle"] = True
            return True
        waiting["until"] = tick + round(advantage.WAIT_SECONDS * self._ticks_per_second())
        if waiting["card"]:
            self._cards_due.append((waiting["offender"], waiting["card"], tick, None))
        records.setdefault("system", {"action": "Hold", "result": "ok", "tick": tick}).update(
            advantage="played", offender_id=waiting["offender"], victim=waiting["victim"], offence_tick=waiting["tick"],
            position=waiting["spot"], **({"card_due": waiting["card"]} if waiting["card"] else {}))
        return False

    def _show_cards(self, snap: dict, tick: int) -> list[dict]:
        """At a dead ball the referee shows the cards for fouls after which he had let play go on."""
        if not self._cards_due or self.dead_ball() is None:
            return []
        self._advantage = None
        shown = []
        waits = [due for due in self._cards_due if due[2] > tick]
        for pid, card, since, on in self._cards_due:
            if since > tick or self.gsm.state.players[pid].get("sent_off"):
                continue
            sent_off = self.gsm.record_card(pid, card) is True
            shown.append({"player": pid, "card": card, "sent_off": sent_off, **({"on": on} if on else {})})
            walk = self._restart_walk
            if sent_off and walk is not None and walk["kicker"] == pid:
                walk["kicker"] = self._select_restarter(self.gsm.state.players[pid]["team"], walk["spot"], exclude_role="GK")
                self._new_taker = walk["kicker"]
        self._cards_due = waits
        return shown

    def _is_in_penalty_area(self, pos: tuple[float, float],
                            defending_team: str, snap: dict) -> bool:
        """True if `pos` is inside `defending_team`'s OWN penalty area:
        within PENALTY_AREA_DEPTH of their goal line, y within the goal
        mouth widened by PENALTY_AREA_DEPTH each side (real FIFA geometry,
        same as the UI pitch markings). Half-time-swap safe — reads the
        team's current goal_x."""
        field = snap.get("field", {})
        goal_x = field.get(f"{defending_team}_goal_x")
        goal_top = field.get("goal_top")
        goal_bottom = field.get("goal_bottom")
        if not all(isinstance(v, (int, float))
                   for v in (goal_x, goal_top, goal_bottom)):
            return False  # sparse fixture — treat as outside
        x, y = pos
        return (abs(x - goal_x) <= PENALTY_AREA_DEPTH
                and goal_bottom - PENALTY_AREA_DEPTH <= y <= goal_top + PENALTY_AREA_DEPTH)

    def _apply_foul_free_kick(self, fouling_team, fouled_team, foul_spot,
                              offender_id, snap, tick, records, *,
                              card=None, sent_off=False, fouled=None) -> None:
        """Issue #38 — IFAB Law 13: direct free kick at the foul spot.

        Mirrors _apply_offside_free_kick mechanics (ball + nearest fouled-
        team outfielder at the spot, possession handed over) and adds the
        Law 13 wall rule: every fouling-team player within
        free_kick_exclusion_radius (9.15 u) of the spot is pushed radially
        out to that radius. The free-kick pass is NOT offside-exempt (Law 11
        exempts only goal kicks, throw-ins and corners).
        """
        self._offside_pids_at_pass.clear()  # restart ends the play

        field = getattr(self.gsm.state, "field", None)
        fw = field.get("width", 100.0) if isinstance(field, dict) else 100.0
        fh = field.get("height", 60.0) if isinstance(field, dict) else 60.0
        restart_spot = (
            max(2.0, min(fw - 2.0, float(foul_spot[0]))),
            max(0.5, min(fh - 0.5, float(foul_spot[1]))),
        )

        self.physics.whistle()
        self._ball_back = {"spot": restart_spot, "tick": tick, "who": None, "comes": False} if self._live_set_pieces() else None
        self.gsm.update_ball_position(restart_spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self._last_ball_action_pid = None

        # Somebody else takes it while the man who was fouled gets up, if somebody is near.
        kicker_id = self._select_restarter(fouled_team, restart_spot, exclude_role="GK", exclude_pid=fouled)
        if kicker_id is None or math.dist(self.gsm.state.players[kicker_id].get("position", restart_spot), restart_spot) > 20.0:
            kicker_id = self._select_restarter(fouled_team, restart_spot, exclude_role="GK")
        radius = self._free_kick_exclusion_radius()
        wait = 0
        if self._live_set_pieces():
            wait = set_pieces.QUICK_FREE_KICK_TICKS
            goal_x = field[f"{fouling_team}_goal_x"]
            goal_y = (field["goal_top"] + field["goal_bottom"]) / 2.0
            if math.dist(restart_spot, (goal_x, goal_y)) <= set_pieces.SET_PIECE_RANGE:
                wait = set_pieces.SET_PIECE_TICKS
        self._begin_restart(kicker_id, restart_spot, fouled_team, tick,
                            exclusion_radius=radius, wait=wait)

        # Law 13: the fouling team must retreat to the exclusion radius (the
        # "wall" distance). With walk-in restarts they do so on foot.
        if not self._sim_flag("restart_walk_in_enabled"):
            self._enforce_restart_exclusion(restart_spot, fouling_team, radius,
                                            skip={kicker_id})

        records["system"] = {
            "foul": True,
            "offender_id": offender_id,
            "fouling_team": fouling_team,
            "position": (float(foul_spot[0]), float(foul_spot[1])),
            "restart_spot": restart_spot,
            "restart_type": "free_kick_foul",
            "restart_team": fouled_team,
            "kicker_id": kicker_id,
            "card": card,
            "sent_off": sent_off,
        }

    def _enforce_restart_exclusion(self, spot, team, radius, skip=()):
        """Push every `team` player within `radius` of `spot` radially out
        to the radius (Law 13/14 retreat). Deterministic: sorted pid order.
        Field clamping happens in gsm.apply_move."""
        players = getattr(self.gsm.state, "players", None)
        if not isinstance(players, dict) or radius <= 0:
            return
        for pid in sorted(players):
            p = players[pid]
            if (not isinstance(p, dict) or p.get("team") != team
                    or p.get("sent_off", False) or pid in skip):
                continue
            ppos = p.get("position")
            if not isinstance(ppos, (tuple, list)) or len(ppos) != 2:
                continue
            dx = ppos[0] - spot[0]
            dy = ppos[1] - spot[1]
            d = (dx * dx + dy * dy) ** 0.5
            if d >= radius:
                continue
            if d < 1e-6:
                ux, uy = 1.0, 0.0  # exact overlap — push along +x
            else:
                ux, uy = dx / d, dy / d
            self.gsm.apply_move(pid, (spot[0] + ux * radius,
                                      spot[1] + uy * radius))

    @property
    def penalty_pending(self) -> bool:
        """A penalty has been awarded or is on its way to the goal."""
        return self._penalty is not None or self.physics.penalty_in_flight

    @staticmethod
    def _possible_shot(action: Shoot, strength: float) -> Shoot:
        """The shot as this man can hit it: no harder than his strength allows, without nonsense in the fine points."""
        return Shoot(angle=action.angle, power=min(max(1, action.power), kick_power(strength)),
                     height=action.height if _is_finite_number(action.height) else None,
                     curve=action.curve if _is_finite_number(action.curve) else 0.0)

    @staticmethod
    def _valid_touch(touch: Any) -> bool:
        if isinstance(touch, (Shoot, Clear)):
            return _is_finite_number(touch.angle) and _is_finite_number(touch.power)
        return (isinstance(touch, Pass) and isinstance(touch.target_pos, (tuple, list))
                and len(touch.target_pos) == 2 and all(map(_is_finite_number, touch.target_pos)))

    def _live_set_pieces(self) -> bool:
        """Free kicks and penalties are played out rather than resolved at once."""
        return self._sim_flag("restart_walk_in_enabled")

    def _available_players(self) -> dict[str, dict]:
        return {pid: p for pid, p in self.gsm.state.players.items() if _player_available(p)}

    @staticmethod
    def _penalty_rating(player: dict) -> float:
        rating = player.get("penalty", player.get("shooting", player.get("skill", 10)))
        return rating if isinstance(rating, (int, float)) else 10

    def _penalty_chance(self, taker: dict, keeper: dict | None) -> float:
        """How often this taker scores against this keeper, before anybody chooses a side."""
        if keeper is None:
            return 1.0      # nothing to beat
        save = keeper.get("save", 10)
        return max(0.0, min(1.0, self._penalty_goal_base()
                            + self._penalty_goal_per_point() * self._penalty_rating(taker)
                            - self._penalty_save_per_point() * ((save if isinstance(save, (int, float)) else 10) - 10)))

    def _resolve_penalty_kick(self, fouling_team, fouled_team, foul_spot,
                              offender_id, snap, tick, records, *,
                              card=None, sent_off=False) -> None:
        """Issue #38 — IFAB Law 14: penalty kick, resolved instantly.

        Taker = the fouled team's on-field player with the highest `penalty`
        rating (lowest pid tie-break), unless a team-mate asks with `Take`. Conversion is a duel of attributes:
        p = clamp(penalty_goal_base + penalty_goal_per_point × taker_penalty
        − penalty_save_per_point × (gk_save − 10), 0, 1) — the keeper term
        is centered on save=10 so an average keeper leaves the base curve
        untouched. No keeper on the field (sent off) → automatic goal.
        Goal → gsm.record_goal (the Tick Engine's score-delta check then
        runs the normal GOAL_SCORED → kickoff reset). Saved → the defending
        GK collects the ball.

        v1 keeps resolution instant (no live penalty phase) — the ball and
        taker are placed at the penalty mark for the viewer, then the
        outcome applies in the same tick.
        """
        self._offside_pids_at_pass.clear()

        field = getattr(self.gsm.state, "field", None)
        if not isinstance(field, dict):
            field = snap.get("field", {})
        fw = field.get("width", 100.0)
        goal_x = field.get(f"{fouling_team}_goal_x", 0.0)
        goal_top = field.get("goal_top", 33.66)
        goal_bottom = field.get("goal_bottom", 26.34)
        goal_center_y = (goal_top + goal_bottom) / 2.0
        # Penalty mark: 11 u in front of the defending goal line.
        mark_x = goal_x + PENALTY_MARK_DIST if goal_x < fw / 2.0 \
            else goal_x - PENALTY_MARK_DIST
        mark = (mark_x, goal_center_y)

        # Taker: highest penalty rating among on-field fouled-team players.
        players = getattr(self.gsm.state, "players", None)
        if not isinstance(players, dict):
            players = {pid: dict(p) for pid, p in snap["players"].items()}
        candidates = []
        for pid in sorted(players):
            p = players[pid]
            if not isinstance(p, dict) or p.get("team") != fouled_team \
                    or p.get("sent_off", False):
                continue
            candidates.append((-self._penalty_rating(p), pid))
        if not candidates:
            return  # degenerate fixture — no one to take the kick
        candidates.sort()
        taker_id = candidates[0][1]

        # Stage the kick: ball at the mark, and the taker too unless he walks up.
        if not self._live_set_pieces():
            self.gsm.apply_move(taker_id, mark)
        else:
            self.physics.whistle()
            self._ball_back = {"spot": mark, "tick": tick, "who": None, "comes": False}
        self.gsm.update_ball_position(mark)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self._last_ball_action_pid = None

        # The defending keeper contests the kick: their `save` rating shifts
        # conversion, centered on save=10 (average keeper = no shift). A
        # sent-off keeper leaves the goal open — automatic conversion.
        gk_id = next((pid for pid in sorted(players) if isinstance(players[pid], dict)
                      and players[pid].get("team") == fouling_team and players[pid].get("role") == "GK"
                      and not players[pid].get("sent_off", False)), None)
        p_goal = self._penalty_chance(players[taker_id], players.get(gk_id))
        if self._live_set_pieces():
            self._penalty = {"taker": taker_id, "keeper": gk_id, "goal_x": goal_x,
                             "mark": mark, "chance": p_goal}
            self._begin_restart(taker_id, mark, fouled_team, tick, kind="penalty",
                                wait=set_pieces.PENALTY_TICKS)
            records["system"] = {
                "foul": True, "offender_id": offender_id, "fouling_team": fouling_team,
                "position": (float(foul_spot[0]), float(foul_spot[1])), "restart_spot": mark,
                "restart_type": "penalty_kick", "restart_team": fouled_team, "kicker_id": taker_id,
                "card": card, "sent_off": sent_off,
            }
            return
        draw = hash_01(self.gsm.seed, tick, taker_id, "penalty_kick")

        sysrec = {
            "foul": True,
            "offender_id": offender_id,
            "fouling_team": fouling_team,
            "position": (float(foul_spot[0]), float(foul_spot[1])),
            "restart_spot": mark,
            "restart_type": "penalty_kick",
            "restart_team": fouled_team,
            "kicker_id": taker_id,
            "card": card,
            "sent_off": sent_off,
        }
        if draw < p_goal:
            sysrec["penalty_outcome"] = "goal"
            sysrec["goal_scored"] = fouled_team
            sysrec["scored_by"] = taker_id
            if gk_id is None:
                sysrec["reason"] = "no_goalkeeper"
            # Clear possession from the live carrier (the fouled player
            # still holds the ball at this point). transfer(None, None)
            # would be the EC-GSM-03 no-op and leave them carrying.
            ball = getattr(self.gsm.state, "ball", None)
            live_carrier = ball.get("carrier_id") if isinstance(ball, dict) else None
            if live_carrier is not None:
                self.gsm.transfer_possession(live_carrier, None)
            self.gsm.record_goal(fouled_team)
            # Tick Engine sees the score delta and runs the normal
            # GOAL_SCORED pause + kickoff reset.
        else:
            sysrec["penalty_outcome"] = "saved"
            self.gsm.transfer_possession(None, gk_id)
            self._snap_ball_to_carrier(gk_id)
            self._last_touching_team = fouling_team
        records["system"] = sysrec

    def _resolve_phase7(self, snap: dict, tick: int) -> tuple[dict[str, dict], dict[str, dict]]:
        """ARE Story 007 — Ball physics + offside + Goal attempts.

        A carried ball goes with its carrier. A loose ball flies for one tick;
        players on cooldown cannot play it.

        Args:
            snap: Game state snapshot from Phase 1
            tick: Current simulation tick

        Returns:
            Tuple of (ball_physics_records, goal_records) where:
            - ball_physics_records: Dict mapping player_id to ball pickup record
            - goal_records: Dict mapping goalkeeper_id to save attempt record
        """
        # Issue #30: a dead ball waiting for its restart taker can't be played.
        if self._restart_walk is not None:
            return {}, {}

        # Phase 7 preconditions (per Rule 13): skip the pickup-contest path
        # when ball is carried, or just passed. Tolerate snapshots without
        # 'field' or 'ball' (defensive for sparse test fixtures).
        ball = snap.get("ball", {})
        # Prefer LIVE carrier from GSM — the snap is from Phase 1, but Phase 5
        # may have changed possession this tick (e.g. a successful Shoot
        # transfers carrier_id → None without setting _ball_just_passed).
        # Using only snap.ball.carrier_id here would snap an already-shot ball
        # back to the shooter's feet. Surfaced 2026-04-22 in playtest_007/008.
        # Fall back to snap when gsm.state.ball isn't a real dict — mock-based
        # unit tests have `Mock()` there and would otherwise lose the carrier
        # short-circuit entirely.
        if isinstance(self.gsm.state.ball, dict):
            cid = self.gsm.state.ball.get("carrier_id")
            live_carrier_id = cid if isinstance(cid, str) else None
        else:
            cid = ball.get("carrier_id")
            live_carrier_id = cid if isinstance(cid, str) else None
        if live_carrier_id is not None:
            # Issue #31: possession established by a non-pickup path
            # (kickoff, tackle, GK save) voids pending offside flags.
            self._offside_pids_at_pass.clear()
            held: dict[str, dict] = {}
            self._keeper_with_the_ball(snap, tick, held)
            if held:
                return held, {}
            # Carried ball — snap ball position to carrier so it follows them
            # as they move, and avoid running the pickup contest on
            # an already-carried ball.) Bug surfaced 2026-04-22 in
            # playtest_006: ball stayed frozen at pickup location while
            # carrier dribbled away — visible as "shot from far away" in
            # the event log because the ball was nowhere near the shooter.
            #
            # Same live-vs-snap dance: production reads from GSM live state;
            # mock-based tests fall back to snap.
            carrier_pos = None
            if isinstance(self.gsm.state.players, dict):
                carrier_state = self.gsm.state.players.get(live_carrier_id, {})
                if isinstance(carrier_state, dict):
                    carrier_pos = carrier_state.get("position")
            if self._at_his_feet(live_carrier_id):
                self.physics.carry(live_carrier_id)
                if self._gathers is not None and self._gathers != live_carrier_id:
                    self._gathers = None
                elif self._gathers and math.dist(self.gsm.state.ball["position"], self.gsm.state.players[live_carrier_id]["position"]) < GATHERED:
                    self._gathers = None
                    self._snap_ball_to_carrier(live_carrier_id)
                    self.gsm.take_in_hands()
                    self._hands_since = tick
                    return {live_carrier_id: {"in_hands": True}}, {}
                carrier_pos = self.gsm.state.ball["position"]
                if self._run_out(live_carrier_id, tick):
                    return {live_carrier_id: {"ran_out": True}}, {}
                if self.physics.out_of_reach(live_carrier_id):
                    # It has got away from him: whoever gets there first has it.
                    record = {"heavy_touch": True} if self.physics.pushed_too_far() else {"ball_lost": "out of reach"}
                    self.physics.let_go()
                    self.gsm.transfer_possession(live_carrier_id, None)
                    self._last_touching_team, self._last_ball_action_pid = live_carrier_id[:6], None
                    return {live_carrier_id: record}, {}
            if carrier_pos is None:
                snap_carrier = snap.get("players", {}).get(live_carrier_id, {})
                carrier_pos = snap_carrier.get("position") if isinstance(snap_carrier, dict) else None
            if isinstance(carrier_pos, tuple) and len(carrier_pos) == 2:
                if "field" in snap:         # his body may be over the line while the ball at his feet is not
                    carrier_pos = (max(0.0, min(snap["field"]["width"], carrier_pos[0])),
                                   max(0.0, min(snap["field"]["height"], carrier_pos[1])))
                if self._pending_kick is not None and self._pending_kick[0] == live_carrier_id:
                    carrier_pos = self.gsm.state.ball["position"]           # it lies on its spot, whoever stands next to it
                elif not self._at_his_feet(live_carrier_id):
                    self.gsm.update_ball_position(carrier_pos)
                # Bugfix #22: a ball *carried* over the goal line within the
                # goal mouth is a goal. The shot/pass physics path below has
                # its own _is_goal_line_crossed check, but a carried ball
                # short-circuits before reaching it — so a forward could stand
                # on the goal line dribbling forever without scoring (the
                # original frozen-match symptom).
                #
                # CRUCIAL: only a carrier ATTACKING this goal can score by
                # dribbling it in. A player in possession at their OWN goal
                # line — a keeper holding the ball, a defender shielding on
                # the line — is NOT an own goal; awarding one there made
                # normal goal-line defending catastrophic (10 bogus own goals
                # in one match during the first fix pass). Genuine own goals
                # come from a PLAYED ball (kick/deflection carrying velocity)
                # via the ball-physics goal check further below — not from
                # carrying. A carrier pinned at their own line instead falls
                # through to the stalemate breaker, which turns it over.
                if self._is_goal_line_crossed(carrier_pos, snap):
                    defending_team = self._get_defending_team(carrier_pos, snap)
                    carrier_player = snap.get("players", {}).get(live_carrier_id)
                    carrier_team = (carrier_player.get("team")
                                    if isinstance(carrier_player, dict) else None)
                    if carrier_team is not None and carrier_team != defending_team:
                        gk_id = self._find_goalkeeper(defending_team, snap)
                        # A keeper in position gets a save attempt — otherwise
                        # a slow dribble walks past them into the net every
                        # time. A carried ball is ~stationary, so a parry is
                        # treated as a smother: either save outcome hands the
                        # keeper possession, which also breaks any boundary pin
                        # realistically.
                        if gk_id is not None:
                            outcome, reason = self._attempt_goalkeeper_save(
                                gk_id, carrier_pos, (0.0, 0.0), snap, tick)
                            if outcome in ("caught", "blocked"):
                                self.gsm.update_ball_velocity((0.0, 0.0))
                                self.gsm.transfer_possession(live_carrier_id, gk_id)
                                self._snap_ball_to_carrier(gk_id)
                                self._last_ball_action_pid = None
                                self._last_touching_team = defending_team
                                return {}, {gk_id: {
                                    "goalkeeper_save": outcome,
                                    "reason": reason,
                                    "saved_from": live_carrier_id,
                                }}
                        # No keeper, or the save missed → goal.
                        self.gsm.update_ball_velocity((0.0, 0.0))
                        self.gsm.transfer_possession(live_carrier_id, None)
                        self._record_goal(defending_team, snap)
                        self._last_ball_action_pid = None
                        return {}, {"system": {
                            "goal_scored": self._get_attacking_team(defending_team),
                            "scored_by": live_carrier_id,
                            "reason": "dribbled_in",
                        }}
            return {}, {}
        if self._ball_just_passed:
            return {}, {}
        if "field" not in snap:
            return {}, {}

        # Build pickup exclusion set (ADR-0015 amendment):
        # cooldown-active players only. The old "Rule 16" offside-FWD
        # exclusion was dead code (unreachable behind _ball_just_passed)
        # and is superseded by real IFAB Law 11 offside (issue #31), which
        # penalises on control instead of pre-excluding from pickup.
        excluded_pids: set[str] = set()
        excluded_pids.update(pid for pid in snap.get("players", {}) if self.physics.is_down(pid))
        if self._action_cooldown() > 0:
            for pid in snap.get("players", {}):
                if self._is_on_cooldown(pid, tick):
                    excluded_pids.add(pid)

        return self._resolve_loose_ball(snap, tick, excluded_pids)

    def _commit_pickup(self, pickup_player_id: str | None, snap: dict, tick: int,
                       ball_physics_records: dict) -> None:
        """Give a loose ball to the player who controlled it, or penalise offside."""
        if pickup_player_id is not None and pickup_player_id in self._offside_pids_at_pass:
            # Issue #31 — IFAB Law 11 offence: a player who was in an
            # offside position when the ball was played has become involved
            # in active play (first to control the pass). Free kick to the
            # opposing team where the involvement happened.
            self._offside_pids_at_pass.clear()
            self._apply_offside_free_kick(pickup_player_id, snap, ball_physics_records, tick=tick)
            return
        if pickup_player_id is not None:
            self._offside_pids_at_pass.clear()  # issue #31: touched → flags void
            picks_up = self._may_use_hands(pickup_player_id, snap)
            self.gsm.transfer_possession(None, pickup_player_id)
            # Per ADR-0015 amendment (2026-04-22): a successful pickup
            # triggers the unified action cooldown — the player must
            # "settle" before passing/shooting/tackling again.
            self.gsm.record_action_cooldown(pickup_player_id, tick,
                                            int(self._sim_float("pickup_cooldown_ticks", 4)))
            self._snap_ball_to_carrier(pickup_player_id)
            # Clear _last_ball_action_pid: the most recent ball-action's
            # passer/shooter no longer owns goal attribution once the
            # ball has been collected. Update _last_touching_team for OOB
            # restart attribution (FIFA Laws 15-17).
            self._last_ball_action_pid = None
            self._last_shot_distance = None
            picker_team = self.gsm.state.players.get(pickup_player_id, {}).get("team") \
                if isinstance(self.gsm.state.players, dict) else None
            if picker_team:
                self._last_touching_team = picker_team
            ball_physics_records[pickup_player_id] = {
                "ball_pickup": "success",
                "reason": "ok"
            }
            if picks_up:
                self._take_in_hands(tick, ball_physics_records[pickup_player_id])

    def _may_use_hands(self, pid: str, snap: dict) -> bool:
        """A keeper in his own box may pick the ball up, unless a team-mate has just kicked it to him (Law 12)."""
        player = snap["players"].get(pid) or {}
        if player.get("role") != "GK" or not self._is_in_penalty_area(player["position"], player["team"], snap):
            return False
        kicker = self._last_ball_action_pid
        return kicker is None or kicker == pid or not str(kicker).startswith(player["team"])

    def _with_his_hands(self, player: dict) -> bool:
        """Is he a keeper in his own box?"""
        field = getattr(self.gsm.state, "field", None)
        if player.get("role") != "GK" or not isinstance(field, dict) or "team_a_goal_x" not in field:
            return False
        return self._is_in_penalty_area(self.gsm.state.players[player["player_id"]]["position"], player["team"], {"field": field}) is True

    def _take_in_hands(self, tick: int, record: dict) -> None:
        self.gsm.take_in_hands()
        self._hands_since = tick
        record["in_hands"] = True

    def _keeper_with_the_ball(self, snap: dict, tick: int, records: dict) -> None:
        """Law 12: outside his box he has to play with his feet, and after eight seconds it is a corner."""
        ball = self.gsm.state.ball
        if ball.get("in_hands") is not True or ball["carrier_id"] is None:
            return
        keeper = ball["carrier_id"]
        team = self.gsm.state.players[keeper]["team"]
        position = self.gsm.state.players[keeper]["position"]
        if not self._is_in_penalty_area(position, team, snap):
            ball["in_hands"] = False
            return
        if tick - self._hands_since <= HANDS_SECONDS * self._ticks_per_second():
            return
        width, height = snap["field"]["width"], snap["field"]["height"]
        spot = (0.0 if position[0] < width / 2.0 else width, 0.0 if position[1] < height / 2.0 else height)
        others = "team_b" if team == "team_a" else "team_a"
        self.gsm.transfer_possession(keeper, None)
        self.gsm.update_ball_position(spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        kicker = self._select_restarter(others, spot, exclude_role="GK")
        self._begin_restart(kicker, spot, others, tick, kind="corner_kick", offside_exempt=True,
                            exclusion_radius=CORNER_EXCLUSION_RADIUS, wait=self._dead_ball_wait("corner_kick"))
        records["system"] = {"held_too_long": keeper, "position": position, "restart_spot": spot,
                             "restart_type": "corner_kick", "restart_team": others, "kicker_id": kicker}

    def _resolve_loose_ball(self, snap: dict, tick: int,
                            excluded: set[str]) -> tuple[dict[str, dict], dict[str, dict]]:
        """Issue #129: fly the ball for one tick and apply what happened to it."""
        records: dict[str, dict] = {}
        goals: dict[str, dict] = {}
        shooter = self._last_ball_action_pid
        # A pass or clearance on its way into the goal is no shot when the keeper stops it.
        shot = self._last_shot_distance is not None
        outcome = self.physics.advance_ball(snap, tick, excluded)
        event, by = outcome["event"], outcome.get("by")

        # Who blocks an opponent's pass or clearance and sends it into that opponent's goal has scored.
        kicker, blocker = self._blocked_by
        if event == "goal" and None not in (kicker, blocker) and kicker == shooter:
            defends = self._get_defending_team(outcome["position"], snap)
            if snap["players"][kicker]["team"] == defends != snap["players"][blocker]["team"]:
                shooter = blocker

        if outcome.get("frame_hit"):
            records["system"] = {"goal_frame": outcome["frame_hit"], "shot_by": shooter}

        if event in ("controlled", "header", "struck") and by in self._offside_pids_at_pass:
            self._commit_pickup(by, snap, tick, records)
        elif event == "controlled":
            self._commit_pickup(by, snap, tick, records)
            if self._at_his_feet(by) and self.gsm.state.ball["carrier_id"] == by:
                self.physics.take_down(by, outcome["ball"], outcome["left"])
                if outcome["ball"].z > 0.3 and by in records:
                    records[by]["contact_height"] = round(outcome["ball"].z, 2)       # with his thigh, his chest or his head
                if self._run_out(by, tick):
                    records[by] = {**records.get(by, {}), "ran_out": True}
        elif event == "header":
            records[by] = self._commit_header(by, outcome, snap, tick)
        elif event == "struck":
            records[by] = self._commit_first_time(by, outcome, snap, tick)
        elif event == "deflected":
            self._last_touching_team = snap["players"][by]["team"]
            self._blocked_by = (shooter, by)
            self.gsm.record_action_cooldown(by, tick)
            self._offside_pids_at_pass.clear()
            records[by] = {"shot_deflection": True, "deflected_from": shooter,
                           "deflected_kick": outcome["kick"]}
        elif event == "caught":
            hands = shot or self._may_use_hands(by, snap)
            self.gsm.update_ball_velocity((0.0, 0.0))
            self.gsm.transfer_possession(None, by)
            self._snap_ball_to_carrier(by)
            self._offside_pids_at_pass.clear()
            self._last_ball_action_pid = None
            self._last_touching_team = snap["players"][by]["team"]
            record = {"ball_pickup": "success", "reason": "claimed"}
            if shot:
                record = goals[by] = {"goalkeeper_save": "success", "reason": "skill_sufficient",
                                      "saved_from": shooter}
            else:
                records[by] = record
            if hands:
                self._take_in_hands(tick, record)
        elif event == "parried":
            self._offside_pids_at_pass.clear()
            self._last_touching_team = snap["players"][by]["team"]
            self.gsm.record_action_cooldown(by, tick)
            if shot:
                goals[by] = {"goalkeeper_save": "blocked", "reason": "parried",
                             "saved_from": shooter, "push_wide": outcome["push_wide"]}
            else:
                records[by] = {"shot_deflection": True, "deflected_from": shooter,
                               "deflected_kick": "Pass", **({"punch": True} if outcome.get("punch") else {})}
        elif event == "goal":
            self._offside_pids_at_pass.clear()
            defending = self._get_defending_team(outcome["position"], snap)
            keeper = self._find_goalkeeper(defending, snap)
            self.gsm.update_ball_velocity((0.0, 0.0), height=outcome["height"])
            self._record_goal(defending, snap)
            self._last_ball_action_pid = None
            goal = {"goal_scored": self._get_attacking_team(defending), "scored_by": shooter}
            if outcome.get("penalty"):
                goal["penalty"] = True
            if keeper is not None:
                goals[keeper] = {"goalkeeper_save": "failed", "reason": "skill_insufficient", **goal}
            else:
                goals["system"] = {**records.pop("system", {}), **goal, "reason": "no_goalkeeper"}
        elif event in ("out", "over_bar"):
            hit = records.get("system", {})
            self._apply_oob_restart(outcome["position"], snap, records, tick=tick)
            records.setdefault("system", {}).update(hit)
            if event == "over_bar":
                records["system"]["over_bar"] = True
        # Which part of him met it, for the recording: the picture has to show the same.
        if by in records and outcome.get("part") and event in ("controlled", "header", "struck", "deflected"):
            records[by]["part"] = outcome["part"]
        return records, goals

    def _commit_header(self, pid: str, outcome: dict, snap: dict, tick: int) -> dict:
        """Bookkeeping for a header: it counts as a shot, clearance or pass."""
        player = snap["players"][pid]
        self._last_touching_team = player["team"]
        self._last_ball_action_pid = pid
        self._blocked_by = (None, None)
        self._last_shot_distance = None
        self.gsm.record_action_cooldown(pid, tick)
        record = {"action": outcome["kind"], "result": "ok", "header": True,
                  "contact_height": round(outcome["contact"], 2)}
        if outcome["kind"] == "Shoot":
            self._offside_pids_at_pass.clear()
            distance = outcome["distance"]
            self._last_shot_distance = distance
            half = (snap["field"]["goal_top"] - snap["field"]["goal_bottom"]) / 2.0
            # Headers score about half as often as shots from the same spot.
            record["shot_distance"] = round(distance, 2)
            record["xg"] = round(0.5 * expected_goals(distance, 2.0 * math.atan2(half, distance)), 3)
        else:
            self._capture_offside_at_pass(player, snap)
            if "target" in outcome:
                record["landing_pos"] = outcome["target"]
        return record

    def _commit_first_time(self, pid: str, outcome: dict, snap: dict, tick: int) -> dict:
        """A low ball hit without controlling it: a kick like any other, only harder to place."""
        player = {**snap["players"][pid], "position": outcome["spot"]}
        if not isinstance(outcome["wish"], Shoot):
            return self._first_time_pass(player, outcome, snap, tick)
        shot = self._possible_shot(outcome["wish"], player["strength"])
        self._last_touching_team = player["team"]
        self._last_ball_action_pid = pid
        self._offside_pids_at_pass.clear()
        self.gsm.record_action_cooldown(pid, tick)
        spread = max(FIRST_TIME_LEAST, shot_spread(self._shooting_skill(player, snap))) * outcome["harder"]
        aim = self._aim_shot(player, snap, shot, spread, tick)
        launch = self.physics.shot_velocity(player, aim["heading"], shot, aim["spread"], tick)
        self.physics.launch(pid, self.physics.from_height(launch, outcome["contact"], aim["distance"]), tick)
        return {**self._shot_record(aim), "effective_power": shot.power, "aim_height": launch["aim_height"],
                "first_time": True, "contact_height": round(outcome["contact"], 2)}

    def _first_time_pass(self, player: dict, outcome: dict, snap: dict, tick: int) -> dict:
        """A pass or a clearance without a touch before it. Offside and the keeper's hands follow from it as from any other."""
        pid, wish, (x, y), (cx, cy) = player["player_id"], outcome["wish"], outcome["spot"], outcome["came"]
        self._last_shot_distance = None
        self._last_touching_team = player["team"]
        self._last_ball_action_pid = pid
        self._blocked_by = (None, None)
        self.gsm.record_action_cooldown(pid, tick)
        self._capture_offside_at_pass(player, snap)
        skill = player["skill"]
        rating = min(20.0, (2.0 * player.get("passing", skill) + skill) / 3.0 * self._health_factor(player) * self._composure_factor(player, snap, CALM_PASS))
        if isinstance(wish, Clear):
            ahead = snap["field"]["team_b_goal_x"] if player["team"] == "team_a" else snap["field"]["team_a_goal_x"]
            heading = math.radians(wish.angle) if ahead > x else math.pi - math.radians(wish.angle)
        else:
            heading = math.atan2(wish.target_pos[1] - y, wish.target_pos[0] - x)
        pace = math.hypot(cx, cy)
        # Back to where it came from he sees the ball and the man. The more it goes on behind him, the blinder the kick.
        onward = 0.5 + 0.5 * (cx * math.cos(heading) + cy * math.sin(heading)) / pace if pace > 1e-6 else 0.0
        harder = 1.0 + (1.5 - rating / 20.0) * (FIRST_TIME_HARDER + FIRST_TIME_PACE * pace + FIRST_TIME_HEIGHT * outcome["contact"]
                                                + FIRST_TIME_TURN * onward)
        record = {"result": "ok", "first_time": True, "contact_height": round(outcome["contact"], 2)}
        if isinstance(wish, Clear):
            wild = max(FIRST_TIME_LEAST, 1.0 - rating / 20.0) ** 0.7 * CLEAR_MAX_ANGLE_SPREAD * harder
            heading += (hash_01(self.gsm.seed, tick, pid, "clear_dev_angle") - 0.5) * 2.0 * wild
            power = max(1.0, min(20.0, wish.power))
            reach = CLEAR_BASE_DISTANCE + CLEAR_DISTANCE_PER_POWER * power
            record.update(action="Clear", landing_pos=(x + math.cos(heading) * reach, y + math.sin(heading) * reach))
            launch = self.physics.clear_velocity(heading, reach, power)
        else:
            target = (float(wish.target_pos[0]), float(wish.target_pos[1]))
            power = max(1.0, min(20.0, wish.power))
            loft = wish.loft if _is_finite_number(wish.loft) else self.physics.choose_loft(player, snap, target)
            astray = max(FIRST_TIME_LEAST, kick_spread(rating)) * pass_miss(hash_01(self.gsm.seed, tick, pid, "pass_dev_mag"))
            astray *= self._pass_max_deviation() * self._pass_error_scale(player, snap, target) * harder
            astray *= self.physics.kick_error(pid, heading, rating)
            turn = hash_01(self.gsm.seed, tick, pid, "pass_dev_angle") * 2.0 * math.pi
            landing = (target[0] + math.cos(turn) * astray, target[1] + math.sin(turn) * astray)
            record.update(action="Pass", landing_pos=landing)
            launch = self.physics.pass_velocity(player, landing, power, loft)
            receiver = self.physics.intended_receiver(player, snap, target, power, loft)
            if receiver is not None:
                launch, record["receiver"] = {**launch, "receiver": receiver}, receiver
        self.physics.launch(pid, {**launch, "height": outcome["contact"]}, tick)
        return self._kick_off_ground(record, launch)

    def _at_his_feet(self, pid: str) -> bool:
        """Is the ball in play and rolls in front of him? Not in a keeper's hands, and not on the spot of a restart."""
        ball = self.gsm.state.ball
        return (isinstance(ball, dict) and isinstance(self.gsm.state.players, dict) and "spin" in ball and ball.get("in_hands") is not True
                and self._pending_kick is None and pid in self.gsm.state.players)

    def _snap_ball_to_carrier(self, carrier_id: str) -> None:
        """Snap ball position to the named carrier's LIVE position. No-op if
        the carrier or position can't be read (mock-based unit tests).

        Used after pickup/save commits to enforce the ball-at-carrier
        invariant. Reading from gsm.state (live) instead of the snap avoids
        the lag introduced by Phase 4 movement happening AFTER the snap was
        built. Surfaced 2026-04-22 in playtest_009.
        """
        if not isinstance(self.gsm.state.players, dict):
            return  # mock GSM — nothing to snap
        carrier_state = self.gsm.state.players.get(carrier_id, {})
        if not isinstance(carrier_state, dict):
            return
        carrier_pos = carrier_state.get("position")
        if isinstance(carrier_pos, tuple) and len(carrier_pos) == 2:
            self.gsm.update_ball_position(carrier_pos)

    def _apply_oob_restart(self, oob_pos: tuple[float, float], snap: dict,
                           ball_physics_records: dict, tick: int = 0) -> None:
        """Per FIFA Laws 15-17: classify OOB and award the appropriate
        restart (throw-in / goal kick / corner kick) to the correct team.

        Side line OOB (top/bottom of field) → throw-in by the team that
        did NOT touch the ball last.

        End line OOB (left/right of field, outside the goal mouth — goals
        are intercepted by ADR-0016 before reaching here):
          - Last touched by attacker → defending team's GK takes a goal
            kick from a spot 5.5u in front of their own goal.
          - Last touched by defender → attacking team takes a corner from
            the corner of the field nearest the OOB point.

        After classification, the ball is placed at the restart spot, the
        chosen kicker is teleported to the same spot, possession is given
        to them, and a `system` record is emitted with `restart_type`,
        `restart_team`, `kicker_id` for the Event Log.

        Defensive against mock GSMs: if `state.players` / `state.field`
        aren't real dicts (e.g. from MagicMock), fall back to the legacy
        "just record OOB" behaviour.
        """
        bx, by = oob_pos

        # Issue #31: a restart ends the play — pending offside flags void.
        self._offside_pids_at_pass.clear()

        # Mock-tolerance: bail to the legacy behaviour if state isn't real.
        if (not isinstance(getattr(self.gsm.state, "players", None), dict)
                or not isinstance(getattr(self.gsm.state, "field", None), dict)):
            ball_physics_records["system"] = {
                "out_of_bounds": True,
                "position": (bx, by),
                "last_touched_by": self._last_ball_action_pid,
            }
            return

        field = self.gsm.state.field
        fw = field.get("width", 100.0)
        fh = field.get("height", 60.0)

        # Decide OOB type. Corners (both x and y at extremes) are
        # classified as END line — the corner kick / goal kick paths
        # treat them correctly via x-side anyway.
        end_oob = (bx <= 0.001 or bx >= fw - 0.001)
        side_oob = (by <= 0.001 or by >= fh - 0.001)

        last_team = self._last_touching_team
        if last_team is None:
            # No prior touch tracked — extremely unlikely (only happens at
            # match start before anyone has touched the ball). Default to
            # team_a so we always produce a deterministic restart.
            last_team = "team_a"
        other_team = "team_b" if last_team == "team_a" else "team_a"

        if end_oob:
            # Defending team is whoever defends THIS end of the field.
            # team_*_goal_x stores their defended goal's x-coord.
            team_a_goal_x = field.get("team_a_goal_x", 0.0)
            if (bx <= 0.001 and team_a_goal_x <= 0.001) or \
               (bx >= fw - 0.001 and team_a_goal_x >= fw - 0.001):
                defending_team = "team_a"
            else:
                defending_team = "team_b"
            attacking_team = "team_b" if defending_team == "team_a" else "team_a"

            if last_team == attacking_team:
                # Goal kick — defending GK restarts from the goal area.
                receiving_team = defending_team
                sign = 1.0 if bx <= 0.001 else -1.0
                restart_spot = (bx + sign * 5.5, fh / 2.0)
                restart_type = "goal_kick"
                kicker_id = self._select_restarter(receiving_team, restart_spot, prefer_role="GK")
            else:
                # Corner kick — attacking team restarts from the nearest
                # corner. Corners are exactly (0|fw, 0|fh).
                receiving_team = attacking_team
                corner_x = 0.0 if bx <= 0.001 else fw
                corner_y = 0.0 if by < fh / 2.0 else fh
                restart_spot = (corner_x, corner_y)
                restart_type = "corner_kick"
                kicker_id = self._select_restarter(receiving_team, restart_spot, exclude_role="GK")
        elif side_oob:
            # Throw-in — opposing team restarts from where the ball crossed.
            # Pull the restart spot just inside the field so subsequent
            # motion isn't immediately classified OOB again.
            receiving_team = other_team
            restart_y = THROW_IN_INSIDE if by <= 0.001 else fh - THROW_IN_INSIDE
            restart_x = max(2.0, min(fw - 2.0, bx))
            restart_spot = (restart_x, restart_y)
            restart_type = "throw_in"
            kicker_id = self._select_restarter(receiving_team, restart_spot, exclude_role="GK")
        else:
            # Shouldn't happen — OOB without crossing any line. Emit the
            # legacy record and bail.
            ball_physics_records["system"] = {
                "out_of_bounds": True,
                "position": (bx, by),
                "last_touched_by": self._last_ball_action_pid,
            }
            return

        # Apply the restart: dead ball at the spot, taker sent to it.
        self.gsm.update_ball_position(restart_spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self._begin_restart(
            kicker_id, restart_spot, receiving_team, tick, kind=restart_type, offside_exempt=True,
            exclusion_radius={"corner_kick": CORNER_EXCLUSION_RADIUS,
                              "throw_in": THROW_IN_EXCLUSION_RADIUS}.get(restart_type, 0.0),
            wait=self._dead_ball_wait(restart_type),
        )

        ball_physics_records["system"] = {
            "out_of_bounds": True,
            "position": (bx, by),
            "restart_spot": restart_spot,
            "restart_type": restart_type,
            "restart_team": receiving_team,
            "kicker_id": kicker_id,
            "last_touched_by": self._last_ball_action_pid,
        }

    def _select_restarter(self, team: str, spot: tuple[float, float],
                          exclude_role: str | None = None,
                          prefer_role: str | None = None,
                          exclude_pid: str | None = None) -> str | None:
        """Pick the team player who is at `spot` first to take a restart. Whoever runs away from it has to stop first.

        - `prefer_role`: if any team player matches this role, choose the
          nearest of those (used for goal kicks → prefer GK).
        - `exclude_role`: skip players with this role (used for throw-ins
          and corners → exclude GK).
        - Falls back to "any team member nearest" if filters leave nobody.
        """
        if not isinstance(self.gsm.state.players, dict):
            return None
        rate = getattr(getattr(getattr(self.gsm, "config", None), "match", None), "tick_rate", 10)
        if not isinstance(rate, (int, float)):
            rate = 10

        def way(p: dict) -> float:
            (x, y), (vx, vy) = p.get("position", (0.0, 0.0)), p.get("velocity", (0.0, 0.0))
            slows = math.hypot(vx, vy) * rate * rate / (2.0 * BRAKING)       # ticks until he stands, halved
            return math.hypot(x + vx * slows - spot[0], y + vy * slows - spot[1])

        candidates = []
        for pid, p in self.gsm.state.players.items():
            if p.get("team") != team or not _player_available(p) or pid == exclude_pid:
                continue
            role = p.get("role")
            if exclude_role is not None and role == exclude_role:
                continue
            d = way(p)
            preferred = (prefer_role is not None and role == prefer_role)
            # Sort key: preferred role first, then nearest, then pid for stability.
            candidates.append(((0 if preferred else 1), d, pid))
        if not candidates:
            # Fallback: include excluded role too.
            for pid, p in self.gsm.state.players.items():
                if p.get("team") != team or not _player_available(p):
                    continue
                candidates.append((1, way(p), pid))
        if not candidates:
            return None
        candidates.sort()
        return candidates[0][2]

    def _apply_offside_free_kick(self, offender_id: str, snap: dict,
                                 ball_physics_records: dict,
                                 tick: int = 0) -> None:
        """Issue #31 — IFAB Law 11 sanction: (indirect) free kick to the
        opposing team where the offence occurred, i.e. where the flagged
        player became involved in active play.

        Mirrors _apply_oob_restart mechanics: ball + nearest opposing
        outfield player placed at the spot, possession handed to them, a
        `system` record emitted for the Event Log. The free-kick pass is
        NOT offside-exempt (Law 11 exempts only goal kicks, throw-ins and
        corners), so _restart_kick_pid is deliberately not set here.
        """
        players = getattr(self.gsm.state, "players", None)
        offender = players.get(offender_id, {}) if isinstance(players, dict) else {}
        offender_team = offender.get("team") if isinstance(offender, dict) else None
        offender_pos = offender.get("position") if isinstance(offender, dict) else None
        if (offender_team not in ("team_a", "team_b")
                or not isinstance(offender_pos, (tuple, list)) or len(offender_pos) != 2):
            # Mock/sparse GSM — fall back to the snapshot so unit fixtures work.
            snap_p = snap.get("players", {}).get(offender_id, {})
            offender_team = snap_p.get("team")
            offender_pos = snap_p.get("position", (0.0, 0.0))
        if offender_team not in ("team_a", "team_b"):
            return  # cannot attribute the offence — leave play untouched
        receiving_team = "team_b" if offender_team == "team_a" else "team_a"

        field = getattr(self.gsm.state, "field", None)
        fw = field.get("width", 100.0) if isinstance(field, dict) else 100.0
        fh = field.get("height", 60.0) if isinstance(field, dict) else 60.0
        # Pull the spot just inside the field so the placed ball isn't
        # immediately re-classified OOB (same margins as throw-ins).
        restart_spot = (
            max(2.0, min(fw - 2.0, float(offender_pos[0]))),
            max(0.5, min(fh - 0.5, float(offender_pos[1]))),
        )

        self.physics.whistle()
        self._ball_back = {"spot": restart_spot, "tick": tick, "who": None, "comes": False} if self._live_set_pieces() else None
        self.gsm.update_ball_position(restart_spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self._last_ball_action_pid = None

        kicker_id = self._select_restarter(receiving_team, restart_spot, exclude_role="GK")
        self._begin_restart(kicker_id, restart_spot, receiving_team, tick, exclusion_radius=self._free_kick_exclusion_radius(),
                            wait=set_pieces.FREE_KICK_TICKS if self._live_set_pieces() else 0)

        ball_physics_records["system"] = {
            "offside": True,
            "offender_id": offender_id,
            "position": (float(offender_pos[0]), float(offender_pos[1])),
            "restart_spot": restart_spot,
            "restart_type": "free_kick_offside",
            "restart_team": receiving_team,
            "kicker_id": kicker_id,
        }
        ball_physics_records[offender_id] = {"offside_offence": True}

    def _is_goal_line_crossed(self, ball_pos: tuple[float, float], snap: dict) -> bool:
        """Check if ball has crossed a goal line.

        Goal lines are GEOMETRICALLY FIXED at x=0 and x=field_width — they do
        NOT swap at halftime. (Bug history 2026-04-22: this used to compare
        against team_a_goal_x / team_b_goal_x, but those swap at halftime per
        GSM.swap_attack_direction. After swap, team_a_goal_x=field_width and
        team_b_goal_x=0, so `x <= team_a_goal_x or x >= team_b_goal_x` was
        True for ANY x in the field — every tick fired a phantom goal.)

        Which team defends which side is determined separately by
        _get_defending_team via the team_*_goal_x attributes.
        """
        x, y = ball_pos
        field = snap["field"]

        # Check if ball is in goal area (y within goal bounds)
        goal_top = field["goal_top"]
        goal_bottom = field["goal_bottom"]

        if not (goal_bottom <= y <= goal_top):
            return False

        # Geometric goal lines, halftime-independent.
        field_width = field["width"]
        return x <= 0.0 or x >= field_width

    def _get_defending_team(self, ball_pos: tuple[float, float], snap: dict) -> str:
        """Determine which team is defending based on which side was crossed.

        Compares the crossed side (x=0 or x=field_width) to each team's
        current goal_x — which DOES swap at halftime. Whichever team's
        goal is at the crossed side is the defender.
        """
        x, _ = ball_pos
        field = snap["field"]
        field_width = field["width"]

        # Determine which physical side the ball crossed.
        crossed_x = 0.0 if x <= 0.0 else field_width
        # Match to the team whose goal is at that x (post-swap aware).
        if abs(field["team_a_goal_x"] - crossed_x) < 1e-6:
            return "team_a"
        return "team_b"

    def _get_attacking_team(self, defending_team: str) -> str:
        """Get the attacking team given the defending team."""
        return "team_b" if defending_team == "team_a" else "team_a"

    def _find_goalkeeper(self, team: str, snap: dict) -> str | None:
        """Find the goalkeeper for the specified team.

        Real GSM snapshots use 'role' (per ADR-0004 / GSM init); fixture
        snapshots in the 5 long-standing advisory tests use 'position_type'.
        Accept either so both paths work. Long-term cleanup: migrate the
        advisory test fixtures to 'role' and drop the alias.
        """
        for player in snap["players"].values():
            role = player.get("role") or player.get("position_type")
            if player["team"] == team and role == "GK":
                return player["player_id"]
        return None

    def _attempt_goalkeeper_save(self, gk_id: str, ball_pos: tuple[float, float],
                                ball_vel: tuple[float, float], snap: dict, tick: int) -> tuple[str, str]:
        """Execute ARE GDD Rule 14a + ADR-0018 goalkeeper save attempt.

        Per ADR-0018 (2026-04-22): 3-state outcome.
          - "caught": clean catch (current "success" path)
          - "blocked": parry — ball deflects with reduced speed, still loose
          - "missed": GK misses, goal scored (current "failed" path)

        Returns:
            (outcome, reason) where outcome is one of {"caught", "blocked", "missed"}.
            Backward note: ARE Phase 7 used to test `save_success: bool` —
            the call site is updated alongside this signature change.
        """
        gk_player = next(p for p in snap["players"].values() if p["player_id"] == gk_id)
        gk_pos = gk_player["position"]

        # Effective save skill (2026-06-08, spec gk-save-rate-tuning): use the
        # keeper's dedicated `save` rating (GK-only attr, already in
        # player_state) blended with generic skill via the engine's standard
        # (2*specialised + skill)/3 convention. Fall back to skill when `save`
        # is absent (mock fixtures / degenerate configs).
        gk_state = self.gsm.build_player_state(gk_id)
        gk_skill = gk_state.get("skill", 1)
        gk_save = gk_state.get("save", gk_skill)
        eff_save = (2.0 * gk_save + gk_skill) / 3.0
        # Health-factor multiplier (a tired GK has weaker reflexes).
        eff_save *= self._health_factor(gk_state)

        # ARE F1: distance from GK to ball
        dist_to_ball = ((gk_pos[0] - ball_pos[0])**2 + (gk_pos[1] - ball_pos[1])**2)**0.5

        # ARE F2: ball speed
        ball_speed = (ball_vel[0]**2 + ball_vel[1]**2)**0.5

        # ARE F3
        save_prob = (GK_SAVE_WEIGHT * eff_save) / (GK_SAVE_WEIGHT * eff_save + ball_speed + dist_to_ball)

        # Single hash_01 roll, two thresholds:
        #   draw < save_prob * caught_share        → CAUGHT
        #   draw < save_prob                       → BLOCKED (parry)
        #   else                                   → MISSED (goal)
        caught_share = self._gk_caught_share()
        caught_threshold = save_prob * caught_share

        draw = hash_01(self.gsm.seed, tick, gk_id, "goalkeeper_save")
        if draw < caught_threshold:
            return "caught", "skill_sufficient"
        if draw < save_prob:
            return "blocked", "parried"
        return "missed", "skill_insufficient"

    def _record_goal(self, defending_team: str, snap: dict) -> None:
        """Record goal in GSM state by incrementing the attacking team's score.

        Per ADR-0016 (2026-04-22): closes the long-standing TODO. Calls
        gsm.record_goal(scoring_team) — the GSM mutation API has existed since
        GSM Story 003 but the ARE-side caller was never implemented, which
        caused every goal-line crossing to silently no-op (5 advisory tests
        flagged this for months).
        """
        attacking_team = self._get_attacking_team(defending_team)
        self.gsm.record_goal(attacking_team)
        pass

    def _provider_for_team(self, team: str) -> str:
        """Get LLM provider for the given team.

        TODO: Read from MatchConfig when available. For now returns 'unknown'.
        """
        return "unknown"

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
from typing import Any

from src.foundation.action_resolution_engine.defensive_shape import (
    corrected_actions, keeper_angle, keeper_recall,
)
from src.foundation.action_resolution_engine import set_pieces
from src.foundation.action_resolution_engine.physics3d import FLAIR_DUEL, Physics3D
from src.foundation.sandbox import ExecutionStatus
from src.foundation.simulation_utils import hash_01
import src.core.ball_physics_system as bps
from src.core.player_movement_system import MOVE_UNIT_PER_TICK
from src.core.injury_model import (
    CHALLENGE_FORCE, SPRINT_SPEED, performance_factor, roll_injury, vulnerability,
)

logger = logging.getLogger(__name__)

# GK save tuning (2026-06-08, spec gk-save-rate-tuning). Weights the keeper's
# effective save skill in the save-probability formula so realistic keepers stop
# the majority of on-target shots. 1.0 ≈ legacy behavior; raise to suppress goals.
# Calibrated against ~1-3 goals per 5-minute match. Code constant by design — no
# SimulationConfig/UI knob (see spec).
GK_SAVE_WEIGHT = 2.0
# With engine keeper positioning (issue #41) keepers stand in the middle and
# also gather shots before the line, so the save roll needs less help. 1.2
# gives about 2.3 goals per match and 10% conversion on World Cup fixtures.
GK_SAVE_WEIGHT_POSITIONED = 1.2

# Issue #38 (IFAB Law 12/13/14) — foul-system constants. Geometry matches
# the real FIFA pitch (and the UI markings in static/app.js): penalty area
# 16.5 u deep, penalty mark 11.0 u from the goal line. The offensive rating
# weights tackle effectiveness: ±15% at the rating extremes.
PENALTY_AREA_DEPTH = 16.5
PENALTY_MARK_DIST = 11.0
OFFENSIVE_TACKLE_WEIGHT = 0.15
# A duel this soon after a player got the ball is a challenge at his first touch, not a take-on.
FIRST_TOUCH_SECONDS = 0.5

# Issue #30 — opponents' minimum distance at restarts that had no exclusion
# zone before walk-in restarts (Law 17 corners, Law 15 throw-ins).
CORNER_EXCLUSION_RADIUS = 9.15
THROW_IN_EXCLUSION_RADIUS = 2.0
# Law 8: everyone else stays 4 m away from a dropped ball (issue #102).
DROPPED_BALL_EXCLUSION_RADIUS = 4.0
# A walking restart taker this close to the ball has arrived.
RESTART_ARRIVAL_RADIUS = 0.5
# An opponent this close puts the player on the ball under pressure.
PRESSURE_RADIUS = 3.0
# A longer match has more challenges, but far from in proportion: teams keep the
# ball more calmly. The foul chance falls with this power of the length.
FOULS_BY_LENGTH = 0.15
# Issue #135 — a pass of this length has the full error (3D physics only), and
# an opponent closer than this to the passer adds to it.
PASS_ERROR_REFERENCE = 25.0
PASS_PRESSURE_RANGE = 3.0
# Clearance flight distance (u) = base + per_power * power: 28 u to 50 u.
CLEAR_BASE_DISTANCE = 20.0
CLEAR_DISTANCE_PER_POWER = 1.5
CLEAR_MAX_ANGLE_SPREAD = 0.35


def _player_available(player: Any) -> bool:
    """True if a GSM player record belongs to someone currently on the pitch."""
    return isinstance(player, dict) and not player.get("sent_off", False)


def expected_goals(distance: float, mouth_angle: float) -> float:
    """Chance quality of a shot from its distance and the visible goal angle.

    A logistic curve fitted to 1,500 simulated shots, so that expected and
    scored goals agree. About 0.19 from the penalty spot, 0.09 at the edge of
    the area and 0.03 from 25 u, close to reported open-play values.
    """
    import math
    logit = -1.45 - 0.0925 * distance + 1.56 * mouth_angle
    return 1.0 / (1.0 + math.exp(-logit))


def _is_finite_number(value: Any) -> bool:
    """True only for a real, finite int/float.

    Action fields originate in untrusted, LLM-generated sandbox code and may be
    any type (e.g. a (dx, dy) tuple mistakenly passed as a scalar angle). Guard
    numeric validation with this before math.isfinite(), which raises TypeError
    on non-real inputs. bool is excluded — it is not a meaningful coordinate.
    """
    import math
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

    def __init__(self, gsm: Any, pms: Any, bps: Any, sandbox: Any, fallback_handler: Any) -> None:
        """Initialize Action Resolution Engine with injected dependencies.

        Args:
            gsm: GameStateManager instance for state access and mutations
            pms: Player Movement System for computing movement results
            bps: Ball Physics System for ball motion and control contests
            sandbox: Sandbox for safe LLM code execution
            fallback_handler: FallbackHandler for handling execution failures
        """
        self.gsm = gsm
        self.pms = pms
        self.bps = bps
        self.sandbox = sandbox
        self.fallback_handler = fallback_handler
        # Tracks the most-recent player to Pass or Shoot — used for goal
        # attribution when the ball later crosses the goal line. Per the
        # ADR-0015 amendment (2026-04-22) this no longer blocks pickup;
        # the unified per-player cooldown handles that role.
        self._last_ball_action_pid: str | None = None
        # Tick-local state variables
        self._ball_just_passed = False
        self._last_touching_team: str | None = None
        # Bugfix #22 stalemate breaker — persists across ticks. Counts
        # consecutive ticks the carried ball has stayed within
        # _STUCK_RADIUS of an anchor point; at _STUCK_MAX_TICKS the ball is
        # turned over to the nearest opponent so the match can't freeze.
        self._stuck_anchor_pos: tuple[float, float] | None = None
        self._stuck_ticks = 0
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
        self._restart_exclusion: tuple[tuple[float, float], str, float] | None = None
        # Issue #169: defender -> spot in the wall, until the free kick is taken.
        self._wall: dict[str, tuple[float, float]] = {}
        # Issue #170: a penalty that is being prepared: taker, keeper, goal_x.
        self._penalty: dict[str, Any] | None = None
        # Distance of the most recent shot, for the long-shot save bonus.
        self._last_shot_distance: float | None = None
        # Issue #129: only consulted while simulation.physics_3d_enabled is on.
        self.physics = Physics3D(self)

    # Stalemate breaker tuning (bugfix #22). 50 ticks at the default 10
    # ticks/sec rate = 5s of an effectively motionless carried ball. The
    # radius tolerates a pinned ball that wobbles in place without ever
    # making net progress, while a genuinely dribbled ball clears it.
    _STUCK_MAX_TICKS = 50
    _STUCK_RADIUS = 2.0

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
        self._cooldown_blocked: dict[str, str] = {}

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

        # Phase 2: callback invocation + fallback routing
        actions: dict[str, Any] = {}
        failures: dict[str, dict] = {}

        pending_kicker = self._pending_kick[0] if self._pending_kick else None
        if self._restart_walk is not None:
            pending_kicker = self._restart_walk["kicker"]
        for player in snap["players"].values():
            pid = player["player_id"]
            team = player["team"]

            # Build per-player game_state with my_player_id and my_team
            # injected. restart_kicker (issue #38, Laws 13/15/16/17) tells strategies
            # who must put the ball in play — that player's Move is blocked.
            game_state = {**snap, "my_player_id": pid, "my_team": team,
                          "restart_kicker": pending_kicker}
            player_state = self.gsm.build_player_state(pid)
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
        validated_actions, validation_reasons = self._validate_actions(actions, snap, tick)

        # Issue #30: engine-directed movement (restart walks, defensive shape).
        engine_moves = self._engine_directed_moves(validated_actions, snap)
        for pid, (move, _) in engine_moves.items():
            validated_actions[pid] = move
            validation_reasons.pop(pid, None)
            self._cooldown_blocked.pop(pid, None)

        # Phase 4: Movement compute-all-then-commit + dribble contest (Story 004)
        dribble_consumed = self._resolve_phase4(validated_actions, snap, tick)
        self._advance_restart_walk(tick)

        # Phase 5: Ball action (Pass + Shoot resolution) (Story 005)
        # Phase 4 may have changed possession via dribble contests. Since GSM doesn't expose
        # get_carrier_id(), we find current carrier by checking who has has_ball=True after Phase 4.
        current_carrier = None
        for pid in snap["players"]:
            player_state = self.gsm.build_player_state(pid)
            if player_state.get("has_ball", False):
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
            action_records[pid] = record

        for pid, failure in failures.items():
            if pid in action_records:
                action_records[pid].update(failure)

        # Merge dribble records from Phase 4 (per-carrier outcome of any
        # dribble contest that fired during their move). The carrier's base
        # action stays "Move" — we add `dribble_result` + `dribble_target`
        # alongside, and the tick-engine classifier surfaces the event.
        for pid, drib_record in getattr(self, "_dribble_records", {}).items():
            if pid in action_records:
                action_records[pid].update(drib_record)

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

        if self._physics_3d():
            self.physics.step_dead_ball()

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

        # Stamina / health drain + recovery (added 2026-04-23). Runs
        # AFTER all phases so the formulas this tick used the players'
        # pre-tick health.
        self._apply_health_drain(validated_actions, snap, tick)

        # Bugfix #22: break a frozen match (ball pinned under a carrier with
        # no pressure). Runs last, on the ball position settled this tick.
        self._check_stalemate(tick)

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
        if not self._physics_3d():
            return None
        if self.gsm.state.ball["carrier_id"] is not None:
            self.physics.clear_dead_ball()       # play has restarted
        return self.physics.dead_ball()

    def pause_tick(self) -> None:
        """One tick of the pause after a goal: the ball settles in the net and
        the players run out."""
        if self._physics_3d():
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
        import math
        from src.foundation.action import Clear, Move, Pass, Shoot, Tackle, Hold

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

        for pid, action in actions.items():
            player_record = players_by_id[pid]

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
                # The engine takes the penalty (issue #170).
                validated[pid] = Shoot(angle=0.0, power=20)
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
                if (pid == carrier_id and isinstance(action, (Pass, Shoot)) and not is_pending_kicker
                        and self._sets_himself(pid, action, snap, tick)):
                    validated[pid] = Hold()
                    reasons[pid] = "setting_up"
                    continue

            if isinstance(action, Move):
                # Reject non-real / non-finite values from sandbox output
                if not (_is_finite_number(action.dx) and _is_finite_number(action.dy) and _is_finite_number(action.speed)):
                    validated[pid] = Hold()
                    reasons[pid] = "non_finite_move"
                    continue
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
                    effective_power = min(floored_power, player_strength)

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

                    # Floor power to 1, then cap by strength
                    floored_power = max(1, action.power)
                    effective_power = min(floored_power, player_strength)

                    validated[pid] = Shoot(
                        angle=action.angle, power=effective_power,
                        height=action.height if _is_finite_number(action.height) else None,
                        curve=action.curve if _is_finite_number(action.curve) else 0.0)

                    # Track reason if power was capped
                    if effective_power < action.power:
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
                    effective_power = min(max(1, action.power), strength)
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

    def _enforce_player_separation(
        self,
        positions: dict,
        min_sep: float,
        field_w: float,
        field_h: float,
    ) -> dict:
        """Per ADR-0017: single-pass pairwise separation. Players within
        min_sep of each other are pushed apart equally along the
        center-to-center vector. Field-boundary clamp applied per push.

        Deterministic: iterates pairs in sorted player_id order. For 10
        players in a sparse 100x60 field, single pass converges; rare
        cascade edges self-correct on the next tick.
        """
        out = {pid: pos for pid, pos in positions.items()}
        pids = sorted(out.keys())

        for i in range(len(pids)):
            pid_i = pids[i]
            for j in range(i + 1, len(pids)):
                pid_j = pids[j]
                xi, yi = out[pid_i]
                xj, yj = out[pid_j]
                dx = xj - xi
                dy = yj - yi
                d = (dx * dx + dy * dy) ** 0.5
                if d >= min_sep:
                    continue
                # Compute push direction; handle exact-overlap edge case
                if d < 1e-6:
                    ux, uy = 1.0, 0.0
                    d = 1e-6
                else:
                    ux = dx / d
                    uy = dy / d
                overlap = min_sep - d
                push = overlap / 2.0
                # Push apart, clamp to field
                out[pid_i] = (
                    max(0.0, min(field_w, xi - ux * push)),
                    max(0.0, min(field_h, yi - uy * push)),
                )
                out[pid_j] = (
                    max(0.0, min(field_w, xj + ux * push)),
                    max(0.0, min(field_h, yj + uy * push)),
                )
        return out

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
        return self._sim_float("tackle_block_speed_min", 1.0)

    def _tackle_block_speed_max(self) -> float:
        return self._sim_float("tackle_block_speed_max", 3.0)

    def _gk_caught_share(self) -> float:
        return self._sim_float("gk_caught_share", 0.60)

    def _gk_block_speed_factor(self) -> float:
        return self._sim_float("gk_block_speed_factor", 0.4)

    def _tackle_range(self) -> float:
        return self._sim_float("tackle_range", 2.0)

    def _tackle_settle_grace(self) -> int:
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        if sim is None:
            return 3
        v = getattr(sim, "tackle_settle_grace_ticks", 3)
        return v if isinstance(v, int) and not isinstance(v, bool) else 3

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
        return self._sim_float("tackle_foul_base", 0.44)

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
        return v if isinstance(v, int) and not isinstance(v, bool) else 20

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
        return performance_factor(
            player,
            self._sim_float("injury_knock_factor", 0.90),
            self._sim_float("injury_minor_factor", 0.75),
            self._sim_float("injury_major_factor", 0.45),
        )

    def _movement_state(self, pid: str) -> dict:
        """Player state for movement: injuries slow the player down."""
        state = self.gsm.build_player_state(pid)
        factor = self._injury_factor(state)
        return {**state, "speed": state["speed"] * factor} if factor < 1.0 else state

    def _resolve_injuries(self, actions: dict[str, Any], snap: dict, tackle_records: dict,
                          records: dict, tick: int) -> None:
        """Roll for contact and non-contact injuries and log them.

        A major injury stops play with a dropped ball (Law 8) unless this
        tick already ended in a restart or a goal.
        """
        from src.foundation.action import Move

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
            if severity == "major":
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
        self.gsm.set_pass_landing_zone(None)
        taker = self._select_restarter(team, spot, exclude_role="GK", exclude_pid=injured)
        self._begin_restart(taker, spot, team, tick,
                            exclusion_radius=DROPPED_BALL_EXCLUSION_RADIUS)
        records["system"] = {
            "action": "Hold", "result": "ok", "tick": tick,
            "injury_stoppage": True, "injured_player": injured,
            "restart_type": "dropped_ball", "restart_team": team,
            "restart_spot": spot, "kicker_id": taker,
        }

    # Per-action base health cost. Positive = drain, applied as
    # `-base × (1 - stamina/20) × drain_factor`. Recovery values
    # (Hold, low-Move) are flat positive amounts.
    _BASE_DRAIN = {"Move": 0.3, "Pass": 2.0, "Shoot": 4.0, "Clear": 3.0, "Tackle": 4.0}
    _RECOVER_HOLD = 1.5
    _RECOVER_MOVE_LOW = 0.5
    _MOVE_LOW_SPEED = 0.5  # Move actions with speed ≤ this are jogging

    def _apply_health_drain(self, validated_actions, snap, tick):
        """Walk every actor and adjust current_health based on what they
        chose this tick. Called once at the end of resolve_tick.

        Cooldown-blocked players get the substituted Hold's recovery
        (they didn't actually pass/shoot), which is intentional —
        cooldown already throttles them; piling on health drain would
        over-punish.
        """
        if not hasattr(self.gsm, "adjust_health"):
            return  # mock GSM in tests
        drain_factor = self._health_drain_factor()
        scale = self._match_scale()  # as tired after 90 minutes, whatever the length
        for pid, action in validated_actions.items():
            pstate = snap.get("players", {}).get(pid, {})
            stamina = pstate.get("stamina", 10)
            drain_mod = max(0.0, 1.0 - stamina / 20.0)
            name = type(action).__name__
            if name == "Hold":
                delta = self._RECOVER_HOLD
            elif name == "Move":
                speed = float(getattr(action, "speed", 1.0))
                if speed <= self._MOVE_LOW_SPEED:
                    delta = self._RECOVER_MOVE_LOW
                else:
                    delta = -self._BASE_DRAIN["Move"] * drain_mod * drain_factor
            elif name in ("Pass", "Shoot", "Clear", "Tackle"):
                delta = -self._BASE_DRAIN[name] * drain_mod * drain_factor
            else:
                delta = 0.0
            if delta != 0.0:
                try:
                    self.gsm.adjust_health(pid, delta * scale)
                except Exception:
                    pass  # defensive: mock GSM with non-functional adjust_health

    # ── Engine-directed movement (issue #30) ───────────────────────
    def _sim_flag(self, name: str) -> bool:
        """Boolean knob; only an explicit True counts (mock GSMs stay inert)."""
        sim = getattr(getattr(self.gsm, "config", None), "simulation", None)
        return getattr(sim, name, False) is True

    def _engine_directed_moves(self, actions: dict[str, Any],
                               snap: dict) -> dict[str, tuple[Any, str]]:
        """Movement the engine imposes this tick: {pid: (Move, reason)}.

        Restart duties outrank going after the ball, which outranks shape. While the ball is dead there
        is nothing to contest, so shape correction still applies to everyone
        without a restart duty.
        """
        moves: dict[str, tuple[Any, str]] = {
            pid: (move, "defensive_shape")
            for pid, move in self._defensive_shape_moves(actions, snap).items()
        }
        for pid, move in self._keeper_moves(actions, snap).items():
            moves.setdefault(pid, (move, "keeper_positioning"))
        if self._physics_3d():
            for pid, move in self.physics.pursuit_moves(actions, snap).items():
                moves[pid] = (move, "ball_pursuit")
        moves.update(self._restart_moves(snap))
        return moves

    def _defensive_shape_moves(self, actions: dict[str, Any], snap: dict) -> dict[str, Any]:
        if not self._sim_flag("defensive_shape_enabled"):
            return {}
        ball = snap.get("ball", {})
        attacking = ball.get("possession") or self._last_touching_team
        field = snap.get("field", {})
        recalled = keeper_recall(actions, snap["players"], {
            t: field[f"{t}_goal_x"] for t in ("team_a", "team_b") if f"{t}_goal_x" in field})
        if attacking not in ("team_a", "team_b"):
            return recalled
        defending = self._get_attacking_team(attacking)  # i.e. the other team
        own_goal_x = field.get(f"{defending}_goal_x")
        if not isinstance(own_goal_x, (int, float)):
            return recalled
        return recalled | corrected_actions(
            actions, snap["players"], ball["position"], defending, own_goal_x,
            self._sim_float("defensive_shape_strength", 0.8),
            ball_velocity=ball.get("velocity", (0.0, 0.0)),
        )

    def _keeper_moves(self, actions: dict[str, Any], snap: dict) -> dict[str, Any]:
        if not self._sim_flag("keeper_positioning_enabled"):
            return {}
        field = snap.get("field", {})
        if not {"goal_top", "goal_bottom", "team_a_goal_x", "team_b_goal_x"} <= field.keys():
            return {}
        return keeper_angle(
            actions, snap["players"],
            {t: field[f"{t}_goal_x"] for t in ("team_a", "team_b")},
            (field["goal_top"] + field["goal_bottom"]) / 2.0,
            snap["ball"]["position"], MOVE_UNIT_PER_TICK)

    def _restart_moves(self, snap: dict) -> dict[str, tuple[Any, str]]:
        """Taker runs to the ball; opponents walk out of the exclusion zone."""
        from src.foundation.action import Move

        moves: dict[str, tuple[Any, str]] = {}
        if self._restart_exclusion is not None:
            spot, team, radius = self._restart_exclusion
            for pid, p in snap["players"].items():
                # Law 13: the keeper may stay on the goal line between the posts.
                if p["team"] != team or p.get("role") == "GK":
                    continue
                dx, dy = p["position"][0] - spot[0], p["position"][1] - spot[1]
                if (dx * dx + dy * dy) ** 0.5 >= radius:
                    continue
                if abs(dx) + abs(dy) < 1e-6:
                    dx = 1.0
                moves[pid] = (Move(dx=dx, dy=dy, speed=1.0), "restart_retreat")
        for pid, spot in self._wall.items():
            if pid in snap["players"]:
                moves[pid] = (self._walk_to(snap["players"][pid], spot), "free_kick_wall")
        if self._penalty is not None:
            moves.update(self._penalty_moves(snap))
        if self._restart_walk is not None:
            kicker = self._restart_walk["kicker"]
            spot = self._restart_walk["spot"]
            pos = snap["players"][kicker]["position"]
            moves[kicker] = (Move(dx=spot[0] - pos[0], dy=spot[1] - pos[1], speed=1.0),
                             "restart_walk")
        return moves

    @staticmethod
    def _walk_to(player: dict, spot: tuple[float, float]) -> Any:
        from src.foundation.action import Hold, Move

        dx, dy = spot[0] - player["position"][0], spot[1] - player["position"][1]
        away = math.hypot(dx, dy)
        return Hold() if away < 0.3 else Move(dx=dx, dy=dy, speed=max(0.15, min(1.0, away / 4.0)))

    def _penalty_moves(self, snap: dict) -> dict[str, tuple[Any, str]]:
        """Law 14: everyone but the taker and the keeper stays out of the area."""
        from src.foundation.action import Hold, Move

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
            elif depth < set_pieces.PENALTY_CLEAR_DEPTH + 3.0:
                moves[pid] = (Hold(), "penalty")
        return moves

    def dead_ball(self) -> tuple[int, str] | None:
        """(tick awarded, taker) while a restart is waiting to be taken."""
        if self._restart_walk is not None:
            return (self._restart_walk["tick"], self._restart_walk["kicker"])
        if self._pending_kick is not None:
            return (self._pending_kick[1], self._pending_kick[0])
        return None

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
            self._wall = {}
            self._penalty = None

    def _begin_restart(self, kicker_id: str | None, spot: tuple[float, float],
                       team: str, tick: int, *, offside_exempt: bool = False,
                       exclusion_radius: float = 0.0, wait: int = 0) -> None:
        """Hand a dead ball at `spot` to `kicker_id` of `team`.

        With walk-in restarts the taker first has to run there, so nobody
        teleports (issue #30); otherwise they are placed on the ball at once.
        `wait` is the least number of ticks before play goes on.
        """
        if kicker_id is None:
            return
        self._last_touching_team = team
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
        self.gsm.apply_move(kicker_id, spot)
        self.gsm.stop_player(kicker_id)
        self.gsm.transfer_possession(None, kicker_id)
        self.physics.clear_dead_ball()
        # Don't trigger cooldown for the restart — the taker hasn't ACTED yet.
        # Law 11: no offside directly from a goal kick, throw-in, or corner.
        if offside_exempt:
            self._restart_kick_pid = kicker_id
        # Laws 13/15/16/17: the taker must kick, cannot run with the ball and
        # cannot be tackled until the ball is in play.
        self._pending_kick = (kicker_id, tick)

    def _dead_ball_wait(self, restart_type: str) -> int:
        """Ticks until a ball that went out is played again: at corners the tall players come forward."""
        ticks = int(self._sim_float("ball_out_ticks", 15))
        return max(ticks, set_pieces.CORNER_TICKS) if restart_type == "corner_kick" and ticks else ticks

    def _advance_restart_walk(self, tick: int) -> None:
        """After movement: give the taker the ball once they reach it."""
        walk = self._restart_walk
        if walk is None:
            return
        kicker, spot = walk["kicker"], walk["spot"]
        pos = self.gsm.state.players[kicker]["position"]
        arrived = ((pos[0] - spot[0]) ** 2 + (pos[1] - spot[1]) ** 2) ** 0.5 <= RESTART_ARRIVAL_RADIUS
        waited = tick - walk["tick"]
        if arrived and waited >= walk.get("wait", 0) or waited >= self._sim_float("restart_walk_max_ticks", 80):
            self._restart_walk = None
            self._complete_restart(kicker, spot, tick, walk["offside_exempt"])

    @staticmethod
    def _composure_factor(player: dict, snap: dict) -> float:
        """Accuracy under pressure compared with a player of ordinary nerves."""
        usual = (player["skill"] + player.get("discipline", player["skill"])) / 2.0
        calm = player.get("composure")
        if not isinstance(calm, (int, float)):
            return 1.0
        x, y = player["position"]
        nearest = min((math.hypot(p["position"][0] - x, p["position"][1] - y)
                       for p in snap["players"].values() if p["team"] != player["team"]), default=99.0)
        close = max(0.0, 1.0 - nearest / PRESSURE_RADIUS)
        return 1.0 + 0.03 * close * (calm - usual) if abs(calm - usual) >= 1.0 else 1.0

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
        from src.foundation.action import Hold, Move

        # ADR-0022 amendment d: read the snap-enabled toggle from
        # SimulationConfig (default True) — used for both Move and Hold paths.
        sim_cfg = getattr(getattr(self.gsm, "config", None), "simulation", None)
        snap_enabled = getattr(sim_cfg, "formation_snap_enabled", True)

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
                    field_width=pitch_w, field_height=pitch_h,
                    snap_enabled=snap_enabled,
                )
                move_results[pid] = (final_pos, dribble_target)

        # ADR-0022 amendment d (option B): also feed Hold actions through PMS
        # so the soft snap can drift idle players toward their dynamic anchor
        # (matches ADR-0013 original intent — "snap is for idle players").
        # Pass/Shoot/Tackle/Pickup are NOT routed through PMS — those are
        # explicit actions that pin the player's location. Only Hold means
        # "I'm not actively moving but I'm still on the field".
        for pid, action in validated_actions.items():
            if isinstance(action, Hold):
                action_dict = {"type": "hold"}
                player_state = self.gsm.build_player_state(pid)
                final_pos, dribble_target = self.pms.resolve_movement(
                    pid, action_dict, player_state, snap,
                    field_width=pitch_w, field_height=pitch_h,
                    snap_enabled=snap_enabled,
                )
                # Only record the result if it actually changed — when snap
                # is disabled or the player is the carrier, final_pos ==
                # current_pos so there's nothing to commit. (Avoids a no-op
                # apply_move call when snap_enabled=False, keeping the
                # gsm.apply_move counts identical to the pre-amendment-d
                # behavior in tests that mock the GSM.)
                current_pos = player_state["position"]
                if final_pos != current_pos:
                    move_results[pid] = (final_pos, dribble_target)

        if self._physics_3d():
            self._move_with_momentum(validated_actions, move_results, snap)
        # Per ADR-0017: separation pass before commit. When enabled
        # (min_player_separation > 0), build the full set of 10 players'
        # final positions, apply pairwise separation, then commit ALL 10
        # (non-movers may have shifted from incoming pushes). When disabled
        # (or in mock-based unit tests), commit only the movers — old behavior.
        min_sep = self._min_player_separation()
        if self._physics_3d():
            pass  # moved and separated above
        elif min_sep > 0:
            all_pos: dict[str, tuple[float, float]] = {}
            for player in snap["players"].values():
                pid = player["player_id"]
                if pid in move_results:
                    all_pos[pid] = move_results[pid][0]
                else:
                    all_pos[pid] = player["position"]

            field = snap.get("field", {})
            field_w = field.get("width", 100.0)
            field_h = field.get("height", 60.0)
            all_pos = self._enforce_player_separation(all_pos, min_sep, field_w, field_h)
            # Update move_results so the dribble contest below uses the
            # post-separation positions for movers.
            for pid in list(move_results.keys()):
                _, dribble_target = move_results[pid]
                move_results[pid] = (all_pos[pid], dribble_target)

            # Commit ALL 10 — non-movers may have shifted from separation pushes
            for pid, pos in all_pos.items():
                self.gsm.apply_move(pid, pos)
        else:
            # Separation disabled: original behavior — commit only movers
            for pid, (final_pos, _) in move_results.items():
                self.gsm.apply_move(pid, final_pos)

        # Dribble contests (after all moves committed)
        dribble_consumed: set[str] = set()
        # Per-carrier dribble outcome records, surfaced via resolve_tick into
        # the merged action_records so the Event Log shows dribble moments.
        # Was silent before 2026-04-22 (only classifier wiring existed; no
        # actual records produced — every dribble contest invisible in logs).
        self._dribble_records: dict[str, dict] = {}
        players_by_id = {p["player_id"]: p for p in snap["players"].values()}
        seed = self.gsm.seed  # Get seed from GameStateManager

        for pid, (_, dribble_target) in move_results.items():
            if dribble_target is None:
                continue
            if self._physics_3d() and self.physics.recovering(pid, dribble_target, tick):
                continue
            carrier = players_by_id[pid]
            defender = players_by_id[dribble_target]
            attacker_power = ((carrier["dribbling"] + carrier["speed"]) / 2
                              * self._injury_factor(carrier))
            if self._physics_3d():
                attacker_power *= self.physics.running_control(pid, carrier)
                if self.physics.inspired(pid, tick):
                    attacker_power *= FLAIR_DUEL
            defender_power = defender["strength"] * self._injury_factor(defender)
            prob = self._duel(attacker_power, defender_power)
            draw = hash_01(seed, tick, pid, dribble_target)
            if draw >= prob:  # FAIL → defender steals
                poked = (self.physics.poked_out(self.gsm.state.players[pid]["position"], dribble_target, tick)
                         if self._physics_3d() else None)
                self.gsm.transfer_possession(pid, None if poked else dribble_target)
                if poked:
                    self.gsm.update_ball_velocity(poked)
                    self.gsm.set_pass_landing_zone(None)
                    self._last_touching_team = defender["team"]
                self._dribble_records[pid] = {
                    "dribble_result": "failed",
                    "dribble_target": dribble_target,
                }
            else:  # SUCCESS → carrier dribbles past
                if self._physics_3d():
                    self.physics.beat(pid, dribble_target, tick)
                self._dribble_records[pid] = {
                    "dribble_result": "success",
                    "dribble_target": dribble_target,
                }
            if self._just_received(pid, tick):
                # He is challenged while he takes the ball: a tackle, nobody is taken on.
                self._dribble_records[pid]["first_touch"] = True
            dribble_consumed.add(dribble_target)

        self._heavy_touch(validated_actions, players_by_id, dribble_consumed, tick)

        # Store for Story 006 (Phase 6) to read
        self.dribble_consumed = dribble_consumed
        self.move_results = move_results
        return dribble_consumed

    def _ticks_per_second(self) -> float:
        rate = getattr(getattr(getattr(self.gsm, "config", None), "match", None), "tick_rate", 10)
        return float(rate) if isinstance(rate, (int, float)) and not isinstance(rate, bool) else 10.0

    def _just_received(self, pid: str, tick: int) -> bool:
        """Less than half a second since the player got the ball?"""
        since = self.gsm.get_last_action_tick(pid)
        return isinstance(since, int) and 0 <= tick - since < FIRST_TOUCH_SECONDS * self._ticks_per_second()

    def _heavy_touch(self, actions: dict, players: dict, contested: set[str], tick: int) -> None:
        """The faster a player runs with the ball, the easier he loses it on his own."""
        pid = self.gsm.state.ball["carrier_id"]
        if (not self._physics_3d() or contested or self._pending_kick is not None
                or pid not in players or players[pid]["role"] == "GK"
                or type(actions.get(pid)).__name__ != "Move"):
            return
        if self.physics.heavy_touch(pid, players[pid], tick):
            self.gsm.transfer_possession(pid, None)
            self.gsm.set_pass_landing_zone(None)
            self.gsm.record_action_cooldown(pid, tick)
            self._last_touching_team = players[pid]["team"]
            self._last_ball_action_pid = None
            self._dribble_records[pid] = {"heavy_touch": True}

    def _sets_himself(self, pid: str, kick: Any, snap: dict, tick: int) -> bool:
        """Players stop, or nearly stop, before all but the shortest passes."""
        if not self._physics_3d():
            return False
        distance = 99.0
        target = getattr(kick, "target_pos", None)
        if (isinstance(target, (tuple, list)) and len(target) == 2
                and all(_is_finite_number(v) for v in target)):
            x, y = snap["players"][pid]["position"]
            distance = ((target[0] - x) ** 2 + (target[1] - y) ** 2) ** 0.5
        return self.physics.must_set_himself(pid, type(kick).__name__, distance, snap, tick)

    def _physics_3d(self) -> bool:
        return self._sim_flag("physics_3d_enabled")

    def _move_with_momentum(self, actions: dict[str, Any], move_results: dict,
                            snap: dict) -> None:
        """Issue #129: treat each move as an intent and let physics carry it out.

        Updates `move_results` in place with where everyone really ends up.
        """
        from src.foundation.action import Clear, Pass, Shoot, Tackle

        intents = {}
        for pid, (target, _) in move_results.items():
            pos = snap["players"][pid]["position"]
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
        from src.foundation.action import Clear, Pass, Shoot
        import math

        if current_carrier is None:
            return {}

        action = validated_actions.get(current_carrier)
        if not isinstance(action, (Pass, Shoot, Clear)):
            return {}

        passer = next(p for p in snap["players"].values() if p["player_id"] == current_carrier)
        # BALL_SPEED_PER_POWER calibrated per ADR-0014 (2026-04-22): power=20
        # → 3.5 units/tick = 35 m/s (Roberto Carlos territory). Was 0.6.
        BALL_SPEED_PER_POWER = 0.175
        seed = self.gsm.seed
        skill = passer["skill"]
        # Specialised attributes (added 2026-04-23). Falls back to skill
        # when not set so old fixtures behave identically.
        passing_attr = passer.get("passing", skill)
        shooting_attr = passer.get("shooting", skill)
        # Effective skill = (2 * specialised + skill) / 3. Specialist
        # dominates the result while skill still cushions a poor specialist
        # / lifts a good generalist by ~33%.
        pass_eff_skill = (2.0 * passing_attr + skill) / 3.0
        shot_eff_skill = (2.0 * shooting_attr + skill) / 3.0
        # Health multiplier (added 2026-04-23): a tired passer/shooter
        # gets a wider spread. Compounds with the specialised blend so
        # a fresh specialist still beats an exhausted specialist by a
        # lot, but a tired specialist still beats a fresh generalist.
        h_factor = self._health_factor(passer)
        pass_eff_skill *= h_factor
        shot_eff_skill *= h_factor
        # Issue #216: with an opponent close, a calm player loses less of it.
        calm = self._composure_factor(passer, snap)
        pass_eff_skill = min(20.0, pass_eff_skill * calm)
        shot_eff_skill = min(20.0, shot_eff_skill * calm)

        # Per ADR-0018 (2026-04-22): continuous skill-based deviation. The
        # spread_factor exponent (0.7) flattens the high-skill tail so a
        # rating of ≥15 feels precise but not robotic. eff_skill=20 → 0
        # deviation. Pass and Shoot use their specialised effective skill;
        # fall back is identical to the prior behaviour.
        pass_spread = max(0.0, 1.0 - pass_eff_skill / 20.0) ** 0.7
        shot_spread = max(0.0, 1.0 - shot_eff_skill / 20.0) ** 0.7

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
            ball_speed = action.power * BALL_SPEED_PER_POWER
            landing_pos = (pos[0] + math.cos(heading) * reach, pos[1] + math.sin(heading) * reach)
            self._release_ball(passer, snap, landing_pos,
                               (math.cos(heading) * ball_speed, math.sin(heading) * ball_speed))
            record = {"action": "Clear", "result": "ok", "landing_pos": landing_pos}
            if self._physics_3d():
                launch = self.physics.clear_velocity(heading, reach, action.power)
                self.physics.launch(current_carrier, launch, tick)
                self._kick_off_ground(record, launch)
            return {current_carrier: record}

        if isinstance(action, Pass):
            # ADR-0018 F1: continuous deviation. magnitude in [0, max] modulated
            # by effective passing skill; direction uniform on the circle.
            dev_mag_draw = hash_01(seed, tick, current_carrier, "pass_dev_mag")
            dev_ang_draw = hash_01(seed, tick, current_carrier, "pass_dev_angle")
            mag = pass_spread * self._pass_max_deviation() * dev_mag_draw
            if self._physics_3d():
                mag *= self._pass_error_scale(passer, snap, action.target_pos)
                px, py = passer["position"]
                heading = math.atan2(action.target_pos[1] - py, action.target_pos[0] - px)
                mag *= self.physics.kick_error(current_carrier, heading, pass_eff_skill)
            ang = dev_ang_draw * 2 * math.pi
            landing_pos = (
                action.target_pos[0] + math.cos(ang) * mag,
                action.target_pos[1] + math.sin(ang) * mag,
            )

            if self._physics_3d():
                loft = (action.loft if action.loft is not None
                        else self.physics.choose_loft(passer, snap, action.target_pos))
                landing_pos, receiver = self.physics.lead_receiver(
                    passer, snap, action.target_pos, landing_pos, action.power, loft)

            # F3 — ball velocity (toward landing_pos, at power-derived speed)
            passer_pos = (passer["position"][0], passer["position"][1])
            delta = (landing_pos[0] - passer_pos[0], landing_pos[1] - passer_pos[1])
            dist = math.sqrt(delta[0]**2 + delta[1]**2)

            if dist < 1e-6:
                # EC-ARE-05 — default direction toward opponent goal
                opp_goal_x = snap["field"]["team_b_goal_x"] if passer["team"] == "team_a" else snap["field"]["team_a_goal_x"]
                delta = (opp_goal_x - passer_pos[0], 0.0)
                dist = abs(opp_goal_x - passer_pos[0]) or 1.0

            unit_dir = (delta[0]/dist, delta[1]/dist)
            ball_speed = action.power * BALL_SPEED_PER_POWER
            ball_velocity = (unit_dir[0] * ball_speed, unit_dir[1] * ball_speed)

            throw_or_kick = None
            if self._physics_3d():
                # Before _release_ball: it forgets that this is a restart.
                throw_or_kick = self.physics.pass_velocity(
                    passer, landing_pos, action.power, loft)
            self._release_ball(passer, snap, landing_pos, ball_velocity)

            # Per ADR-0018: drop the binary "inaccurate" label. Always "ok".
            # The landing_pos vs target_pos delta in the event log shows
            # how off the pass was.
            record = {"action": "Pass", "result": "ok", "landing_pos": landing_pos}
            if throw_or_kick is not None:
                self.physics.launch(current_carrier, {**throw_or_kick, "receiver": receiver}, tick)
                self._kick_off_ground(record, throw_or_kick)
                if receiver is not None:
                    record["receiver"] = receiver
            return {current_carrier: record}

        else:  # Shoot
            # ADR-0018: base direction toward goal MOUTH CENTER (not just
            # ±x-axis as before). Strategy can offset via action.angle (still
            # in degrees, still relative to base). Skill adds random spread.
            opp_goal_x = snap["field"]["team_b_goal_x"] if passer["team"] == "team_a" else snap["field"]["team_a_goal_x"]
            goal_top = snap["field"].get("goal_top", 35.0)
            goal_bottom = snap["field"].get("goal_bottom", 25.0)
            goal_center_y = (goal_top + goal_bottom) / 2.0
            passer_pos = (passer["position"][0], passer["position"][1])

            base_angle = math.atan2(goal_center_y - passer_pos[1], opp_goal_x - passer_pos[0])
            strategy_intent = math.radians(action.angle)  # contract: degrees relative to base

            # Skill-based symmetric angular spread driven by effective
            # shooting skill (added 2026-04-23). eff_skill=20 → no spread.
            shot_dev_draw = hash_01(seed, tick, current_carrier, "shot_dev_angle")
            if self._physics_3d():
                # A shot is hit through the run more often than a pass, so it suffers less.
                rush = self.physics.kick_error(current_carrier, base_angle + strategy_intent, shot_eff_skill)
                shot_spread *= 1.0 + 0.5 * (rush - 1.0)
            angular_spread = shot_spread * self._shot_max_angle()
            skill_deviation = (shot_dev_draw - 0.5) * 2.0 * angular_spread

            final_angle = base_angle + strategy_intent + skill_deviation
            ball_speed = action.power * BALL_SPEED_PER_POWER
            ball_velocity = (math.cos(final_angle) * ball_speed, math.sin(final_angle) * ball_speed)

            self.gsm.update_ball_velocity(ball_velocity)
            self.gsm.set_pass_landing_zone(None)
            self.gsm.transfer_possession(current_carrier, None)
            self._ball_just_passed = True
            self._last_touching_team = passer["team"]
            self._last_ball_action_pid = current_carrier

            # Issue #38 (Law 13): the kick puts the ball in play.
            if self._pending_kick is not None and current_carrier == self._pending_kick[0]:
                self._pending_kick = None

            # Issue #31: a shot is a fresh touch — void any pending offside
            # flags (v1 judges offside only at Pass moments) and consume any
            # restart-kick exemption.
            self._offside_pids_at_pass.clear()
            self._restart_kick_pid = None

            # Issue #30: chance quality for the event log and match reports.
            shot_distance = math.hypot(opp_goal_x - passer_pos[0], goal_center_y - passer_pos[1])
            to_top = math.atan2(goal_top - passer_pos[1], abs(opp_goal_x - passer_pos[0]))
            to_bottom = math.atan2(goal_bottom - passer_pos[1], abs(opp_goal_x - passer_pos[0]))
            self._last_shot_distance = shot_distance
            record = {
                "action": "Shoot", "result": "ok",
                "shot_distance": round(shot_distance, 2),
                "xg": round(expected_goals(shot_distance, abs(to_top - to_bottom)), 3),
            }
            if self._penalty is not None and self._penalty["taker"] == current_carrier:
                launch = self.physics.penalty_velocity(passer, self._penalty, tick)
                self.physics.launch(current_carrier, launch, tick)
                self._kick_off_ground(record, launch)
                record["penalty_kick"] = True
                record["xg"] = set_pieces.PENALTY_XG
                self._penalty = None
            elif self._physics_3d():
                launch = self.physics.shot_velocity(passer, final_angle, action, shot_spread, tick)
                self.physics.launch(current_carrier, launch, tick)
                self._kick_off_ground(record, launch)
            return {current_carrier: record}

    def _release_ball(self, passer: dict, snap: dict, landing_pos: tuple[float, float],
                      velocity: tuple[float, float]) -> None:
        """Shared bookkeeping for a played (not shot) ball: Pass and Clear."""
        pid = passer["player_id"]
        self.gsm.update_ball_velocity(velocity)
        self.gsm.set_pass_landing_zone(landing_pos)
        self.gsm.transfer_possession(pid, None)
        self._ball_just_passed = True
        self._last_touching_team = passer["team"]
        self._last_ball_action_pid = pid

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
        from src.foundation.action import Tackle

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

        self._foul_beaten_defenders(snap, tick, tackle_records)

        for tackler_id, action in tacklers:
            target_id = action.target_player_id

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

            # Calculate distance
            dist = ((tackler_pos[0] - target_pos[0])**2 + (tackler_pos[1] - target_pos[1])**2) ** 0.5

            if dist > TACKLE_RANGE:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "out_of_range"}
                continue

            # Re-read carrier_id (may have changed in Phase 4 dribble or Phase 5 pass)
            current_carrier = self.gsm.state.ball["carrier_id"]

            if current_carrier != target_id:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_carrier_changed"}
                continue

            # Issue #38 (Law 13): the ball is not in play while a free kick
            # is pending — the taker cannot be tackled.
            if self._pending_kick is not None and target_id == self._pending_kick[0]:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_restart_pending"}
                continue

            # Settled-possession grace (added 2026-04-23). If the carrier
            # just touched the ball within the grace window, they get a
            # moment to act before opponents can challenge. Mimics the
            # real-soccer pattern of "give the carrier time to settle"
            # and reduces the ping-pong possession churn observed in the
            # 10-round iteration.
            grace = self._tackle_settle_grace()
            if grace > 0:
                last_action_tick = self.gsm.get_last_action_tick(target_id)
                if isinstance(last_action_tick, int) and tick - last_action_tick < grace:
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_settled"}
                    continue

            # Issue #38 (IFAB Law 12): foul check. An aggressive challenge
            # may be a foul instead of a clean contest — the foul preempts
            # the tackle outcome entirely. Probability scales linearly with
            # the tackler's `offensive` rating (neutral at 10).
            if self._fouls_enabled():
                foul_prob = self._foul_probability(
                    self._tackle_foul_base(), tackler_id, players_by_id[tackler_id]["team"], target_pos, snap)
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

            tackler_strength = tackler_state["strength"]
            target_strength = self._ball_security(target_state)
            if self._physics_3d():
                target_strength *= self.physics.running_control(target_id, target)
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

            # Per ADR-0018 (2026-04-22): 3-outcome resolution.
            # Base contest: the tackler's strength against the carrier's hold
            # on the ball (issue #135).
            # Of that "win zone", `tackle_clean_share` is a clean take; the rest
            # is a deflection (ball squirts loose). Even on a "lose", a
            # `tackle_blocked_floor` chance of deflection accounts for physical
            # contact dislodging the ball without giving it cleanly.
            prob = self._duel(tackler_strength, target_strength)
            clean_share = self._tackle_clean_share()
            blocked_floor = self._tackle_blocked_floor()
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
                    # Track for OOB attribution (FIFA Laws 15-17 restarts).
                    self._last_touching_team = tackler["team"]
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "controlled"}
                else:
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_carrier_changed"}
            elif draw < controlled_prob + blocked_prob:
                # BLOCKED: ball squirts loose with random velocity. Skip if
                # the target no longer has the ball.
                if self.gsm.state.ball["carrier_id"] == target_id:
                    self.gsm.transfer_possession(target_id, None)
                    speed_min = self._tackle_block_speed_min()
                    speed_max = self._tackle_block_speed_max()
                    speed_draw = hash_01(self.gsm.seed, tick, tackler_id, "tackle_block_speed")
                    angle_draw = hash_01(self.gsm.seed, tick, tackler_id, "tackle_block_angle")
                    speed = speed_min + speed_draw * (speed_max - speed_min)
                    angle = angle_draw * 2.0 * 3.14159265358979
                    import math as _m
                    if self._physics_3d():
                        angle = self.physics.deflection(target_pos, angle, tackler_id, tick)
                    self.gsm.update_ball_velocity((_m.cos(angle) * speed, _m.sin(angle) * speed))
                    # Loose ball — clear any pending pass landing zone so BPS
                    # doesn't snap to it on the next tick.
                    self.gsm.set_pass_landing_zone(None)
                    # Tackler deflected the ball — they're the last toucher
                    # for OOB-restart attribution.
                    self._last_touching_team = tackler["team"]
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "blocked"}
                else:
                    tackle_records[tackler_id] = {"action": "Tackle", "result": "no_op_carrier_changed"}
            else:
                tackle_records[tackler_id] = {"action": "Tackle", "result": "failed"}

        return tackle_records

    def _foul_probability(self, base: float, pid: str, team: str, spot: tuple[float, float], snap: dict) -> float:
        """Chance that this player's challenge is a foul: his own aggression
        counts, and everybody is more careful in his own penalty area."""
        offensive = self.gsm.build_player_state(pid).get("offensive", 10)
        if not isinstance(offensive, int):
            offensive = 10  # mock GSM in legacy tests
        probability = base * (offensive / 10.0) * min(1.0, self._match_scale()) ** FOULS_BY_LENGTH
        if self._is_in_penalty_area(spot, team, snap):
            probability *= self._sim_float("foul_box_caution", 0.25)
        return probability

    def _foul_beaten_defenders(self, snap: dict, tick: int, records: dict) -> None:
        """A defender who has just been dribbled past sometimes brings the man down."""
        if not self._fouls_enabled() or not self._physics_3d():
            return
        base = self._sim_float("beaten_foul_base", 0.32)
        teams = {p["player_id"]: p["team"] for p in snap["players"].values()}
        for carrier, record in self._dribble_records.items():
            if record.get("dribble_result") != "success" or self._pending_kick is not None:
                continue
            defender = record["dribble_target"]
            if self.gsm.state.ball["carrier_id"] != carrier:
                continue
            chance = self._foul_probability(base, defender, teams[defender], self.move_results[carrier][0], snap)
            if hash_01(self.gsm.seed, tick, defender, "foul_beaten") < chance:
                self._resolve_foul(defender, carrier, snap, tick, records)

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

        # Restart: penalty (Law 14) vs direct free kick (Law 13).
        if self._is_in_penalty_area(foul_spot, fouling_team, snap):
            self._resolve_penalty_kick(fouling_team, fouled_team, foul_spot,
                                       tackler_id, snap, tick, tackle_records,
                                       card=card, sent_off=sent_off)
        else:
            self._apply_foul_free_kick(fouling_team, fouled_team, foul_spot,
                                       tackler_id, snap, tick, tackle_records,
                                       card=card, sent_off=sent_off)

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
                              card=None, sent_off=False) -> None:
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

        self.gsm.update_ball_position(restart_spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self.gsm.set_pass_landing_zone(None)
        self._last_ball_action_pid = None

        kicker_id = self._select_restarter(fouled_team, restart_spot,
                                           exclude_role="GK")
        radius = self._free_kick_exclusion_radius()
        wait = 0
        if self._live_set_pieces():
            wait = set_pieces.QUICK_FREE_KICK_TICKS
            goal_x = field[f"{fouling_team}_goal_x"]
            goal_y = (field["goal_top"] + field["goal_bottom"]) / 2.0
            if math.dist(restart_spot, (goal_x, goal_y)) <= set_pieces.SET_PIECE_RANGE:
                wait = set_pieces.SET_PIECE_TICKS
                players = self._available_players()
                kicker_id = set_pieces.specialist(players, fouled_team, restart_spot) or kicker_id
                self._wall = set_pieces.build_wall(players, fouling_team, set_pieces.wall_spots(
                    restart_spot, goal_x, goal_y, (field["goal_top"] - field["goal_bottom"]) / 2.0, fw, fh))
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

    def _live_set_pieces(self) -> bool:
        """Free kicks and penalties are played out rather than resolved at once."""
        return self._physics_3d() and self._sim_flag("restart_walk_in_enabled")

    def _available_players(self) -> dict[str, dict]:
        return {pid: p for pid, p in self.gsm.state.players.items() if _player_available(p)}

    def _resolve_penalty_kick(self, fouling_team, fouled_team, foul_spot,
                              offender_id, snap, tick, records, *,
                              card=None, sent_off=False) -> None:
        """Issue #38 — IFAB Law 14: penalty kick, resolved instantly.

        Taker = the fouled team's on-field player with the highest `penalty`
        rating (lowest pid tie-break). Conversion is a duel of attributes:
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
            rating = p.get("penalty", p.get("shooting", p.get("skill", 10)))
            if not isinstance(rating, (int, float)):
                rating = 10
            candidates.append((-rating, pid))
        if not candidates:
            return  # degenerate fixture — no one to take the kick
        candidates.sort()
        taker_id = candidates[0][1]
        taker_penalty = -candidates[0][0]

        # Stage the kick: ball at the mark, and the taker too unless he walks up.
        if not self._live_set_pieces():
            self.gsm.apply_move(taker_id, mark)
        self.gsm.update_ball_position(mark)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self.gsm.set_pass_landing_zone(None)
        self._last_ball_action_pid = None

        # The defending keeper contests the kick: their `save` rating shifts
        # conversion, centered on save=10 (average keeper = no shift). A
        # sent-off keeper leaves the goal open — automatic conversion.
        gk_id = None
        gk_save = 10
        for pid in sorted(players):
            p = players[pid]
            if (isinstance(p, dict) and p.get("team") == fouling_team
                    and p.get("role") == "GK"
                    and not p.get("sent_off", False)):
                gk_id = pid
                rating = p.get("save", 10)
                if isinstance(rating, (int, float)):
                    gk_save = rating
                break

        live = self._live_set_pieces()
        p_goal = max(0.0, min(1.0, self._penalty_goal_base()
                     + self._penalty_goal_per_point() * taker_penalty
                     - self._penalty_save_per_point() * (gk_save - 10)))
        if gk_id is None:
            p_goal = 1.0  # Law 14 with no keeper: nothing to beat
        if live:
            self._penalty = {"taker": taker_id, "keeper": gk_id, "goal_x": goal_x,
                             "mark": mark, "chance": p_goal}
            self._begin_restart(taker_id, mark, fouled_team, tick, wait=set_pieces.PENALTY_TICKS)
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

        Phase 7: Execute BPS advance_ball with ARE-supplied pre-exclusion set
        (cooldown-active players), apply offside offences (issue #31), then
        handle goal scoring attempts per ARE GDD Rule 14a.

        Per ADR-0015 amendment (2026-04-22) and ADR-0016: pre-exclusion in
        BPS is the ONLY pickup filter — there is no post-BPS reversal of
        contested pickups. The previous post-filter approach snapped the
        ball to the rejected winner's position and pinned it there, creating
        an infinite "rejected pickup" loop (visible in playtest_003).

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
            # Carried ball — snap ball position to carrier so it follows them
            # as they move. (BPS's own carrier-handling does this, but we
            # short-circuit BPS here to avoid running the pickup contest on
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
            if carrier_pos is None:
                snap_carrier = snap.get("players", {}).get(live_carrier_id, {})
                carrier_pos = snap_carrier.get("position") if isinstance(snap_carrier, dict) else None
            if isinstance(carrier_pos, tuple) and len(carrier_pos) == 2:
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
        # NOTE: previously had `if velocity == (0,0): return {},{}` here.
        # Removed 2026-04-22 — that guard prevented the pickup contest from
        # ever running for a stationary loose ball. BPS still has its own
        # contest logic; it should run every tick when there's no carrier.
        if self._ball_just_passed:
            return {}, {}
        if "field" not in snap:
            return {}, {}

        # Get current game state for BPS (includes private _pass_landing_zone)
        game_state_dict = self._build_bps_game_state(snap)

        # Build pickup exclusion set (ADR-0015 amendment):
        # cooldown-active players only. The old "Rule 16" offside-FWD
        # exclusion was dead code (unreachable behind _ball_just_passed)
        # and is superseded by real IFAB Law 11 offside (issue #31), which
        # penalises on control instead of pre-excluding from pickup.
        excluded_pids: set[str] = set()
        if self._action_cooldown() > 0:
            for pid in snap.get("players", {}):
                if self._is_on_cooldown(pid, tick):
                    excluded_pids.add(pid)

        if self._physics_3d():
            return self._resolve_loose_ball_3d(snap, tick, excluded_pids)

        # Call BPS advance_ball (handles motion + ball control contest +
        # shot deflection). Use injected self.bps (MagicMock-friendly in
        # tests; real BPS in production). All optional kwargs flow as
        # kwargs so legacy mock-based tests with positional-only args
        # still work — Mock just records them.
        bps_kwargs = {
            "deflect_min_speed": self._sim_float("shot_deflection_min_speed", 2.0),
            "deflect_speed_factor_min": self._sim_float("shot_deflection_speed_factor_min", 0.3),
            "deflect_speed_factor_max": self._sim_float("shot_deflection_speed_factor_max", 0.5),
            "range_gk": self._sim_float("ball_control_range_gk", 1.5),
            "range_outfield": self._sim_float("ball_control_range_outfield", 1.0),
        }
        if excluded_pids:
            bps_kwargs["excluded_pids"] = excluded_pids
        ball_result = self.bps.advance_ball(
            game_state_dict,
            self.gsm.seed,
            tick,
            snap["field"]["width"],
            snap["field"]["height"],
            **bps_kwargs,
        )

        # Commit motion results to GSM
        self.gsm.update_ball_position(ball_result["new_position"])
        self.gsm.update_ball_velocity(ball_result["new_velocity"])

        ball_physics_records: dict[str, dict] = {}
        goal_records: dict[str, dict] = {}

        # If a defender deflected the ball (shot block), record the touch
        # for OOB attribution and emit an event-log row. Added 2026-04-23:
        # this is the new mechanism that produces corners (defender
        # deflects shot wide of own end line → ball goes over their end
        # line → corner to attacking team).
        #
        # Important: trigger the cooldown for the deflector so they can't
        # immediately re-pickup their own deflection on the very next
        # tick. Without this, deflections bounce 1u and get picked back
        # up — never reaching the end line.
        deflector = ball_result.get("deflected_by")
        if deflector is not None:
            deflector_state = (self.gsm.state.players.get(deflector, {})
                               if isinstance(self.gsm.state.players, dict)
                               else {})
            deflector_team = deflector_state.get("team")
            if deflector_team:
                self._last_touching_team = deflector_team
            self.gsm.record_action_cooldown(deflector, tick)
            # Issue #31: a deflection is a touch — pending offside flags
            # clear (v1 skips Law 11's "gaining an advantage" branch).
            self._offside_pids_at_pass.clear()
            ball_physics_records[deflector] = {
                "shot_deflection": True,
                "deflected_from": self._last_ball_action_pid,
            }

        # Per ADR-0016: goal-line crossing has PRECEDENCE over OOB. A ball
        # crossing the goal line within the goal mouth is BOTH out-of-bounds
        # AND a goal — but it must be handled by the goal logic, not the
        # generic OOB early-return. Capture the shooter from
        # self._last_ball_action_pid BEFORE the goal logic clears it.
        if self._is_goal_line_crossed(ball_result["new_position"], snap):
            self._offside_pids_at_pass.clear()  # issue #31: play ends here
            shooter_id = self._last_ball_action_pid  # may be None for non-shot scenarios
            defending_team = self._get_defending_team(ball_result["new_position"], snap)
            goalkeeper_id = self._find_goalkeeper(defending_team, snap)

            if goalkeeper_id is not None:
                # Physics stops the ball when it steps beyond the pitch boundary.
                # The keeper faces the velocity that carried it across the line.
                save_velocity = (
                    snap["ball"]["velocity"] if ball_result["out_of_bounds"]
                    else ball_result["new_velocity"]
                )
                save_outcome, reason = self._attempt_goalkeeper_save(
                    goalkeeper_id, ball_result["new_position"], save_velocity,
                    snap, tick, shot_distance=self._last_shot_distance,
                )

                if save_outcome == "caught":
                    # Clean catch — stop ball, give possession to GK.
                    self.gsm.update_ball_velocity((0.0, 0.0))
                    self.gsm.transfer_possession(None, goalkeeper_id)
                    self._snap_ball_to_carrier(goalkeeper_id)
                    self._last_ball_action_pid = None
                    self._last_touching_team = defending_team
                    goal_records[goalkeeper_id] = {
                        "goalkeeper_save": "success",
                        "reason": reason,
                        "saved_from": shooter_id,  # ADR-0016 attribution
                    }
                elif save_outcome == "blocked":
                    # ADR-0018 (revised 2026-04-23, fix-pass 2026-04-23):
                    # parries split into TWO outcomes — push wide (corner)
                    # or rebound back into the box. Two bugs fixed in this
                    # revision:
                    #   1. incoming_speed used `ball_result.new_velocity`,
                    #      which is (0,0) when BPS clamped the ball OOB at
                    #      the goal line. Result: parried ball had zero
                    #      velocity → stuck at the post forever.
                    #   2. Old code only ever pushed perpendicular, so the
                    #      ball never crossed the END line — corners
                    #      stayed at 0 across all 11v11 rounds.
                    # Now we use the pre-BPS velocity from the snap, and
                    # roll for "push wide → corner" vs "rebound in box",
                    # weighted by how close the shot was to a post.
                    import math as _m
                    field_w = snap["field"]["width"]
                    field_h = snap["field"]["height"]
                    team_goal_x = snap["field"][f"{defending_team}_goal_x"]
                    away_x_sign = 1.0 if team_goal_x < field_w / 2.0 else -1.0
                    goal_top = snap["field"]["goal_top"]
                    goal_bottom = snap["field"]["goal_bottom"]
                    goal_center_y = (goal_top + goal_bottom) / 2.0
                    goal_half_h = max(1e-6, (goal_top - goal_bottom) / 2.0)
                    ball_y = ball_result["new_position"][1]
                    # post_proximity: 0 at goal center, 1 at post.
                    post_proximity = min(1.0, abs(ball_y - goal_center_y) / goal_half_h)

                    # Push-wide chance scales with post proximity. Central
                    # shots are usually punched back into play; shots near
                    # a post are usually tipped around it for a corner.
                    # Lowered from 0.45 + 0.45p in issue #30: corners were
                    # outnumbering throw-ins four to one.
                    push_wide_prob = 0.25 + 0.35 * post_proximity
                    oob_draw = hash_01(self.gsm.seed, tick, goalkeeper_id, "save_block_oob")
                    push_wide = oob_draw < push_wide_prob

                    if push_wide:
                        # Tip-around-post → corner. Place ball just past
                        # the end line, just outside the nearer post.
                        # _last_touching_team = defending_team makes the
                        # OOB restart award the corner to the attackers.
                        side_sign = 1.0 if ball_y >= goal_center_y else -1.0
                        post_y = goal_center_y + side_sign * goal_half_h
                        oob_y = post_y + side_sign * 0.5  # 0.5u outside post
                        oob_y = max(0.0, min(field_h, oob_y))
                        oob_x = 0.0 if team_goal_x <= 0.001 else field_w
                        oob_pos = (oob_x, oob_y)
                        self.gsm.update_ball_position(oob_pos)
                        self.gsm.update_ball_velocity((0.0, 0.0))
                        self.gsm.set_pass_landing_zone(None)
                        self._last_touching_team = defending_team
                        # Clear shooter attribution — parry-to-corner is a
                        # finished play; no rebound goal possible.
                        self._last_ball_action_pid = None
                        self._apply_oob_restart(oob_pos, snap, ball_physics_records, tick=tick)
                        goal_records[goalkeeper_id] = {
                            "goalkeeper_save": "blocked",
                            "reason": reason,
                            "saved_from": shooter_id,
                            "push_wide": True,
                        }
                    else:
                        # Rebound into the box. Use the PRE-BPS velocity
                        # (snap) for incoming_speed because BPS may have
                        # zeroed new_velocity when clamping OOB.
                        pre_vel = snap.get("ball", {}).get("velocity", (0.0, 0.0))
                        incoming_speed = (pre_vel[0] ** 2 + pre_vel[1] ** 2) ** 0.5
                        # Floor: ensure the rebound actually moves even on
                        # degenerate inputs (e.g. low-speed lob saves).
                        new_speed = max(2.0, incoming_speed * self._gk_block_speed_factor())
                        # Direction: REVERSE incoming (back toward midfield)
                        # with ±60° spread. Real GK punches send the ball
                        # back the way it came, not perpendicular.
                        incoming_angle = _m.atan2(pre_vel[1], pre_vel[0])
                        # Reverse = +π (180° flip).
                        reverse_angle = incoming_angle + _m.pi
                        cone_draw = hash_01(self.gsm.seed, tick, goalkeeper_id, "save_block_angle")
                        REBOUND_CONE_HALF = _m.pi / 3.0  # ±60°
                        angle = reverse_angle + (cone_draw - 0.5) * 2.0 * REBOUND_CONE_HALF
                        self.gsm.update_ball_velocity((_m.cos(angle) * new_speed,
                                                        _m.sin(angle) * new_speed))
                        # Nudge position back into the box along away axis,
                        # 3.0u so the rebound has room to fly clear before
                        # any goal-line re-check fires.
                        deflected_pos = (ball_result["new_position"][0] + away_x_sign * 3.0,
                                         ball_result["new_position"][1])
                        deflected_pos = (max(0.0, min(field_w, deflected_pos[0])),
                                         deflected_pos[1])
                        self.gsm.update_ball_position(deflected_pos)
                        self.gsm.set_pass_landing_zone(None)
                        # _last_ball_action_pid preserved → rebound goal still
                        # attributes to the original shooter.
                        self._last_touching_team = defending_team
                        goal_records[goalkeeper_id] = {
                            "goalkeeper_save": "blocked",
                            "reason": reason,
                            "saved_from": shooter_id,
                            "push_wide": False,
                        }
                else:  # "missed"
                    # Save failed — goal scored. Stop ball at goal line and
                    # actually increment the score (ADR-0016 closes the
                    # _record_goal stub).
                    self.gsm.update_ball_velocity((0.0, 0.0))
                    self.gsm.set_pass_landing_zone(None)
                    self._record_goal(defending_team, snap)
                    self._last_ball_action_pid = None
                    goal_records[goalkeeper_id] = {
                        "goalkeeper_save": "failed",
                        "reason": reason,
                        "goal_scored": self._get_attacking_team(defending_team),
                        "scored_by": shooter_id,  # ADR-0016 attribution
                    }
            else:
                # No goalkeeper — automatic goal
                self.gsm.update_ball_velocity((0.0, 0.0))
                self.gsm.set_pass_landing_zone(None)
                self._record_goal(defending_team, snap)
                self._last_ball_action_pid = None
                goal_records["system"] = {
                    "goal_scored": self._get_attacking_team(defending_team),
                    "scored_by": shooter_id,  # ADR-0016 attribution
                    "reason": "no_goalkeeper"
                }

            return ball_physics_records, goal_records

        # Handle out of bounds — FIFA Laws 15 (throw-in), 16 (goal kick),
        # 17 (corner kick). Only reached if NOT a goal-line crossing.
        # Implemented 2026-04-23 (was: ball just stopped at the boundary
        # and the nearest player picked it up, which gave no team a
        # restart advantage and looked nothing like real soccer).
        if ball_result["out_of_bounds"]:
            self.gsm.set_pass_landing_zone(None)
            self._apply_oob_restart(ball_result["new_position"], snap, ball_physics_records, tick=tick)
            return ball_physics_records, goal_records

        # Handle ball pickup. Cooldown filtering is done upstream via
        # excluded_pids — anything BPS returns here is a valid pickup.
        self._commit_pickup(ball_result.get("controlled_by"), snap, tick, ball_physics_records)

        # (Goal-line check moved to the top of the function per ADR-0016.)
        return ball_physics_records, goal_records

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
            self.gsm.transfer_possession(None, pickup_player_id)
            # Per ADR-0015 amendment (2026-04-22): a successful pickup
            # triggers the unified action cooldown — the player must
            # "settle" before passing/shooting/tackling again.
            self.gsm.record_action_cooldown(pickup_player_id, tick,
                                            int(self._sim_float("pickup_cooldown_ticks", 4)))
            # BPS computed `new_position` from the snapshot's stale carrier
            # position (Phase 1, before Phase 4 movement). Re-snap to the
            # picker's LIVE position so the ball lands at their feet, not
            # 0.7-1.0u behind. Surfaced 2026-04-22 in playtest_009.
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

    def _resolve_loose_ball_3d(self, snap: dict, tick: int,
                               excluded: set[str]) -> tuple[dict[str, dict], dict[str, dict]]:
        """Issue #129: fly the ball for one tick and apply what happened to it."""
        records: dict[str, dict] = {}
        goals: dict[str, dict] = {}
        shooter = self._last_ball_action_pid
        # A pass or clearance on its way into the goal is no shot when the keeper stops it.
        shot = self._last_shot_distance is not None
        outcome = self.physics.advance_ball(snap, tick, excluded)
        event, by = outcome["event"], outcome.get("by")

        if outcome.get("frame_hit"):
            records["system"] = {"goal_frame": outcome["frame_hit"], "shot_by": shooter}

        if event in ("controlled", "header") and by in self._offside_pids_at_pass:
            self._commit_pickup(by, snap, tick, records)
        elif event == "controlled":
            self._commit_pickup(by, snap, tick, records)
        elif event == "header":
            records[by] = self._commit_header(by, outcome, snap, tick)
        elif event == "deflected":
            self._last_touching_team = snap["players"][by]["team"]
            self.gsm.record_action_cooldown(by, tick)
            self._offside_pids_at_pass.clear()
            records[by] = {"shot_deflection": True, "deflected_from": shooter,
                           "deflected_kick": outcome["kick"]}
        elif event == "caught":
            self.gsm.update_ball_velocity((0.0, 0.0))
            self.gsm.set_pass_landing_zone(None)
            self.gsm.transfer_possession(None, by)
            self._snap_ball_to_carrier(by)
            self._offside_pids_at_pass.clear()
            self._last_ball_action_pid = None
            self._last_touching_team = snap["players"][by]["team"]
            if shot:
                goals[by] = {"goalkeeper_save": "success", "reason": "skill_sufficient",
                             "saved_from": shooter}
            else:
                records[by] = {"ball_pickup": "success", "reason": "claimed"}
        elif event == "parried":
            self.gsm.set_pass_landing_zone(None)
            self._offside_pids_at_pass.clear()
            self._last_touching_team = snap["players"][by]["team"]
            self.gsm.record_action_cooldown(by, tick)
            if shot:
                goals[by] = {"goalkeeper_save": "blocked", "reason": "parried",
                             "saved_from": shooter, "push_wide": outcome["push_wide"]}
            else:
                records[by] = {"shot_deflection": True, "deflected_from": shooter,
                               "deflected_kick": "Pass"}
        elif event == "goal":
            self._offside_pids_at_pass.clear()
            defending = self._get_defending_team(outcome["position"], snap)
            keeper = self._find_goalkeeper(defending, snap)
            self.gsm.update_ball_velocity((0.0, 0.0), height=outcome["height"])
            self.gsm.set_pass_landing_zone(None)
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
            self.gsm.set_pass_landing_zone(None)
            hit = records.get("system", {})
            self._apply_oob_restart(outcome["position"], snap, records, tick=tick)
            records.setdefault("system", {}).update(hit)
            if event == "over_bar":
                records["system"]["over_bar"] = True
        return records, goals

    def _commit_header(self, pid: str, outcome: dict, snap: dict, tick: int) -> dict:
        """Bookkeeping for a header: it counts as a shot, clearance or pass."""
        player = snap["players"][pid]
        self._last_touching_team = player["team"]
        self._last_ball_action_pid = pid
        self._last_shot_distance = None
        self.gsm.record_action_cooldown(pid, tick)
        self.gsm.set_pass_landing_zone(outcome.get("target"))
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

    def _check_stalemate(self, tick: int) -> None:
        """Bugfix #22 — break a frozen match.

        Tracks how long the carried ball has stayed within _STUCK_RADIUS of
        an anchor point. Once it has been effectively motionless for
        _STUCK_MAX_TICKS consecutive ticks, force a turnover to the nearest
        opponent so play resumes (e.g. a ball pinned at a boundary that the
        defending side never pressures).

        Resets whenever the ball is loose (no carrier) or makes net progress.
        Defensive against mock GSMs whose state isn't a real dict.
        """
        ball = getattr(self.gsm.state, "ball", None)
        if not isinstance(ball, dict):
            return
        pos = ball.get("position")
        carrier_id = ball.get("carrier_id")
        if (carrier_id is None
                or not isinstance(pos, (tuple, list)) or len(pos) != 2):
            # Loose ball (or unreadable) — no stalemate to track.
            self._stuck_ticks = 0
            self._stuck_anchor_pos = None
            return

        anchor = self._stuck_anchor_pos
        if anchor is not None and (
            (pos[0] - anchor[0]) ** 2 + (pos[1] - anchor[1]) ** 2
            <= self._STUCK_RADIUS ** 2
        ):
            self._stuck_ticks += 1
        else:
            # Net progress (or first observation) — re-anchor and count this
            # tick as the first in the new window.
            self._stuck_anchor_pos = (float(pos[0]), float(pos[1]))
            self._stuck_ticks = 1

        if self._stuck_ticks >= self._STUCK_MAX_TICKS:
            self._force_turnover(carrier_id, (float(pos[0]), float(pos[1])))
            self._stuck_ticks = 0
            self._stuck_anchor_pos = None

    def _force_turnover(self, carrier_id: str, pos: tuple[float, float]) -> None:
        """Hand the ball to the nearest opponent of the stuck carrier."""
        players = getattr(self.gsm.state, "players", None)
        if not isinstance(players, dict):
            return
        carrier = players.get(carrier_id, {})
        carrier_team = carrier.get("team") if isinstance(carrier, dict) else None

        best_pid = None
        best_dist = None
        for pid, p in players.items():
            if not _player_available(p) or p.get("team") == carrier_team:
                continue
            ppos = p.get("position")
            if not isinstance(ppos, (tuple, list)) or len(ppos) != 2:
                continue
            d = (ppos[0] - pos[0]) ** 2 + (ppos[1] - pos[1]) ** 2
            if best_dist is None or d < best_dist:
                best_dist = d
                best_pid = pid
        if best_pid is None:
            return

        logger.info(
            "stalemate breaker: ball static at %s under %s for %d ticks — "
            "turning over to nearest opponent %s",
            pos, carrier_id, self._STUCK_MAX_TICKS, best_pid,
        )
        self.gsm.transfer_possession(carrier_id, best_pid)
        self._snap_ball_to_carrier(best_pid)
        self.gsm.update_ball_velocity((0.0, 0.0))
        opponent = players.get(best_pid, {})
        if isinstance(opponent, dict):
            self._last_touching_team = opponent.get("team")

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
            restart_y = 0.5 if by <= 0.001 else fh - 0.5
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
            kicker_id, restart_spot, receiving_team, tick, offside_exempt=True,
            exclusion_radius={"corner_kick": CORNER_EXCLUSION_RADIUS,
                              "throw_in": THROW_IN_EXCLUSION_RADIUS}.get(restart_type, 0.0),
            wait=self._dead_ball_wait(restart_type) if self._physics_3d() else 0,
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
        """Pick the team player nearest to `spot` to take a restart.

        - `prefer_role`: if any team player matches this role, choose the
          nearest of those (used for goal kicks → prefer GK).
        - `exclude_role`: skip players with this role (used for throw-ins
          and corners → exclude GK).
        - Falls back to "any team member nearest" if filters leave nobody.
        """
        if not isinstance(self.gsm.state.players, dict):
            return None
        candidates = []
        for pid, p in self.gsm.state.players.items():
            if p.get("team") != team or not _player_available(p) or pid == exclude_pid:
                continue
            role = p.get("role")
            if exclude_role is not None and role == exclude_role:
                continue
            ppos = p.get("position", (0.0, 0.0))
            d = ((ppos[0] - spot[0]) ** 2 + (ppos[1] - spot[1]) ** 2) ** 0.5
            preferred = (prefer_role is not None and role == prefer_role)
            # Sort key: preferred role first, then nearest, then pid for stability.
            candidates.append(((0 if preferred else 1), d, pid))
        if not candidates:
            # Fallback: include excluded role too.
            for pid, p in self.gsm.state.players.items():
                if p.get("team") != team or not _player_available(p):
                    continue
                ppos = p.get("position", (0.0, 0.0))
                d = ((ppos[0] - spot[0]) ** 2 + (ppos[1] - spot[1]) ** 2) ** 0.5
                candidates.append((1, d, pid))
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

        self.gsm.update_ball_position(restart_spot)
        self.gsm.update_ball_velocity((0.0, 0.0))
        self.gsm.set_pass_landing_zone(None)
        self._last_ball_action_pid = None

        kicker_id = self._select_restarter(receiving_team, restart_spot, exclude_role="GK")
        self._begin_restart(kicker_id, restart_spot, receiving_team, tick,
                            exclusion_radius=self._free_kick_exclusion_radius())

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

    def _build_bps_game_state(self, snap: dict) -> dict:
        """Build BPS-compatible game_state dict from ARE snapshot.

        BPS expects the private _pass_landing_zone key that's stripped from public snapshots.
        """
        # Get the private _pass_landing_zone from GSM
        pass_landing_zone = getattr(self.gsm.state, '_pass_landing_zone', None)

        game_state = snap.copy()
        if pass_landing_zone is not None:
            game_state["_pass_landing_zone"] = pass_landing_zone

        # Issue #102: injured players control and block the ball less well.
        weakened = {pid: f for pid, p in snap.get("players", {}).items()
                    if (f := self._injury_factor(p)) < 1.0}
        if weakened:
            game_state["players"] = {
                pid: ({**p, "skill": p["skill"] * weakened[pid],
                       "strength": p["strength"] * weakened[pid]} if pid in weakened else p)
                for pid, p in snap["players"].items()}

        return game_state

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
                                ball_vel: tuple[float, float], snap: dict, tick: int,
                                shot_distance: float | None = None,
                                ) -> tuple[str, str]:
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
        # Issue #30: the further out the shot, the longer the keeper has.
        if shot_distance is not None:
            ramp = (shot_distance - PENALTY_AREA_DEPTH) / PENALTY_AREA_DEPTH
            eff_save *= 1.0 + self._sim_float("long_shot_save_bonus", 0.0) * max(0.0, min(1.0, ramp))

        # ARE F1: distance from GK to ball
        dist_to_ball = ((gk_pos[0] - ball_pos[0])**2 + (gk_pos[1] - ball_pos[1])**2)**0.5

        # ARE F2: ball speed
        ball_speed = (ball_vel[0]**2 + ball_vel[1]**2)**0.5

        # ARE F3: save_prob weights the keeper term by GK_SAVE_WEIGHT so
        # realistic keepers stop most on-target shots (curbs the inflated
        # goal rate). GK_SAVE_WEIGHT=1.0 reproduces the legacy curve.
        weight = (GK_SAVE_WEIGHT_POSITIONED if self._sim_flag("keeper_positioning_enabled")
                  else GK_SAVE_WEIGHT)
        save_prob = (weight * eff_save) / (weight * eff_save + ball_speed + dist_to_ball)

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
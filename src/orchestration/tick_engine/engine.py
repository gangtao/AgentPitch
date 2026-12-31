"""Tick Engine — match orchestrator implementing GDD Rules 1-2.

Implements the match orchestrator that constructs all 7 subsystems in dependency
order and coordinates the complete match execution. This story implements only
the class scaffold and composition root. Stories 002+ add compile phase, tick
loop, and match finalization.

Design Document: design/gdd/tick-engine.md
Story: production/epics/tick-engine/story-001-scaffold-composition-root.md
"""

from __future__ import annotations

from pathlib import Path

from src.core.physics.trace import BallTrace
from src.foundation.player_attribute import ROLE_HEIGHT_CM
from src.foundation.config_models import MatchConfig, PlayerLook
from src.core.game_state_manager import GameStateManager
from src.core.match_log_system import MatchLog
from src.foundation.sandbox import ExecutionStatus, MatchSandboxes
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.fallback import FallbackHandler
from src.foundation.fallback.types import FallbackEvent
from src.foundation.action_resolution_engine import ActionResolutionEngine
from src.foundation.formation_and_role_system import compute_anchors
from src.foundation.strategy_storage import read_current
from src.foundation.simulation_utils import hash_01
# PMS is a module with functions, not a class
import src.core.player_movement_system as pms_mod


def _parse_strategy_header(strategy_path: Path) -> dict:
    """Extract provenance fields from a strategy file's header comment block.

    Strategy files written by strategy_storage.write_strategy carry a fixed
    header (see _build_header in strategy_storage). We pluck the fields the
    matches-list and live-viewer UIs care about — including `language`, which
    is added 2026-04-26 so the chyron can show JS vs PY for each team.

    Tolerates both Python (`#`) and JavaScript (`//`) comment prefixes.
    Returns an "unknown"-filled dict when the file is missing/unreadable so
    callers don't have to special-case absence.
    """
    blank = {
        "provider": "unknown",
        "model": "unknown",
        "name": "unknown",
        "version": 0,
        "language": "python",
    }
    try:
        text = strategy_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return blank
    fields: dict = {}
    for line in text.splitlines():
        if line.startswith("# "):
            s = line[2:].strip()
        elif line.startswith("// "):
            s = line[3:].strip()
        else:
            break  # header ends at first non-comment line
        if ":" not in s:
            continue
        key, _, value = s.partition(":")
        fields[key.strip()] = value.strip()
    # `generated_by` is "--baseline:<path>" for hand-written strategies, or
    # "code-generation-pipeline" for LLM ones.
    # For baseline: extract the strategy file basename. For LLM: use the
    # llm_model as the display name (model is what differentiates).
    gen_by = fields.get("generated_by", "")
    if gen_by.startswith("--baseline:"):
        path_str = gen_by.split(":", 1)[1]
        name = Path(path_str).stem  # "baseline" from "data/strategies/baseline.yaml"
    else:
        name = fields.get("llm_model", "unknown")
    try:
        version = int(fields.get("version", "0"))
    except ValueError:
        version = 0
    # `language` is a 2026-04-26 addition. Legacy headers without it default to
    # python (which is correct for every header that predates the JS sandbox).
    language = fields.get("language", "python")
    return {
        "provider": fields.get("llm_provider", "unknown"),
        "model": fields.get("llm_model", "unknown"),
        "name": name,
        "version": version,
        "language": language,
    }


class TickEngine:
    """GDD Rule 1 — match orchestrator. Single public method run_match()."""

    def __init__(self):
        # Default instance attrs so helpers (e.g. _check_phase_transitions,
        # _scores_level) are callable before run_match() is entered — important
        # for unit tests that exercise helpers in isolation.
        self._goal_pause_remaining = 0
        self._halftime_pause_remaining = 0
        self._conceding_team = None
        self._second_half_kickoff_team = None
        self._period = "regulation"
        self._trace = BallTrace()
        self._et_half_end_tick = None
        self._break_taken = False       # half-time of the current period
        self._regulation_score = None
        self._after_extra_time_score = None
        self._decided_by = "regulation"
        self._shootout = None
        self._subs = None             # SubstitutionManager, or None when unused
        self._stoppage = None         # (tick, taker) of the restart that waited in the last tick
        self._half_began = -10**9     # tick of the last half-time: changes then cost no window

    def run_match(
        self,
        config: MatchConfig,
        *,
        team_codes: dict[str, str] | None = None,
        team_meta: dict | None = None,
        team_languages: dict[str, str] | None = None,
    ) -> MatchLog:
        """GDD Rule 2 — construct all 7 subsystems in dependency order, then run match.

        Args:
            config: Complete match configuration containing teams, match parameters, and output settings.
            team_codes: Optional explicit strategy code per team ({"team_a": "...", "team_b": "..."}).
                When supplied, bypasses ``read_current(log_dir, team_id)`` so single-match runs
                don't need to write to the global ``<log_dir>/strategies/`` archive. None preserves
                the season behavior of reading the latest ``current.py`` from disk.
            team_meta: Optional explicit provenance dict per team for ``meta.json``
                ({"team_a": {"provider", "model", "name", "version"}, "team_b": {...}}).
                Same semantics as team_codes — supplied for explicit-strategy runs, None falls
                back to parsing the on-disk ``current.py`` header.

        Returns:
            MatchLog instance ready for match execution.
        """
        # Rule 2: subsystem construction in dependency order

        # 1. GameStateManager requires both config and anchors
        anchors = compute_anchors(config)
        gsm = GameStateManager(config, anchors)

        # 2. MatchLog requires match_id (from story analysis - not config param)
        log = MatchLog(match_id=config.match.match_id)

        # 3. Sandbox — per-team dispatch via MatchSandboxes so mixed-language
        # matches work (Python team_a + JavaScript team_b, etc). Each team's
        # sandbox is constructed once; players are registered to it below.
        if team_languages is None:
            team_languages = {"team_a": "python", "team_b": "python"}
        team_sandboxes: dict[str, object] = {}
        for team_id, lang in team_languages.items():
            if lang == "javascript":
                from src.foundation.sandbox.quickjs_sandbox import QuickJSSandbox
                team_sandboxes[team_id] = QuickJSSandbox()
            elif lang == "rust":
                from src.foundation.sandbox.wasm_sandbox import WasmtimeSandbox
                team_sandboxes[team_id] = WasmtimeSandbox()
            else:
                team_sandboxes[team_id] = RestrictedPythonSandbox()
        sb = MatchSandboxes()

        # 4. FallbackHandler
        fh = FallbackHandler(log_emitter=log.record_fallback)

        # 5. PMS - module with functions, not class
        pms = pms_mod

        # 6. ActionResolutionEngine receives (gsm, pms, sb, fh) in order
        are = ActionResolutionEngine(gsm, pms, sb, fh)

        # Compile phase (GDD Rule 3) — after subsystem construction, before tick loop
        log_dir = Path(config.output.log_dir)
        if team_codes is None:
            team_codes = {
                "team_a": read_current(log_dir, "team_a"),
                "team_b": read_current(log_dir, "team_b"),
            }

        # Player IDs derived from actual roster sizes (not hardcoded 5/team)
        # so 5v5, 6v6, 11v11 etc. all work. Fall back to 5/team for mock
        # configs (unit tests where MagicMock.team_a.players returns len 0).
        def _roster_size(team_cfg, default=5):
            try:
                n = len(team_cfg.players)
                return n if n > 0 else default
            except (TypeError, AttributeError):
                return default
        all_player_ids = (
            [f"team_a_{i}" for i in range(_roster_size(config.team_a))]
            + [f"team_b_{i}" for i in range(_roster_size(config.team_b))]
        )
        for pid in all_player_ids:
            team_id = "team_a" if pid.startswith("team_a") else "team_b"
            sb.register(pid, team_sandboxes[team_id])
            code = team_codes[team_id]
            result = sb.compile(pid, code)
            if result.status == ExecutionStatus.COMPILE_ERROR:
                sb.disable(pid)
                team_cfg = config.team_a if team_id == "team_a" else config.team_b
                log.record_fallback(FallbackEvent(
                    event_type="fallback",
                    tick=0,
                    player_id=pid,
                    team=team_id,
                    llm_provider=team_cfg.llm_provider,
                    failure_status="COMPILE_ERROR",
                    error_type=result.error_type or "Unknown",
                    execution_time_ms=0.0,
                    substituted_action="Hold",
                    fallback_substituted=True,
                    error_message=result.error_message,
                ))

        # Rule 11: derive kickoff teams from hash_01
        seed = config.match.seed
        kickoff_team = "team_a" if hash_01(seed, 0, "kickoff") < 0.5 else "team_b"
        second_half_kickoff_team = "team_b" if kickoff_team == "team_a" else "team_a"

        # Initialize instance state for phase transitions
        self._goal_pause_remaining = 0
        self._halftime_pause_remaining = 0
        self._conceding_team = None
        self._second_half_kickoff_team = second_half_kickoff_team

        # Issue #83 — knockout extra-time / shootout state. Defaults make the
        # regulation path behave exactly as before (the ET branches below are
        # all guarded on self._period == "extra_time").
        self._period = "regulation"
        self._trace = BallTrace()
        self._et_half_end_tick = None
        self._break_taken = False       # half-time of the current period
        self._regulation_score = None
        self._after_extra_time_score = None
        self._decided_by = "regulation"
        self._shootout = None

        self._subs = self._build_substitution_manager(config, gsm)
        self._waiting_changes = {}      # who shall come on for whom at the next stoppage
        self._stoppage, self._half_began = None, -10**9

        # Publish team rosters into the match log so meta.json includes
        # numbers + roles. Browser uses this to display "A #4" labels.
        if hasattr(log, "set_teams_meta"):
            try:
                teams_meta: dict = {}
                for team_id, team_cfg in (("team_a", config.team_a), ("team_b", config.team_b)):
                    def _entry(p, i, tid=team_id):
                        look = getattr(p, "look", None)
                        look = look.model_dump(exclude_none=True) if isinstance(look, PlayerLook) else None
                        return {
                            "player_id": f"{tid}_{i}",
                            "name": p.name,
                            "number": p.number if getattr(p, "number", 0) > 0 else (i + 1),
                            "role": p.role,
                            "height_cm": getattr(p, "height_cm", None) or ROLE_HEIGHT_CM[p.role],
                            **({"look": look} if look else {}),
                        }
                    starters = list(team_cfg.players)
                    teams_meta[team_id] = {
                        "team_id": team_cfg.team_id,
                        "name": team_cfg.name,
                        "roster": [_entry(p, i) for i, p in enumerate(starters)],
                    }
                    bench = getattr(team_cfg, "bench", None)
                    if isinstance(bench, list) and bench:
                        teams_meta[team_id]["bench"] = [
                            _entry(p, i) for i, p in enumerate(bench, start=len(starters))]
                colors = self._match_colors(config)
                for team_id, team_colors in (colors or {}).items():
                    teams_meta[team_id].update(team_colors)
                log.set_teams_meta(teams_meta)
            except Exception:
                pass  # tolerant of mock variations

        # Publish match-clock parameters so the browser can render MM:SS
        # broadcast-style. Without these, the UI would have to hardcode
        # tick_rate=10 and infer total_ticks from the last emitted tick.
        if hasattr(log, "set_match_meta"):
            try:
                log.set_match_meta({
                    "tick_rate": config.match.tick_rate,
                    "duration_minutes": config.match.duration_minutes,
                    "total_ticks": config.match.tick_rate * config.match.duration_minutes * 60,
                    # Include the actual seed used so the live viewer can show
                    # it (instead of inferring from match_id pattern matching).
                    "seed": config.match.seed,
                    # Field dimensions — needed by the broadcast viewer to map
                    # engine-coords → canvas pixels correctly. Without these
                    # the viewer falls back to a hardcoded 100×60 and a 5v5
                    # 60×40 pitch renders with wrong proportions / off-screen
                    # players. (Bug fixed 2026-04-25.)
                    "field_width": config.match.field_width,
                    "field_height": config.match.field_height,
                    # Goal mouth height (m). Viewer derives goal y-extent as
                    # field_height/2 ± goal_height/2 — without this it would
                    # fall back to a 10m-tall slot centered on a hardcoded 60m
                    # field, putting goals off-pitch on small configs.
                    "goal_height": config.match.goal_height,
                    "crossbar_height": config.simulation.crossbar_height,
                })
            except Exception:
                pass  # tolerant of mock variations

        # Publish per-team strategy provenance so the matches list can show
        # "openai/gpt-4o vs anthropic/claude" instead of "unknown vs unknown".
        # Two sources, in priority order:
        #   1. team_meta kwarg (explicit-strategy / single-match mode) — caller
        #      hands us the provenance dict directly, no disk read.
        #   2. Fallback: parse the comment header of the installed current.py
        #      under <log_dir>/strategies/<team>/ (season path where the
        #      pipeline wrote the file via strategy_storage.write_strategy).
        if hasattr(log, "set_strategies_meta"):
            try:
                if team_meta is not None:
                    log.set_strategies_meta(dict(team_meta))
                else:
                    from src.foundation.strategy_storage import strategy_dir as _strategy_dir
                    strategies_meta: dict = {}
                    for team_id in ("team_a", "team_b"):
                        team_dir = _strategy_dir(config.output.log_dir, team_id)
                        # Language-agnostic discovery: a team archive holds either
                        # current.py or current.js (never both). Prefer .py for
                        # backward-compat, fall back to .js.
                        current_path = team_dir / "current.py"
                        if not current_path.exists():
                            js_path = team_dir / "current.js"
                            if js_path.exists():
                                current_path = js_path
                        strategies_meta[team_id] = _parse_strategy_header(current_path)
                    log.set_strategies_meta(strategies_meta)
            except Exception:
                pass  # tolerant — header parsing must never break engine init

        # Hand the compiled-and-ready strategy code to the log so open()
        # can drop a per-match snapshot at <match_dir>/strategy_<team>.py.
        # Without this the API viewer would have to fall back on a global
        # current.py (which gets overwritten between runs and shows the wrong
        # code when browsing past matches).
        if hasattr(log, "set_strategy_codes"):
            try:
                log.set_strategy_codes(dict(team_codes), team_languages=dict(team_languages))
            except TypeError:
                # Backward-compat: older MatchLog without team_languages kwarg
                log.set_strategy_codes(dict(team_codes))
            except Exception:
                pass  # tolerant of mock variations

        # From here on every tick goes to disk: memory stays flat, the browser can
        # show the match while it runs, and one that is stopped can still be watched.
        # A disk that cannot be written to ends the match here, not after an hour.
        log.open(config.output.log_dir)

        # Rule 4: start match
        gsm.start_match()
        self._setup_kickoff(gsm, log, kickoff_team)  # STUB — Story 006 implements
        log.record_phase_transition(0, "pre_match", "kick_off")

        # Rule 5: main tick loop (regulation)
        self._run_phase_loop(gsm, log, are, config)

        # Issue #83 — knockout: extra time + shootout if level at full time.
        self._maybe_run_extra_time(gsm, log, are, config)

        # Story 007 — finalize match before returning
        final_state = None
        if hasattr(gsm, "get_final_state"):
            final_state = gsm.get_final_state()
        elif hasattr(log, "finalize"):
            # Construct basic final state from gsm attributes
            final_state = {
                "final_score": getattr(gsm.state, "score", {"team_a": 0, "team_b": 0}),
                "final_tick": getattr(gsm.state, "tick", 0),
                "final_phase": getattr(gsm.state, "phase", "UNKNOWN")
            }

        # Issue #83 — attach knockout outcome metadata for meta.json.
        if isinstance(final_state, dict):
            final_state["decided_by"] = self._decided_by
            final_state["regulation_score"] = self._regulation_score
            final_state["after_extra_time_score"] = self._after_extra_time_score
            if self._shootout is not None:
                final_state["shootout"] = {
                    "team_a": self._shootout.score["team_a"],
                    "team_b": self._shootout.score["team_b"],
                    "winner": self._shootout.winner,
                    "kicks": [
                        {"order": k.order, "team": k.team, "taker_id": k.taker_id,
                         "scored": k.scored, "p_goal": round(k.p_goal, 4)}
                        for k in self._shootout.kicks
                    ],
                }
            else:
                final_state["shootout"] = None

        if hasattr(log, "finalize"):
            try:
                log.finalize(final_state)
            except TypeError:
                log.finalize()  # accepts no args
            except Exception:
                pass  # tolerant of mock variations

        # Finish the recording and write meta.json, which says that the match is over.
        log.serialize(config.output.log_dir)

        return log

    def _setup_kickoff(self, gsm, log, kickoff_team):
        """GDD Rule 10 — reset all 10 players to anchors, ball to center, kickoff player gets possession."""
        # Defensive check for stub test compatibility
        if gsm is None:
            return

        import math

        # Get field dimensions from GSM
        field_w = gsm.state.field_width
        field_h = gsm.state.field_height

        # Derive from actual GSM player roster (supports 5v5, 11v11, etc.).
        # Fall back to hardcoded 5v5 when _anchors is missing/empty (mock
        # GSMs in unit tests don't populate it).
        try:
            all_pids = sorted(gsm.state._anchors.keys())
            if not all_pids:
                raise ValueError("empty anchors")
        except (AttributeError, TypeError, ValueError):
            all_pids = (
                [f"team_a_{i}" for i in range(5)]
                + [f"team_b_{i}" for i in range(5)]
            )

        def _is_sent_off(pid):
            # `is True` (not truthiness): mock GSMs in unit tests return
            # MagicMock attrs, which are truthy but not True — those players
            # must count as on-field (same pattern as ARE._offside_enabled).
            try:
                return gsm.state.players[pid].get("sent_off", False) is True
            except (KeyError, TypeError, AttributeError):
                return False  # mock GSM — treat as on-field

        # Reset all players to anchors (issue #38: sent-off players stay out)
        for pid in all_pids:
            if _is_sent_off(pid):
                continue
            anchor = gsm.state._anchors[pid]
            gsm.apply_move(pid, anchor)

        # Center the ball, at rest
        center = (field_w / 2, field_h / 2)
        gsm.update_ball_position(center)
        gsm.update_ball_velocity((0.0, 0.0))

        # Clear ball carrier
        gsm.transfer_possession(gsm.state.ball["carrier_id"], None)

        # Find kickoff player: closest-to-center anchor on kickoff_team,
        # EXCLUDING the GK (per FIFA Law 8 — keepers don't take kickoffs).
        # Falls back to including GK only if filtering leaves zero candidates
        # (degenerate config / mock fixtures with no role info).
        if kickoff_team is None:
            kickoff_team = "team_a"  # Default fallback
        team_pids = [pid for pid in all_pids
                     if pid.startswith(kickoff_team) and not _is_sent_off(pid)]

        def role_for(pid):
            try:
                return gsm.state.players[pid].get("role")
            except (KeyError, TypeError, AttributeError):
                return None

        non_gk_pids = [pid for pid in team_pids if role_for(pid) != "GK"]
        candidates = non_gk_pids if non_gk_pids else team_pids

        def dist_to_center(pid):
            a = gsm.state._anchors[pid]
            return math.sqrt((a[0] - center[0])**2 + (a[1] - center[1])**2)

        kickoff_pid = min(candidates, key=dist_to_center)
        gsm.transfer_possession(None, kickoff_pid)
        # Per FIFA Law 8 (added 2026-04-22): override anchor positions to
        # legal kickoff state — kicker at center, others in own half +
        # outside center circle. Defensive guards inside the GSM helper
        # make this a silent no-op for mock-based unit tests.
        if hasattr(gsm, "_apply_kickoff_positions"):
            gsm._apply_kickoff_positions(kickoff_pid)
        gsm.set_phase("KICK_OFF")

    @staticmethod
    def _match_colors(config):
        """Shirt colours for the viewers (issue #41); None for uncoloured teams."""
        from src.foundation.team_colors import match_colors

        def kit(team_cfg):
            return tuple(c if isinstance(c, str) else None
                         for c in (getattr(team_cfg, "color", None),
                                   getattr(team_cfg, "away_color", None)))
        return match_colors(kit(config.team_a), kit(config.team_b))

    # ── Substitutions (issue #101) ─────────────────────────────────
    @staticmethod
    def _build_substitution_manager(config, gsm):
        """None unless the feature is on and at least one team has a bench."""
        from src.core.substitution_manager import SubstitutionManager

        sim = getattr(config, "simulation", None)
        benches = getattr(gsm, "benches", None)
        if (getattr(sim, "substitutions_enabled", False) is not True
                or not isinstance(benches, dict) or not any(benches.values())):
            return None
        return SubstitutionManager(benches, sim, sim.health_max)

    @staticmethod
    def _withdraw_injured(gsm, protected):
        """Issue #102: a seriously injured player nobody replaced walks off.

        The keeper stays on whatever happens (an empty goal would decide the
        match), and a side is never reduced below 60% of its line-up — seven
        of eleven, the Law 3 minimum.
        """
        players = getattr(getattr(gsm, "state", None), "players", None)
        if not isinstance(players, dict):
            return []
        events = []
        for slot in sorted(players):
            p = players[slot]
            if (p.get("injury_severity") != "major" or p["sent_off"]
                    or p["role"] == "GK" or slot in protected):
                continue
            squad = [q for q in players.values() if q["team"] == p["team"]]
            on_pitch = sum(1 for q in squad if not q["sent_off"])
            if on_pitch - 1 < 0.6 * len(squad):
                continue
            gsm.withdraw(slot)
            events.append({"withdrawal": True, "team": p["team"], "slot": slot,
                           "player_off": gsm.occupants[slot], "reason": "injury"})
        return events

    def _replace_players(self, gsm, wishes, stoppage, free, protected):
        if self._subs is None:
            return []
        events = []
        for change in self._subs.make(wishes, gsm.state.players, stoppage, free=free, protected=protected):
            incoming = change["incoming"]
            here = tuple(gsm.state.players[change["slot"]]["position"])
            off_id = gsm.substitute(change["slot"], incoming)
            events.append({
                "substitution": True,
                "team": change["team"],
                "slot": change["slot"],
                "player_off": off_id,
                "player_on": incoming["roster_id"],
                "reason": change["reason"],
                "from": here,
            })
        return events

    def _substitutions(self, gsm, are):
        """Carry out what the strategies asked for in the last tick, if play was stopped then, and tell
        them whom they can bring on if it is stopped now. Returns log details."""
        dead = are.dead_ball()
        dead = dead if isinstance(dead, tuple) else None
        if dead is None and str(gsm.get_phase()).upper() == "KICK_OFF":
            dead = (gsm.tick, gsm.state.ball.get("carrier_id"))
        events = []
        if self._stoppage is not None or dead is not None and self._waiting_changes:
            awarded, taker = self._stoppage or dead
            free = 0 <= awarded - self._half_began <= 1      # Law 3: half-time costs no window
            wishes = are.substitution_requests if isinstance(are.substitution_requests, dict) else {}
            stay = frozenset({taker, dead and dead[1], gsm.state.ball.get("carrier_id")})
            kick_off = str(gsm.get_phase()).upper() == "KICK_OFF"
            waits = getattr(are, "can_wait_for_changes", True)
            if waits or kick_off:
                changes = self._replace_players(gsm, {**self._waiting_changes, **wishes}, awarded, free, stay)
                self._waiting_changes = {}
            else:
                # The ball is about to be played or has been: they stand at the line until the next stoppage.
                changes, self._waiting_changes = [], {**self._waiting_changes, **wishes}
            if waits is True and not kick_off and hasattr(are, "wait_for_changes") and changes:
                are.wait_for_changes(changes, gsm.tick)
            else:
                for change in changes:
                    del change["from"]
            events = changes + self._withdraw_injured(gsm, stay)
        self._stoppage = dead
        if self._subs is not None:
            free = dead is not None and 0 <= dead[0] - self._half_began <= 1
            are.benches = {team: self._subs.info(team, dead[0], free=free) for team in ("team_a", "team_b")} if dead else {}
        return events

    def _handle_active_tick(self, gsm, log, are, config):
        """Handle tick in active phases (kick_off, in_play).

        GDD Rule 6 implementation:
        1. Get history from log
        2. Capture score before ARE resolution
        3. Call ARE.resolve_tick() to get action records
        4. Process any fallback events
        5. Capture score after and classify event type
        6. Construct TickRecord with all required fields
        7. Log the tick record
        """
        import time as _time
        from src.core.match_log_system import TickRecord, ActionRecord

        history = log.get_history()
        substitutions = self._substitutions(gsm, are)

        # Phase 1: snapshot build (timed separately for perf breakdown)
        _t0_tick = _time.perf_counter_ns()
        snap_before = gsm.build_tick_snapshot()
        _snapshot_ms = (_time.perf_counter_ns() - _t0_tick) / 1_000_000
        score_before = snap_before["score"]

        _t0_are = _time.perf_counter_ns()
        are_result = are.resolve_tick(gsm.tick, history)
        _callbacks_ms = (_time.perf_counter_ns() - _t0_are) / 1_000_000

        # Adapt for ARE's actual return shape (current = dict; GDD spec = tuple)
        if isinstance(are_result, tuple):
            action_records, fallback_events = are_result
        else:
            action_records = are_result
            fallback_events = []

        # Record fallback events before tick record (AC-TE-08)
        for fe in fallback_events:
            log.record_fallback(fe)

        # Get snapshot for after state
        snap_after = gsm.build_tick_snapshot()
        score_after = snap_after["score"]
        ball_position = snap_after["ball"]["position"]
        ball_possession = snap_after["ball"]["possession"]
        ball_height = snap_after["ball"].get("height", 0.0)
        # A ball out of play is shown where it really is; the match state
        # already has it on the restart spot.
        out_of_play = are.ball_out_of_play() if hasattr(are, "ball_out_of_play") else None
        if isinstance(out_of_play, tuple):
            ball_position, ball_height = out_of_play
            self._trace.reset()
        elif isinstance(ball_height, float):
            if any(isinstance(record, dict) and "restart_type" in record for record in action_records.values()):
                self._trace.reset()
            if snap_after["ball"].get("carrier_id") is not None and not snap_after["ball"].get("in_hands"):
                self._trace.reset()             # the ball at his feet is a real one
            else:
                ball_position, ball_height = self._trace.follow(ball_position, ball_height, snap_after["ball"].get("carrier_id"))

        event_type = self._classify_event(action_records, fallback_events, score_before, score_after)
        if event_type is None and substitutions:
            event_type = ("substitution" if any(e.get("substitution") for e in substitutions)
                          else "withdrawal")

        # Build player positions dict for TickRecord
        # Skip ARE-injected synthetic "system" key (engine.py:577, 643 use it
        # for ball-pickup/goal events that have no responsible player).
        player_positions = {}
        player_teams = {}
        for player_id in action_records.keys():
            if player_id == "system":
                continue
            player = gsm.state.players[player_id]
            pos = player["position"]
            player_positions[player_id] = [pos[0], pos[1]]  # tuple to list
            player_teams[player_id] = player["team"]

        # Convert action_records dict values to ActionRecord objects.
        # The synthetic "system" record (emitted by ARE Phase 7 for OOB
        # restarts and no-GK auto-goals) is preserved with team="system"
        # so the Event Log can render it. Was previously skipped, which
        # silently dropped OOB rows from the per-tick log (the classifier
        # still saw them, so event_type="oob" appeared in meta — but the
        # row had no detail in the recording). Fixed 2026-04-23.
        # Substitutions come first: they took effect before this tick's play.
        action_record_objects = [
            ActionRecord(player_id="system", team="system",
                         action="Substitution" if event.get("substitution") else "Withdrawal",
                         result="ok", details=event)
            for event in substitutions
        ]
        for player_id, action_dict in action_records.items():
            if player_id == "system":
                action_record = ActionRecord(
                    player_id="system",
                    team="system",
                    action=action_dict.get("action", "Hold"),
                    result=action_dict.get("result", "ok"),
                    details=action_dict.copy(),
                )
                action_record_objects.append(action_record)
                continue
            action_record = ActionRecord(
                player_id=player_id,
                team=player_teams[player_id],
                action=action_dict.get("action", "Hold"),
                result=action_dict.get("result", "ok"),
                details=action_dict.copy()  # Include all fields as details
            )
            action_record_objects.append(action_record)

        tick_record = TickRecord(
            tick=gsm.tick,
            ball_position=ball_position,
            ball_possession=ball_possession,
            score=score_after,
            player_positions=player_positions,
            actions=action_record_objects,
            is_key_event=(event_type is not None),
            event_type=event_type,
            ball_height=round(ball_height, 3) if isinstance(ball_height, float) else 0.0,
        )
        log.record_tick(tick_record)

        # Collect per-player sandbox timing from MatchSandboxes and record
        # into the match log for perf.json.
        if hasattr(are, "sandbox") and hasattr(are.sandbox, "drain_exec_times"):
            _tick_total_ms = (_time.perf_counter_ns() - _t0_tick) / 1_000_000
            exec_times = are.sandbox.drain_exec_times()
            perf_players = {
                pid: {
                    "lang": are.sandbox.language_for(pid),
                    "serial_ms": t["serial_ms"],
                    "exec_ms": t["exec_ms"],
                }
                for pid, t in exec_times.items()
            }
            if hasattr(log, "record_tick_perf"):
                log.record_tick_perf({
                    "tick": gsm.tick,
                    "tick_total_ms": round(_tick_total_ms, 4),
                    "snapshot_ms": round(_snapshot_ms, 4),
                    "callbacks_ms": round(_callbacks_ms, 4),
                    "players": perf_players,
                })

        self._check_phase_transitions(score_before, score_after, gsm, log, config,
                                      play_on=self._penalty_to_take(are))

    def _classify_event(self, action_records, fallback_events, score_before, score_after):
        """GDD Rule 12 — event_type priority classification.

        Expanded 2026-04-22 per playtest #2 feedback. Refined per ADR-0018
        (2026-04-22): tackle/save outcomes are now 3-state and the
        "inaccurate" pass label was dropped (continuous deviation now).

        Priority order (first match wins):
        1. Score delta → "goal"
        2. Fallback present → "fallback"
        2.5. Offside restart (issue #31) → "offside"
        3. Any Tackle:
           - cooldown_blocked → "tackle_cooldown_blocked"
           - controlled       → "tackle_controlled"   (was: "tackle_success")
           - blocked          → "tackle_blocked"      (NEW: deflection)
           - else             → "tackle"
        4. Any Shoot:
           - cooldown_blocked → "shot_cooldown_blocked"
           - save             → "shot_on_target"
           - else             → "shot"
        4.5. Any Clear → "clearance"
        5. Any Pass:
           - cooldown_blocked → "pass_cooldown_blocked"
           - else             → "pass"
        6. Any Dribble → "dribble"
        7. Any BallControl → "ball_control"
        8. None
        """
        if score_after != score_before:
            return "goal"
        if len(fallback_events) > 0:
            return "fallback"

        recs = list(action_records.values())

        # Offside (issue #31) — a free-kick restart ends the play, so it
        # outranks per-action priorities, like OOB below.
        for rec in recs:
            if rec.get("offside"):
                return "offside"

        # Foul (issue #38, Law 12) — a restart ends the play, like OOB and
        # offside. Cards outrank the generic foul; a converted penalty
        # already returned "goal" via the score delta above.
        for rec in recs:
            if rec.get("foul"):
                if rec.get("card") == "red":
                    return "red_card"
                if rec.get("card") == "yellow":
                    return "yellow_card"
                if rec.get("restart_type") == "penalty_kick":
                    return "penalty_kick"
                return "foul"

        # Law 5: a foul after which play goes on, and cards that are shown at a later stoppage.
        for rec in recs:
            if rec.get("cards"):
                return "red_card" if any(c["card"] == "red" for c in rec["cards"]) else "yellow_card"
        for rec in recs:
            if rec.get("advantage") == "played":
                return "advantage"

        # OOB — added 2026-04-22 alongside ADR-0018. Surfaces when ARE Phase 7
        # detected an out-of-bounds (side line / end line outside goal mouth).
        # Sits above per-action priorities because OOB ends the play.
        for rec in recs:
            if rec.get("out_of_bounds"):
                return "oob"

        # Injury (issue #102) — rarer and more important than the challenge
        # that caused it.
        for rec in recs:
            if rec.get("injury"):
                return "injury"

        # Tackle takes priority among normal actions (it's a contested moment)
        for rec in recs:
            if rec.get("action") == "Tackle":
                result = rec.get("result")
                if result == "cooldown_blocked":  # ADR-0015
                    return "tackle_cooldown_blocked"
                if result == "controlled":  # ADR-0018 clean take
                    return "tackle_controlled"
                if result == "blocked":  # ADR-0018 deflection
                    return "tackle_blocked"
                return "tackle"

        # Shoot — surface every shot
        for rec in recs:
            if rec.get("action") == "Shoot":
                if rec.get("result") == "cooldown_blocked":  # ADR-0015
                    return "shot_cooldown_blocked"
                if rec.get("result") == "save":
                    return "shot_on_target"
                return "shot"

        # Clear — a hoofed clearance (issue #30)
        for rec in recs:
            if rec.get("action") == "Clear":
                return "clearance"

        # Pass — single state now (continuous deviation, no "inaccurate" label)
        for rec in recs:
            if rec.get("action") == "Pass":
                if rec.get("result") == "cooldown_blocked":  # ADR-0015
                    return "pass_cooldown_blocked"
                return "pass"

        # Dribble — Phase 4 contests are recorded as `dribble_result` merged
        # into the carrier's existing Move record (the carrier's `action`
        # stays "Move"; the contest outcome is the side-channel field).
        # Was looking for `action == "Dribble"` which was never emitted.
        for rec in recs:
            if rec.get("dribble_result"):
                if rec["dribble_result"] == "success":
                    return "dribble_success"
                if rec["dribble_result"] == "failed":
                    return "dribble_failed"
                return "dribble"

        # Ball control — emitted by ARE Phase 7 when a loose ball is collected
        for rec in recs:
            if rec.get("action") == "BallControl":
                return "ball_control"

        return None

    def _handle_pause_tick(self, gsm, log, config):
        """GDD Rule 8 — pause tick: decrement counter; on zero, transition to KICK_OFF or FULL_TIME."""
        # Defensive check for stub test compatibility
        if gsm is None:
            return

        phase = gsm.get_phase()
        phase_lower = phase.lower() if isinstance(phase, str) else phase

        if phase_lower == "goal_scored":
            self._goal_pause_remaining -= 1
            if self._goal_pause_remaining <= 0:
                ft_label = "et_full_time" if self._period == "extra_time" else "full_time"
                if gsm.tick >= gsm.total_ticks:
                    gsm.set_phase("FULL_TIME")
                    log.record_phase_transition(gsm.tick, "goal_scored", ft_label)
                else:
                    self._setup_kickoff(gsm, log, getattr(self, "_conceding_team", "team_a"))
                    log.record_phase_transition(gsm.tick, "goal_scored", "kick_off")
        elif phase_lower == "half_time":
            self._halftime_pause_remaining -= 1
            if self._halftime_pause_remaining <= 0:
                ft_label = "et_full_time" if self._period == "extra_time" else "full_time"
                if gsm.tick >= gsm.total_ticks:
                    gsm.set_phase("FULL_TIME")
                    log.record_phase_transition(gsm.tick, "half_time", ft_label)
                    return
                gsm.swap_attack_direction()
                if hasattr(gsm, "half_time_rest"):
                    gsm.half_time_rest()
                self._half_began = gsm.tick
                self._setup_kickoff(gsm, log, self._second_half_kickoff_team)
                ko_label = "et_second_half" if self._period == "extra_time" else "kick_off"
                log.record_phase_transition(gsm.tick, "half_time", ko_label)

    @staticmethod
    def _log_goal_pause(gsm, log, are):
        """Record the seconds after a goal: the ball in the net, players running out."""
        if not hasattr(are, "pause_tick") or not isinstance(are.ball_out_of_play(), tuple):
            return
        from src.core.match_log_system import TickRecord
        are.pause_tick()
        position, height = are.ball_out_of_play()
        log.record_tick(TickRecord(
            tick=gsm.tick, ball_position=position, ball_possession=None, score=dict(gsm.state.score),
            player_positions={pid: list(p["position"]) for pid, p in gsm.state.players.items()
                              if not p.get("sent_off")},
            actions=[], is_key_event=False, event_type=None, ball_height=round(height, 3)))

    def _run_phase_loop(self, gsm, log, are, config):
        """Run ticks until full time (phase leaves the active/pause set).

        Shared by regulation and each extra-time period — the loop body is
        identical; only gsm.total_ticks and the period markers differ.
        """
        while gsm.tick < gsm.total_ticks:
            phase = gsm.get_phase()
            # Accept both lowercase and uppercase phase strings for compatibility
            phase_lower = phase.lower() if isinstance(phase, str) else phase
            if phase_lower in ("goal_scored", "half_time"):
                if phase_lower == "goal_scored":
                    self._log_goal_pause(gsm, log, are)
                self._handle_pause_tick(gsm, log, config)
            elif phase_lower in ("kick_off", "in_play"):
                self._handle_active_tick(gsm, log, are, config)
            else:
                break
            if gsm.tick + 1 >= gsm.total_ticks and self._penalty_to_take(are):
                gsm.state.total_ticks += 1      # one tick at a time, until it is decided
            gsm.advance_tick()

    def _scores_level(self, gsm) -> bool:
        """True when both teams have equal goals in gsm.state.score."""
        score = getattr(gsm.state, "score", {}) or {}
        return score.get("team_a", 0) == score.get("team_b", 0)

    @staticmethod
    def _extra_time_ticks(regulation_total: int, ratio: float) -> tuple[int, int]:
        """Extra-time tick budget from regulation length and ratio.

        Returns (et_total_ticks, et_half_ticks). Clamped so two non-empty
        halves always exist even for degenerate tiny configs.
        """
        et_total = round(regulation_total * ratio)
        if et_total < 2:
            et_total = 2
        et_half = et_total // 2
        if et_half < 1:
            et_half = 1
        return et_total, et_half

    def _maybe_run_extra_time(self, gsm, log, are, config):
        """Play extra time when a knockout match is level at full time.

        No-op unless config.simulation.knockout is set AND the score is level.
        Extends gsm.state.total_ticks in place (GameState is a mutable
        dataclass) and reuses the standard phase machine for two ET halves.
        Leaves self._decided_by == "extra_time" when a team leads at ET full
        time; if still level, `_run_shootout` is invoked here directly.
        """
        sim = getattr(config, "simulation", None)
        if getattr(sim, "knockout", False) is not True:
            return
        if not self._scores_level(gsm):
            return  # decisive in regulation — nothing to do

        self._regulation_score = dict(gsm.state.score)

        ratio = getattr(sim, "extra_time_ratio", 1.0 / 3.0)
        et_total, et_half = self._extra_time_ticks(gsm.state.total_ticks, ratio)
        self._period = "extra_time"
        self._et_half_end_tick = gsm.tick + et_half
        self._break_taken = False
        gsm.state.total_ticks = gsm.state.total_ticks + et_total

        # ET first-half kickoff: the side that did NOT take the regulation
        # second-half kickoff (alternation). Prime _second_half_kickoff_team so
        # the shared half-time pause handler kicks the other side off for ET2.
        et1_kickoff = self._second_half_kickoff_team
        self._second_half_kickoff_team = (
            "team_b" if et1_kickoff == "team_a" else "team_a"
        )
        if hasattr(gsm, "half_time_rest"):
            gsm.half_time_rest()
        if self._subs is not None:
            self._subs.grant_extra_time()
        self._half_began = gsm.tick
        self._setup_kickoff(gsm, log, et1_kickoff)   # sets phase → KICK_OFF
        log.record_phase_transition(gsm.tick, "full_time", "et_first_half")

        # Run the two ET halves on the shared loop.
        self._run_phase_loop(gsm, log, are, config)

        self._after_extra_time_score = dict(gsm.state.score)
        if not self._scores_level(gsm):
            self._decided_by = "extra_time"
        else:
            self._run_shootout(gsm, log, config)

    @staticmethod
    def _shootout_knobs(sim):
        from src.foundation.penalty_shootout import ShootoutKnobs
        return ShootoutKnobs(
            base=getattr(sim, "penalty_goal_base", 0.60),
            per_point=getattr(sim, "penalty_goal_per_point", 0.015),
            save_per_point=getattr(sim, "penalty_save_per_point", 0.01),
        )

    def _run_shootout(self, gsm, log, config):
        """Resolve a still-level knockout match by penalty shootout.

        Per-kick detail is recorded in meta["shootout"]["kicks"] (events.jsonl
        is per-tick only — shootout kicks are not simulation ticks).
        """
        from src.foundation.penalty_shootout import resolve_shootout

        players = getattr(gsm.state, "players", {}) or {}
        team_a = {pid: p for pid, p in players.items()
                  if isinstance(p, dict) and p.get("team") == "team_a"}
        team_b = {pid: p for pid, p in players.items()
                  if isinstance(p, dict) and p.get("team") == "team_b"}
        result = resolve_shootout(
            team_a, team_b, seed=gsm.seed, knobs=self._shootout_knobs(config.simulation),
        )
        self._shootout = result
        self._decided_by = "shootout"

        log.record_phase_transition(gsm.tick, "et_full_time", "shootout")
        return result

    @staticmethod
    def _penalty_to_take(are) -> bool:
        """Law 14: a half is extended until a penalty has been taken."""
        return getattr(are, "penalty_pending", None) is True

    @staticmethod
    def _time_is_up(gsm, half_end) -> bool:
        return isinstance(half_end, int) and half_end <= gsm.tick < gsm.total_ticks

    def _check_phase_transitions(self, score_before, score_after, gsm, log, config, play_on=False):
        """GDD Rule 7 — priority: goal → half-time → full-time. Then Rule 9: KICK_OFF → IN_PLAY.

        `play_on` keeps the half going although its time is up.
        """
        # Rule 7 priority 1: goal
        if score_after != score_before:
            gsm.set_phase("GOAL_SCORED")
            log.record_phase_transition(gsm.tick, "in_play", "goal_scored")
            # Get pause length from config (with default fallback)
            pause = config.simulation.goal_reset_ticks
            self._goal_pause_remaining = pause
            self._conceding_team = self._infer_conceding_team(score_before, score_after)
            return  # do not check other transitions this tick

        def _phase_eq(actual, target_lower):
            """Compare phase case-insensitively."""
            return isinstance(actual, str) and actual.lower() == target_lower

        if play_on:
            return

        # Rule 7 priority 2: half-time (regulation). Late when a goal was being
        # celebrated, or a penalty taken, as time ran out (issue #172).
        if (not self._break_taken and self._period != "extra_time"
                and self._time_is_up(gsm, gsm.half_1_end_tick)
                and _phase_eq(gsm.get_phase(), "in_play")):
            self._break_taken = True
            gsm.set_phase("HALF_TIME")
            log.record_phase_transition(gsm.tick, "in_play", "half_time")
            pause = config.simulation.half_time_pause_ticks
            self._halftime_pause_remaining = pause

        # Issue #83 — extra-time half-time (the ET break / ends swap).
        if (self._period == "extra_time"
                and not self._break_taken
                and self._time_is_up(gsm, self._et_half_end_tick)
                and _phase_eq(gsm.get_phase(), "in_play")):
            self._break_taken = True
            gsm.set_phase("HALF_TIME")
            log.record_phase_transition(gsm.tick, "in_play", "et_half_time")
            self._halftime_pause_remaining = config.simulation.half_time_pause_ticks

        # Rule 7 priority 3: full-time (label differs in extra time)
        if gsm.tick >= gsm.total_ticks and _phase_eq(gsm.get_phase(), "in_play"):
            gsm.set_phase("FULL_TIME")
            new_label = "et_full_time" if self._period == "extra_time" else "full_time"
            log.record_phase_transition(gsm.tick, "in_play", new_label)

        # Rule 9: KICK_OFF tick → IN_PLAY after transition checks
        if _phase_eq(gsm.get_phase(), "kick_off"):
            gsm.set_phase("IN_PLAY")
            log.record_phase_transition(gsm.tick, "kick_off", "in_play")

    def _infer_conceding_team(self, score_before, score_after):
        """Determine which team conceded based on score delta."""
        # Score may be tuple (team_a, team_b) or dict {"team_a": N, "team_b": N}
        if isinstance(score_before, dict):
            if score_after.get("team_a", 0) > score_before.get("team_a", 0):
                return "team_b"
            return "team_a"
        # Tuple
        if score_after[0] > score_before[0]:
            return "team_b"
        return "team_a"
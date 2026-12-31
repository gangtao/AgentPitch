"""Match statistics computation for the HTTP API layer.

Computes per-team and per-player statistics from a completed match's
recorded ticks and meta.json. Pure function: no filesystem I/O,
no simulation imports (ADR-0006 compliant).

Called by the GET /api/match/stats endpoint in app.py.
"""
from __future__ import annotations

import math
from typing import Any, Iterable


def compute_match_stats(events: Iterable[dict], meta: dict) -> dict:
    """Compute full match statistics from the recorded ticks and meta.json.

    Args:
        events: The ticks, as src.match_recording.read_ticks() gives them.
        meta: Parsed meta.json dict for the match.

    Returns:
        Dict with keys: match_id, teams (team_a/team_b stats), players (per-player stats).
    """
    roster = _build_roster(meta)
    bench = _build_roster(meta, key="bench")
    team_stats = _empty_team_stats()
    player_stats = {pid: _empty_player_stats(info) for pid, info in roster.items()}

    poss_a = 0
    poss_b = 0
    prev_positions: dict[str, list[float]] = {}
    # Assist chain tracking (issue #47). open_pass = the last pass still "live"
    # (could become an assist); armed = the shooter+passer locked in at shot
    # time, credited if that shooter is the next scorer.
    assist_state: dict[str, Any] = {"open_pass": None, "armed": None}

    # Issue #101: slot id → roster id of whoever currently fills it. Records
    # name slots; statistics belong to people, so ids are resolved per tick.
    occupants: dict[str, str] = {}

    for tick in events:
        for rec in tick.get("actions") or []:
            sub = rec.get("details") or {}
            if isinstance(sub, dict) and sub.get("substitution"):
                on = sub.get("player_on", "")
                occupants[sub.get("slot", "")] = on
                prev_positions.pop(on, None)
                if on in bench:
                    roster[on] = bench[on]
                    player_stats.setdefault(on, _empty_player_stats(bench[on]))
                    player_stats[on]["started"] = False
                if sub.get("team") in team_stats:
                    team_stats[sub["team"]]["substitutions"] += 1

        # Possession
        bp = tick.get("ball_possession")
        if bp == "team_a":
            poss_a += 1
        elif bp == "team_b":
            poss_b += 1

        # Distance run
        positions: dict[str, Any] = tick.get("player_positions") or {}
        for slot, pos in positions.items():
            pid = occupants.get(slot, slot)
            if pid not in roster:
                continue
            player_stats[pid]["ticks_played"] += 1
            if pid in prev_positions:
                prev = prev_positions[pid]
                dx = pos[0] - prev[0]
                dy = pos[1] - prev[1]
                player_stats[pid]["distance_run"] += math.hypot(dx, dy)
            prev_positions[pid] = pos

        # Actions
        for action_rec in tick.get("actions") or []:
            if occupants:
                action_rec = _resolve_slots(action_rec, occupants)
            _process_action(action_rec, team_stats, player_stats, roster, assist_state)

    # Compute possession percentages
    total_poss = poss_a + poss_b
    if total_poss > 0:
        team_stats["team_a"]["possession_pct"] = 100.0 * poss_a / total_poss
        team_stats["team_b"]["possession_pct"] = 100.0 * poss_b / total_poss

    # Round distance_run to 1 decimal
    for pstats in player_stats.values():
        pstats["distance_run"] = round(pstats["distance_run"], 1)
        pstats["xg"] = round(pstats["xg"], 3)
    for tstats in team_stats.values():
        tstats["xg"] = round(tstats["xg"], 3)

    # Surface team display names (team_id / name) from meta.teams.
    teams_meta = (meta or {}).get("teams") or {}
    for slot in ("team_a", "team_b"):
        td = teams_meta.get(slot)
        if isinstance(td, dict):
            team_stats[slot]["team_id"] = td.get("team_id") or slot
            team_stats[slot]["name"] = td.get("name") or _slot_default(slot)
        else:
            team_stats[slot]["team_id"] = slot
            team_stats[slot]["name"] = _slot_default(slot)

    return {
        "match_id": meta.get("match_id", ""),
        "teams": team_stats,
        "players": player_stats,
    }


def _slot_default(slot: str) -> str:
    return "Home" if slot == "team_a" else "Away"


# ── Helpers ───────────────────────────────────────────────────────────────────

# Detail fields that hold a slot id and must be attributed to a person.
_SLOT_ID_FIELDS = (
    "scored_by", "saved_from", "offender_id", "kicker_id", "dribble_target",
    "fouled_player", "injured_by", "injured_player", "deflected_from", "last_touched_by", "victim",
)


def _resolve_slots(rec: dict, occupants: dict[str, str]) -> dict:
    """Copy of `rec` with slot ids replaced by the current occupants' ids."""
    details = rec.get("details") or {}
    if not isinstance(details, dict):
        return rec
    changed = {f: occupants[details[f]] for f in _SLOT_ID_FIELDS
               if isinstance(details.get(f), str) and details[f] in occupants}
    pid = rec.get("player_id", "")
    if details.get("cards"):
        changed["cards"] = [{**c, "player": occupants.get(c["player"], c["player"])} for c in details["cards"]]
    return {**rec, "player_id": occupants.get(pid, pid), "details": {**details, **changed}}


def _build_roster(meta: dict, key: str = "roster") -> dict[str, dict]:
    """Extract {player_id: {team, role, number, name}} from meta['teams'].

    `key` selects the starting line-up ("roster") or the substitutes ("bench").

    Tolerates both meta shapes:
      - Legacy bare list: meta.teams.team_a = [{player_id, ...}, ...]
      - New dict shape:   meta.teams.team_a = {"team_id", "name", "roster": [...]}
    """
    roster: dict[str, dict] = {}
    for team_id, team_block in (meta.get("teams") or {}).items():
        if isinstance(team_block, list):
            players = team_block if key == "roster" else []
        elif isinstance(team_block, dict):
            players = team_block.get(key) or []
        else:
            players = []
        for p in players:
            pid = p.get("player_id")
            if pid:
                roster[pid] = {
                    "team": team_id,
                    "role": p.get("role", ""),
                    "number": p.get("number", 0),
                    "name": p.get("name", ""),
                }
    return roster


def _empty_team_stats() -> dict[str, dict]:
    def _zeros():
        return {
            "possession_pct": 50.0,
            "goals": 0,
            "assists": 0,
            "shots": 0,
            "shots_on_target": 0,
            "passes_attempted": 0,
            "tackles_attempted": 0,
            "tackles_successful": 0,
            "dribbles_attempted": 0,
            "dribbles_successful": 0,
            "callback_failures": 0,
            "oob_corners": 0,
            "oob_throw_ins": 0,
            "oob_goal_kicks": 0,
            "offsides": 0,
            "fouls": 0,
            "yellow_cards": 0,
            "red_cards": 0,
            "penalties_awarded": 0,
            "penalties_scored": 0,
            "gk_saves_caught": 0,
            "gk_saves_parried": 0,
            "xg": 0.0,
            "clearances": 0,
            "substitutions": 0,
            "injuries": 0,
        }
    return {"team_a": _zeros(), "team_b": _zeros()}


def _empty_player_stats(info: dict) -> dict:
    return {
        "team": info["team"],
        "role": info["role"],
        "number": info["number"],
        "name": info["name"],
        "goals": 0,
        "assists": 0,
        "shots": 0,
        "shots_on_target": 0,
        "passes_attempted": 0,
        "tackles_attempted": 0,
        "tackles_successful": 0,
        "dribbles_attempted": 0,
        "dribbles_successful": 0,
        "distance_run": 0.0,
        "offsides": 0,
        "fouls": 0,
        "yellow_cards": 0,
        "red_cards": 0,
        "penalties_awarded": 0,
        "penalties_scored": 0,
        "gk_saves_caught": 0,
        "gk_saves_parried": 0,
        "callback_failures": 0,
        "xg": 0.0,
        "clearances": 0,
        "injuries": 0,
        "ticks_played": 0,
        "started": True,
    }


# Tackle results that are no-ops — the challenge never engaged the ball, so they
# don't break an assist chain (mirrors the contest filter in the tackle counters).
_TACKLE_NO_OP_RESULTS = frozenset(
    {"out_of_range", "no_op_settled", "no_op_carrier_changed", "no_op_restart_pending"}
)


def _update_assist_state(
    rec: dict,
    assist_state: dict[str, Any],
    team_stats: dict[str, dict],
    player_stats: dict[str, dict],
    roster: dict[str, dict],
) -> None:
    """Track the pass→shot→goal chain and credit assists (issue #47).

    An assist goes to the player whose pass was the scorer's last touch before
    the goal, with no intervening ball event. Any tackle/dribble/opponent
    possession/save/restart breaks the chain, so the goal counts as unassisted.
    """
    action = (rec.get("action") or "").lower()
    result = (rec.get("result") or "").lower()
    details: dict = rec.get("details") or {}

    # System restarts (offside #31, OOB, foul #38) break the chain. Penalty
    # goals come through the foul branch and so never carry an assist.
    if details.get("offside") or details.get("out_of_bounds") or details.get("foul"):
        assist_state["open_pass"] = None
        assist_state["armed"] = None
        return

    # Goal (open play) — recorded on the conceding GK's record. Credit the armed
    # passer iff the armed shot belongs to this scorer and the passer is a
    # different teammate.
    goal_team = details.get("goal_scored")
    if goal_team:
        scorer = details.get("scored_by", "")
        armed = assist_state["armed"]
        if (
            armed is not None
            and armed["team"] == goal_team
            and armed["shooter"] == scorer
            and armed["passer"] != scorer
        ):
            passer = armed["passer"]
            pinfo = roster.get(passer)
            if pinfo is not None and pinfo.get("team") == goal_team:
                ats = team_stats.get(goal_team)
                aps = player_stats.get(passer)
                if ats is not None:
                    ats["assists"] += 1
                if aps is not None:
                    aps["assists"] += 1
        assist_state["open_pass"] = None
        assist_state["armed"] = None
        return

    # A save means a shot missed its mark and the ball changed hands.
    if details.get("goalkeeper_save") in ("success", "blocked"):
        assist_state["open_pass"] = None
        assist_state["armed"] = None
        return

    if action == "pass":
        # New live pass; any previously armed (post-shot) assist is now stale.
        assist_state["open_pass"] = {"passer": rec.get("player_id", ""), "team": rec.get("team", "")}
        assist_state["armed"] = None
    elif action == "shoot":
        shooter = rec.get("player_id", "")
        team = rec.get("team", "")
        op = assist_state["open_pass"]
        if op is not None and op["team"] == team and op["passer"] != shooter:
            assist_state["armed"] = {"shooter": shooter, "passer": op["passer"], "team": team}
        else:
            assist_state["armed"] = None
        assist_state["open_pass"] = None
    elif action == "clear":
        # A hoofed clearance is not a deliberate assist.
        assist_state["open_pass"] = None
        assist_state["armed"] = None
    elif action == "tackle":
        # After a foul with advantage the attack goes on, and so may the pass before it.
        if result not in _TACKLE_NO_OP_RESULTS and not (details.get("advantage") or details.get("whistle")):
            assist_state["open_pass"] = None
            assist_state["armed"] = None
    elif action == "move":
        if details.get("dribble_result") is not None and not (
                details.get("first_touch") and details["dribble_result"] == "success"):
            # A dribble = the player took the ball himself, not a clean assist.
            assist_state["open_pass"] = None
            assist_state["armed"] = None


def _process_action(
    rec: dict,
    team_stats: dict[str, dict],
    player_stats: dict[str, dict],
    roster: dict[str, dict],
    assist_state: dict[str, Any] | None = None,
) -> None:
    """Update team and player counters for one action record."""
    if assist_state is not None:
        _update_assist_state(rec, assist_state, team_stats, player_stats, roster)

    pid = rec.get("player_id", "")
    team = rec.get("team", "")
    action = (rec.get("action") or "").lower()
    result = (rec.get("result") or "").lower()
    details: dict = rec.get("details") or {}

    ts = team_stats.get(team)
    ps = player_stats.get(pid)

    # Cards for fouls after which play had gone on (Law 5), shown at the next stoppage.
    for shown in details.get("cards") or []:
        for counts in (team_stats.get(roster.get(shown["player"], {}).get("team", "")), player_stats.get(shown["player"])):
            if counts is not None:
                counts[f"{shown['card']}_cards"] += 1

    # Offside (issue #31) — keyed to the OFFENDING team/player (the
    # restart_team is the opposing side that takes the free kick).
    if details.get("offside"):
        offender_id = details.get("offender_id", "")
        offender_team = roster.get(offender_id, {}).get("team", "")
        ots = team_stats.get(offender_team)
        if ots is not None:
            ots["offsides"] += 1
        ops = player_stats.get(offender_id)
        if ops is not None:
            ops["offsides"] += 1
        return  # system record — skip other counters

    # Foul (issue #38, Law 12) — fouls/cards keyed to the OFFENDING team and
    # player; penalties keyed to the fouled team (who takes the kick). A
    # converted penalty also carries goal_scored/scored_by, counted via the
    # shared goal path below — so don't `return` before that for penalties.
    if details.get("foul"):
        offender_id = details.get("offender_id", "")
        offender_team = roster.get(offender_id, {}).get("team", "")
        ots = team_stats.get(offender_team)
        ops = player_stats.get(offender_id)
        if ots is not None:
            ots["fouls"] += 1
        if ops is not None:
            ops["fouls"] += 1
        card = details.get("card")
        if card in ("yellow", "red"):
            key = f"{card}_cards"
            if ots is not None:
                ots[key] += 1
            if ops is not None:
                ops[key] += 1
        if details.get("restart_type") == "penalty_kick":
            fouled_team = details.get("restart_team", "")
            fts = team_stats.get(fouled_team)
            if fts is not None:
                fts["penalties_awarded"] += 1
                if details.get("penalty_outcome") == "goal":
                    fts["penalties_scored"] += 1
            # Converted penalty: attribute the goal here — the shared goal
            # path below is unreachable for system records (the ts/ps None
            # guard returns first).
            if details.get("penalty_outcome") == "goal":
                if fts is not None:
                    fts["goals"] += 1
                    fts["shots_on_target"] += 1
                taker_ps = player_stats.get(details.get("scored_by", ""))
                if taker_ps is not None:
                    taker_ps["goals"] += 1
                    taker_ps["shots_on_target"] += 1
        return  # foul restart: system record, no other counters

    if details.get("held_too_long"):
        rts = team_stats.get(details.get("restart_team", ""))
        if rts is not None:
            rts["oob_corners"] += 1
        return

    # OOB restart — keyed to the team that takes the restart
    if details.get("out_of_bounds"):
        restart_type = details.get("restart_type", "")
        restart_team = details.get("restart_team", "")
        rts = team_stats.get(restart_team)
        if rts is not None:
            if restart_type == "corner_kick":
                rts["oob_corners"] += 1
            elif restart_type == "throw_in":
                rts["oob_throw_ins"] += 1
            elif restart_type == "goal_kick":
                rts["oob_goal_kicks"] += 1
        return  # system record — skip other counters

    if ts is None and ps is None:
        return

    # Goals and shots-on-target — recorded on the GK's action record, not the shooter's.
    # details.goal_scored = team that scored; details.scored_by = scorer player_id.
    # details.goalkeeper_save = "success"|"blocked"|"failed"; saved_from = shooter pid.
    goal_scored_team = details.get("goal_scored")
    if goal_scored_team:
        scoring_ts = team_stats.get(goal_scored_team)
        if scoring_ts is not None:
            scoring_ts["goals"] += 1
            scoring_ts["shots_on_target"] += 1
            if details.get("penalty"):
                scoring_ts["penalties_scored"] += 1
        scorer_pid = details.get("scored_by", "")
        scoring_ps = player_stats.get(scorer_pid)
        if scoring_ps is not None:
            scoring_ps["goals"] += 1
            scoring_ps["shots_on_target"] += 1

    gk_save = details.get("goalkeeper_save")
    if gk_save in ("success", "blocked"):
        # Save — attribute shot_on_target to the shooting team (opponent of GK's team)
        shooter_pid = details.get("saved_from", "")
        shooter_ps = player_stats.get(shooter_pid)
        if shooter_ps is not None:
            shooter_team = shooter_ps["team"]
            team_stats[shooter_team]["shots_on_target"] += 1
            shooter_ps["shots_on_target"] += 1
        # GK save stats belong to the GK's team (the defending team = `team`)
        if gk_save == "success":
            if ts:
                ts["gk_saves_caught"] += 1
            if ps:
                ps["gk_saves_caught"] += 1
        else:
            if ts:
                ts["gk_saves_parried"] += 1
            if ps:
                ps["gk_saves_parried"] += 1

    # Callback failure: Hold injected by engine instead of player's intended action
    if action == "hold" and details.get("fallback_substituted"):
        if ts:
            ts["callback_failures"] += 1
        if ps:
            ps["callback_failures"] += 1

    if details.get("injury"):
        for stats in (ts, ps):
            if stats:
                stats["injuries"] += 1

    if action == "shoot":
        for stats in (ts, ps):
            if stats:
                stats["shots"] += 1
                stats["xg"] += details.get("xg") or 0.0

    elif action == "clear":
        for stats in (ts, ps):
            if stats:
                stats["clearances"] += 1

    elif action == "pass":
        if ts:
            ts["passes_attempted"] += 1
        if ps:
            ps["passes_attempted"] += 1

    elif action == "tackle":
        # Issue #38 follow-up: count genuine CONTESTS only. A Tackle intent
        # can die before any challenge happens — out_of_range (too far),
        # no_op_settled (settle grace), no_op_carrier_changed (stale
        # target), no_op_restart_pending (ball not in play), or "ok"
        # (consumed by a Phase 4 dribble contest — credited via the
        # carrier's dribble record below). Counting those as "attempts"
        # made tackle success rates read absurdly low (1/44 in real
        # matches when the contest-level rate was ~60%).
        # "Won" = carrier dispossessed: clean take (controlled) OR
        # deflection (blocked) — matching real-soccer tackle stats, where
        # dislodging the ball counts even if possession isn't gained.
        if result in ("controlled", "blocked", "failed", "foul"):
            if ts:
                ts["tackles_attempted"] += 1
            if ps:
                ps["tackles_attempted"] += 1
            if result in ("controlled", "blocked"):
                if ts:
                    ts["tackles_successful"] += 1
                if ps:
                    ps["tackles_successful"] += 1

    elif action == "move":
        dribble_result = details.get("dribble_result")
        if dribble_result is not None:
            # Challenged at his first touch he does not take anybody on; the
            # duel counts for the defender only.
            if not details.get("first_touch"):
                for stats in (ts, ps):
                    if stats:
                        stats["dribbles_attempted"] += 1
                        stats["dribbles_successful"] += dribble_result == "success"
            # The same duel from the defender's side: the targeted
            # defender was challenging for the ball — a tackle attempt.
            # A FAILED dribble means the defender stole it: tackle won.
            defender_id = details.get("dribble_target", "")
            dinfo = roster.get(defender_id)
            if dinfo:
                dts = team_stats.get(dinfo["team"])
                dps = player_stats.get(defender_id)
                if dts is not None:
                    dts["tackles_attempted"] += 1
                if dps is not None:
                    dps["tackles_attempted"] += 1
                if dribble_result == "failed":
                    if dts is not None:
                        dts["tackles_successful"] += 1
                    if dps is not None:
                        dps["tackles_successful"] += 1

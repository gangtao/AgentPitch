// The figures of a match, counted in the browser from the ticks up to any moment: so they are there while it is
// still being played, and never tell more than the viewer has seen. tools/match-viewer.html holds an exact copy.

'use strict';

/**
 * JS port of src/api/http_server/match_stats.py::compute_match_stats.
 * Pure function: takes parsed events array + meta dict, returns stats dict.
 */
function computeMatchStats(events, meta) {
  // Build roster: { player_id: { team, name, role, number } }
  function buildRoster(key) {
    const out = {};
    for (const [teamId, teamData] of Object.entries(meta.teams || {})) {
      const players = Array.isArray(teamData)
        ? (key === 'roster' ? teamData : []) : (teamData?.[key] || []);
      for (const p of players) {
        if (p.player_id) {
          out[p.player_id] = {
            team: teamId,
            name: p.name || '',
            role: p.role || '',
            number: p.number || 0,
          };
        }
      }
    }
    return out;
  }
  const roster = buildRoster('roster');
  const bench = buildRoster('bench');

  // Team stats template
  function emptyTeam() {
    return {
      possession_pct: 50.0, goals: 0, assists: 0, shots: 0, shots_on_target: 0,
      passes_attempted: 0, tackles_attempted: 0, tackles_successful: 0,
      dribbles_attempted: 0, dribbles_successful: 0, callback_failures: 0,
      oob_corners: 0, oob_throw_ins: 0, oob_goal_kicks: 0,
      offsides: 0,
      gk_saves_caught: 0, gk_saves_parried: 0,
      // Issue #38 (IFAB Law 12): fouls, cards, penalties.
      fouls: 0, yellow_cards: 0, red_cards: 0,
      penalties_awarded: 0, penalties_scored: 0,
      xg: 0, clearances: 0, substitutions: 0, injuries: 0,
    };
  }
  // Player stats template
  function emptyPlayer(info) {
    return {
      team: info.team, role: info.role, number: info.number, name: info.name || '',
      goals: 0, assists: 0, shots: 0, shots_on_target: 0,
      passes_attempted: 0, tackles_attempted: 0, tackles_successful: 0,
      dribbles_attempted: 0, dribbles_successful: 0,
      distance_run: 0.0, offsides: 0,
      gk_saves_caught: 0, gk_saves_parried: 0,
      // Issue #38 (IFAB Law 12): fouls committed + cards, keyed per player.
      fouls: 0, yellow_cards: 0, red_cards: 0,
      callback_failures: 0,
      xg: 0, clearances: 0, injuries: 0, ticks_played: 0, started: true,
    };
  }

  const teamStats = { team_a: emptyTeam(), team_b: emptyTeam() };
  const playerStats = {};
  for (const [pid, info] of Object.entries(roster)) {
    playerStats[pid] = emptyPlayer(info);
  }

  let possA = 0, possB = 0;
  const prevPositions = {};
  // Assist chain tracking (issue #47) — mirrors match_stats.py.
  const assistState = { open_pass: null, armed: null };

  // Issue #101 — slot id → roster id of the current occupant (mirrors match_stats.py).
  const occupants = {};

  for (const tick of events) {
    for (const rec of (tick.actions || [])) {
      const sub = rec.details || {};
      if (!sub.substitution) continue;
      occupants[sub.slot] = sub.player_on;
      delete prevPositions[sub.player_on];
      if (bench[sub.player_on]) {
        roster[sub.player_on] = bench[sub.player_on];
        if (!playerStats[sub.player_on]) playerStats[sub.player_on] = emptyPlayer(bench[sub.player_on]);
        playerStats[sub.player_on].started = false;
      }
      if (teamStats[sub.team]) teamStats[sub.team].substitutions++;
    }

    // Possession
    const bp = tick.ball_possession;
    if (bp === 'team_a') possA++;
    else if (bp === 'team_b') possB++;

    // Distance run
    for (const [slot, pos] of Object.entries(tick.player_positions || {})) {
      const pid = occupants[slot] || slot;
      if (!roster[pid]) continue;
      playerStats[pid].ticks_played++;
      if (prevPositions[pid]) {
        const [px, py] = prevPositions[pid];
        playerStats[pid].distance_run += Math.hypot(pos[0] - px, pos[1] - py);
      }
      prevPositions[pid] = pos;
    }

    // Actions
    for (const rec of (tick.actions || [])) {
      _processAction(_resolveSlots(rec, occupants), teamStats, playerStats, roster, assistState);
    }
  }

  // Possession percentages
  const totalPoss = possA + possB;
  if (totalPoss > 0) {
    teamStats.team_a.possession_pct = 100.0 * possA / totalPoss;
    teamStats.team_b.possession_pct = 100.0 * possB / totalPoss;
  }
  // Round distance
  for (const ps of Object.values(playerStats)) {
    ps.distance_run = Math.round(ps.distance_run * 10) / 10;
  }

  for (const slot of ['team_a', 'team_b']) {
    const td = (meta.teams || {})[slot];
    if (td && !Array.isArray(td)) {
      teamStats[slot].team_id = td.team_id || slot;
      teamStats[slot].name = td.name || (slot === 'team_a' ? 'Home' : 'Away');
    } else {
      teamStats[slot].team_id = slot;
      teamStats[slot].name = slot === 'team_a' ? 'Home' : 'Away';
    }
  }

  return { match_id: meta.match_id || '', teams: teamStats, players: playerStats };
}

// Detail fields that hold a slot id — mirrors _SLOT_ID_FIELDS in match_stats.py.
const _SLOT_ID_FIELDS = ['scored_by', 'saved_from', 'offender_id', 'kicker_id',
  'dribble_target', 'fouled_player', 'injured_by', 'injured_player', 'deflected_from', 'last_touched_by'];

function _resolveSlots(rec, occupants) {
  const details = { ...(rec.details || {}) };
  for (const f of _SLOT_ID_FIELDS) {
    if (occupants[details[f]]) details[f] = occupants[details[f]];
  }
  return { ...rec, player_id: occupants[rec.player_id] || rec.player_id, details };
}

// Tackle results that never engaged the ball — they don't break an assist chain.
const _TACKLE_NO_OP_RESULTS = new Set(
  ['out_of_range', 'no_op_settled', 'no_op_carrier_changed', 'no_op_restart_pending']
);

// Track the pass→shot→goal chain and credit assists (issue #47). Mirrors
// _update_assist_state in src/api/http_server/match_stats.py.
function _updateAssistState(rec, st, teamStats, playerStats, roster) {
  const action = (rec.action || '').toLowerCase();
  const result = (rec.result || '').toLowerCase();
  const details = rec.details || {};

  // System restarts (offside, OOB, foul) break the chain. Penalty goals come
  // through the foul branch, so they never carry an assist.
  if (details.offside || details.out_of_bounds || details.foul) {
    st.open_pass = null; st.armed = null;
    return;
  }

  // Goal (open play) — credit the armed passer iff the armed shot belongs to
  // this scorer and the passer is a different teammate.
  const goalTeam = details.goal_scored;
  if (goalTeam) {
    const scorer = details.scored_by || '';
    const armed = st.armed;
    if (armed && armed.team === goalTeam && armed.shooter === scorer && armed.passer !== scorer) {
      const pinfo = roster[armed.passer];
      if (pinfo && pinfo.team === goalTeam) {
        const ats = teamStats[goalTeam];
        const aps = playerStats[armed.passer];
        if (ats) ats.assists++;
        if (aps) aps.assists++;
      }
    }
    st.open_pass = null; st.armed = null;
    return;
  }

  // A save means a shot missed its mark and the ball changed hands.
  if (details.goalkeeper_save === 'success' || details.goalkeeper_save === 'blocked') {
    st.open_pass = null; st.armed = null;
    return;
  }

  if (action === 'pass') {
    st.open_pass = { passer: rec.player_id || '', team: rec.team || '' };
    st.armed = null;
  } else if (action === 'shoot') {
    const shooter = rec.player_id || '';
    const team = rec.team || '';
    const op = st.open_pass;
    if (op && op.team === team && op.passer !== shooter) {
      st.armed = { shooter, passer: op.passer, team };
    } else {
      st.armed = null;
    }
    st.open_pass = null;
  } else if (action === 'clear') {
    st.open_pass = null; st.armed = null;
  } else if (action === 'tackle') {
    if (!_TACKLE_NO_OP_RESULTS.has(result) && !details.advantage && !details.whistle) {
      st.open_pass = null; st.armed = null;
    }
  } else if (action === 'move') {
    if (details.dribble_result != null && !(details.first_touch && details.dribble_result === 'success')) {
      st.open_pass = null; st.armed = null;
    }
  }
}

function _processAction(rec, teamStats, playerStats, roster, assistState) {
  if (assistState) _updateAssistState(rec, assistState, teamStats, playerStats, roster);

  const pid    = rec.player_id || '';
  const team   = rec.team || '';
  const action = (rec.action || '').toLowerCase();
  const result = (rec.result || '').toLowerCase();
  const details = rec.details || {};
  const ts = teamStats[team];
  const ps = playerStats[pid];

  // Offside (issue #31) — keyed to the OFFENDING team/player (the
  // restart_team is the opposing side that takes the free kick).
  if (details.offside) {
    const offenderId = details.offender_id || '';
    const offenderTeam = (roster[offenderId] || {}).team || '';
    const ots = teamStats[offenderTeam];
    if (ots) ots.offsides++;
    const ops = playerStats[offenderId];
    if (ops) ops.offsides++;
    return; // system record — skip other counters
  }

  // Foul (issue #38, Law 12) — fouls/cards keyed to the OFFENDING team
  // (the record is a `system` action, so derive the team from the roster);
  // penalties keyed to the fouled team (who takes the kick). Mirrors
  // src/api/http_server/match_stats.py.
  if (details.foul) {
    const offenderId = details.offender_id || '';
    const offenderTeam = (roster[offenderId] || {}).team || '';
    const ots = teamStats[offenderTeam];
    const ops = playerStats[offenderId];
    if (ots) ots.fouls++;
    if (ops) ops.fouls++;
    const card = details.card;
    if (card === 'yellow' || card === 'red') {
      if (ots) ots[`${card}_cards`]++;
      if (ops) ops[`${card}_cards`]++;
    }
    if (details.restart_type === 'penalty_kick') {
      const fts = teamStats[details.restart_team || ''];
      if (fts) {
        fts.penalties_awarded++;
        if (details.penalty_outcome === 'goal') {
          fts.penalties_scored++;
          // Converted penalty: attribute the goal here — the shared goal
          // path keys off the GK's action, unreachable for system records.
          fts.goals++;
          fts.shots_on_target++;
          const takerPs = playerStats[details.scored_by || ''];
          if (takerPs) { takerPs.goals++; takerPs.shots_on_target++; }
        }
      }
    }
    return; // foul restart: system record — skip other counters
  }

  // OOB restart — keyed to restart_team
  if (details.out_of_bounds) {
    const restartType = details.restart_type || '';
    const restartTeam = details.restart_team || '';
    const rts = teamStats[restartTeam];
    if (rts) {
      if (restartType === 'corner_kick') rts.oob_corners++;
      else if (restartType === 'throw_in') rts.oob_throw_ins++;
      else if (restartType === 'goal_kick') rts.oob_goal_kicks++;
    }
    return;
  }

  // Goal scored (recorded on GK's action)
  const goalScoredTeam = details.goal_scored;
  if (goalScoredTeam) {
    const scoringTs = teamStats[goalScoredTeam];
    if (scoringTs) { scoringTs.goals++; scoringTs.shots_on_target++; if (details.penalty) scoringTs.penalties_scored++; }
    const scorerPs = playerStats[details.scored_by || ''];
    if (scorerPs) { scorerPs.goals++; scorerPs.shots_on_target++; }
  }

  const gkSave = details.goalkeeper_save;
  if (gkSave === 'success' || gkSave === 'blocked') {
    const shooterPs = playerStats[details.saved_from || ''];
    if (shooterPs) {
      teamStats[shooterPs.team].shots_on_target++;
      shooterPs.shots_on_target++;
    }
    if (gkSave === 'success') {
      if (ts) ts.gk_saves_caught++;
      if (ps) ps.gk_saves_caught++;
    } else {
      if (ts) ts.gk_saves_parried++;
      if (ps) ps.gk_saves_parried++;
    }
  }

  // Callback failure
  if (action === 'hold' && details.fallback_substituted) {
    if (ts) ts.callback_failures++;
    if (ps) ps.callback_failures++;
  }

  if (details.injury) {
    if (ts) ts.injuries++;
    if (ps) ps.injuries++;
  }

  if (action === 'shoot') {
    if (ts) { ts.shots++; ts.xg += details.xg || 0; }
    if (ps) { ps.shots++; ps.xg += details.xg || 0; }
  } else if (action === 'clear') {
    if (ts) ts.clearances++;
    if (ps) ps.clearances++;
  } else if (action === 'pass') {
    if (ts) ts.passes_attempted++;
    if (ps) ps.passes_attempted++;
  } else if (action === 'tackle') {
    // Issue #38 follow-up — parity with match_stats.py (commit b50e042):
    // count genuine CONTESTS only. A Tackle intent can die before any
    // challenge (out_of_range, no_op_settled, no_op_carrier_changed,
    // no_op_restart_pending, or "ok" = consumed by a Phase 4 dribble
    // contest and credited via the carrier's dribble record below).
    // Counting those as attempts made tackle rates read absurdly low.
    // "Won" = carrier dispossessed: clean take (controlled) OR
    // deflection (blocked).
    if (result === 'controlled' || result === 'blocked' || result === 'failed' || result === 'foul') {
      if (ts) ts.tackles_attempted++;
      if (ps) ps.tackles_attempted++;
      if (result === 'controlled' || result === 'blocked') {
        if (ts) ts.tackles_successful++;
        if (ps) ps.tackles_successful++;
      }
    }
  } else if (action === 'move' && details.dribble_result != null) {
    // Challenged at his first touch he does not take anybody on; the duel
    // counts for the defender only.
    if (!details.first_touch) {
      for (const stats of [ts, ps]) {
        if (!stats) continue;
        stats.dribbles_attempted++;
        if (details.dribble_result === 'success') stats.dribbles_successful++;
      }
    }
    // The same duel from the defender's side: the targeted defender was
    // challenging for the ball — a tackle attempt. A FAILED dribble means
    // the defender stole it: tackle won.
    const defenderId = details.dribble_target || '';
    const dinfo = roster[defenderId];
    if (dinfo) {
      const dts = teamStats[dinfo.team];
      const dps = playerStats[defenderId];
      if (dts) dts.tackles_attempted++;
      if (dps) dps.tackles_attempted++;
      if (details.dribble_result === 'failed') {
        if (dts) dts.tackles_successful++;
        if (dps) dps.tackles_successful++;
      }
    }
  }
}

// Agent Pitch — Match Statistics Panel Module
// Fetches GET /api/match/stats and renders a team-summary + per-player table
// below the scrub bar when a completed match is viewed.
//
// Public API (window.matchStats):
//   load(matchId)  — fetch stats for matchId, show panel
//   hide()         — hide panel and toggle button
//   clear()        — reset to empty state (call on navigation away)

'use strict';

(function () {
  let _statsCache = null;
  let _visible = false;
  let _fetching = false;

  // ── Public API ────────────────────────────────────────────────────────────

  window.matchStats = {
    load(matchId) {
      _hidePanel();
      _statsCache = null;
      _visible = false;
      _showButton(matchId);
    },

    hide() {
      _hidePanel();
      _hideButton();
    },

    clear() {
      _statsCache = null;
      _visible = false;
      _fetching = false;
      _hidePanel();
      _hideButton();
    },
  };

  // ── Button wiring ─────────────────────────────────────────────────────────

  function _showButton(matchId) {
    const btn = document.getElementById('stats-toggle');
    if (!btn) return;
    btn.removeAttribute('hidden');
    btn.style.display = '';    // clear any inline style from hideAllLiveViewerDOM
    btn.classList.remove('active');
    // Re-wire click on each load to bind the current matchId
    btn.onclick = () => _toggle(matchId);
  }

  function _hideButton() {
    const btn = document.getElementById('stats-toggle');
    if (btn) {
      btn.setAttribute('hidden', '');
      btn.classList.remove('active');
      btn.onclick = null;
    }
  }

  // ── Panel toggle ──────────────────────────────────────────────────────────

  async function _toggle(matchId) {
    if (_fetching) return;  // ignore clicks while fetch is in-flight

    const panel = document.getElementById('match-stats-panel');
    const btn = document.getElementById('stats-toggle');
    if (!panel) return;

    if (_visible) {
      _hidePanel();
      if (btn) btn.classList.remove('active');
      _visible = false;
      return;
    }

    _visible = true;
    if (btn) btn.classList.add('active');
    panel.removeAttribute('hidden');
    panel.style.display = '';   // clear inline style from hideAllLiveViewerDOM
    panel.classList.add('stats-fullview');

    // Hide the field area so the stats panel fills the vacated space
    const body = document.querySelector('#section-matches .body');
    if (body) body.style.display = 'none';

    if (_statsCache) {
      _renderStats(panel, _statsCache);
      return;
    }

    _fetching = true;
    _renderLoading(panel);
    try {
      const resp = await fetch(`/api/match/stats?match_id=${encodeURIComponent(matchId)}`);
      if (resp.status === 409) {
        _renderError(panel, tr('stats.in_progress'));
        return;
      }
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      _statsCache = await resp.json();
      const at = panel.scrollTop;            // somebody has begun to read
      _renderStats(panel, _statsCache);
      panel.scrollTop = at;
    } catch (err) {
      console.error('[match-stats.js] fetch failed:', err);
      _renderError(panel, tr('stats.failed'));
    } finally {
      _fetching = false;
    }
  }

  function _hidePanel() {
    const panel = document.getElementById('match-stats-panel');
    if (panel) {
      panel.setAttribute('hidden', '');
      panel.classList.remove('stats-fullview');
    }
    // Restore the field area when leaving fullview stats
    const body = document.querySelector('#section-matches .body');
    if (body) body.style.display = '';
  }

  // ── Rendering ─────────────────────────────────────────────────────────────

  // The button that opened the panel is on the picture, which is away now: the way back is in the panel.
  const _back = () => `<button type="button" class="stats-back">${tr('stats.back')}</button>`;
  document.getElementById('match-stats-panel')?.addEventListener('click', (e) => {
    if (!e.target.closest('.stats-back')) return;
    const btn = document.getElementById('stats-toggle');
    btn?.click();
    btn?.focus();
  });

  function _renderLoading(panel) {
    _renderStats(panel, null);
  }

  function _renderError(panel, msg) {
    panel.innerHTML = `<div class="stats-panel-header">${_back()}</div><div class="stats-error">${_esc(msg)}</div>`;
  }

  /** The page; `stats` is null while the server still counts: what the picture knows is there at once. */
  function _renderStats(panel, stats) {
    const teams = stats?.teams || {};
    const players = stats?.players || {};
    const ta = teams.team_a || {};
    const tb = teams.team_b || {};

    panel.innerHTML = `
      <div class="stats-panel-header">
        ${_back()}
      </div>
      <div class="report-body">
        <div class="report"></div>
        ${stats ? `<div class="stats-panel-body">${_playerSectionHtml(players, { team_a: ta.name, team_b: tb.name })}</div>
        <details class="stats-all"><summary>${tr('stats.all')}</summary>${_teamSummaryHtml(ta, tb)}</details>`
    : `<div class="stats-loading">${tr('stats.computing')}</div>`}
      </div>
    `;
    window.matchReport?.(panel.querySelector('.report'));     // app.js: the result, the shots and who was on top
  }

  function _teamSummaryHtml(ta, tb) {
    const rows = [
      ['stats.possession',    _pct(ta.possession_pct),       _pct(tb.possession_pct)],
      ['stats.goals',         ta.goals ?? 0,                  tb.goals ?? 0],
      ['stats.assists',       ta.assists ?? 0,                tb.assists ?? 0],
      ['stats.shots',         ta.shots ?? 0,                  tb.shots ?? 0],
      ['stats.on_target', ta.shots_on_target ?? 0,      tb.shots_on_target ?? 0],
      ['stats.xg', (ta.xg ?? 0).toFixed(2),  (tb.xg ?? 0).toFixed(2)],
      ['stats.passes', ta.passes_attempted ?? 0,   tb.passes_attempted ?? 0],
      ['stats.injuries',      ta.injuries ?? 0,                tb.injuries ?? 0],
      ['stats.substitutions', ta.substitutions ?? 0,           tb.substitutions ?? 0],
      ['stats.clearances',    ta.clearances ?? 0,              tb.clearances ?? 0],
      ['stats.tackles',       ta.tackles_attempted ?? 0,       tb.tackles_attempted ?? 0],
      ['stats.tackles_won',   ta.tackles_successful ?? 0,      tb.tackles_successful ?? 0],
      ['stats.dribbles',      ta.dribbles_attempted ?? 0,      tb.dribbles_attempted ?? 0],
      ['stats.dribbles_won',  ta.dribbles_successful ?? 0,     tb.dribbles_successful ?? 0],
      ['stats.saves_held', ta.gk_saves_caught ?? 0,    tb.gk_saves_caught ?? 0],
      ['stats.saves_parried', ta.gk_saves_parried ?? 0,  tb.gk_saves_parried ?? 0],
      ['stats.corners',       ta.oob_corners ?? 0,             tb.oob_corners ?? 0],
      ['stats.throw_ins',     ta.oob_throw_ins ?? 0,           tb.oob_throw_ins ?? 0],
      ['stats.goal_kicks',    ta.oob_goal_kicks ?? 0,          tb.oob_goal_kicks ?? 0],
      ['stats.offsides',      ta.offsides ?? 0,                tb.offsides ?? 0],
      // Issue #38 (IFAB Law 12): fouls, cards, penalties.
      ['stats.fouls',         ta.fouls ?? 0,                   tb.fouls ?? 0],
      ['stats.yellow_cards',  ta.yellow_cards ?? 0,            tb.yellow_cards ?? 0],
      ['stats.red_cards',     ta.red_cards ?? 0,               tb.red_cards ?? 0],
      ['stats.penalties',
        `${ta.penalties_scored ?? 0}/${ta.penalties_awarded ?? 0}`,
        `${tb.penalties_scored ?? 0}/${tb.penalties_awarded ?? 0}`],
    ];
    // decide() failed and the player stood still: nobody needs a row of zeros about it.
    if (ta.callback_failures || tb.callback_failures) {
      rows.push(['stats.errors', ta.callback_failures ?? 0, tb.callback_failures ?? 0, true]);
    }

    const rowsHtml = rows.map(([label, aVal, bVal, isError]) => `
      <tr>
        <td>${tr(label)}</td>
        <td class="${isError ? 'val-error' : 'val-a'}">${_esc(aVal)}</td>
        <td class="${isError ? 'val-error' : 'val-b'}">${_esc(bVal)}</td>
      </tr>
    `).join('');

    return `
      <div class="stats-team-section">
        <table class="stats-team-table" aria-label="${tr('stats.team_table')}">
          <thead>
            <tr>
              <th></th>
              <th class="col-a">${_esc(ta.name ? Lang.team(ta.name) : tr('common.home'))}</th>
              <th class="col-b">${_esc(tb.name ? Lang.team(tb.name) : tr('common.away'))}</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  function _playerSectionHtml(players, teamLabels) {
    const teamAPlayers = Object.entries(players)
      .filter(([, p]) => p.team === 'team_a')
      .sort(([, a], [, b]) => a.number - b.number);
    const teamBPlayers = Object.entries(players)
      .filter(([, p]) => p.team === 'team_b')
      .sort(([, a], [, b]) => a.number - b.number);

    return `
      <div class="stats-players-section">
        <div class="stats-section-label">${tr('stats.players')}</div>
        ${_teamPlayerTableHtml('team_a', teamLabels.team_a, teamAPlayers)}
        ${_teamPlayerTableHtml('team_b', teamLabels.team_b, teamBPlayers)}
      </div>
    `;
  }

  // name (its title and meaning are texts), value of a player
  const COLUMNS = [
    ['minutes', (p, full) => (p.ticks_played == null ? '—' : Math.round(90 * p.ticks_played / full))],
    ['goals', (p) => p.goals ?? 0],
    ['assists', (p) => p.assists ?? 0],
    ['shots', (p) => p.shots ?? 0],
    ['on_target', (p) => p.shots_on_target ?? 0],
    ['passes', (p) => p.passes_attempted ?? 0],
    ['tackles', (p) => `${p.tackles_successful ?? 0}/${p.tackles_attempted ?? 0}`],
    ['dribbles', (p) => `${p.dribbles_successful ?? 0}/${p.dribbles_attempted ?? 0}`],
    ['saves', (p) => (p.role === 'GK' ? `${p.gk_saves_caught ?? 0}/${(p.gk_saves_caught ?? 0) + (p.gk_saves_parried ?? 0)}` : '—')],
    ['fouls', (p) => p.fouls ?? 0],
    ['cards', (p) => '🟨'.repeat(p.yellow_cards ?? 0) + '🟥'.repeat(p.red_cards ?? 0) || '—'],
    ['distance', (p) => (p.distance_run == null ? '—' : tr('stats.metres', { n: p.distance_run.toFixed(0) }))],
  ];
  const ERRORS = ['errors', (p) => p.callback_failures ?? 0];

  function _teamPlayerTableHtml(teamId, teamName, entries) {
    const label = teamName ? Lang.team(teamName) : tr(teamId === 'team_a' ? 'common.home' : 'common.away');
    // Issue #101: playing time scaled so that a full match reads 90.
    const full = Math.max(1, ...entries.map(([, p]) => p.ticks_played ?? 0));
    const columns = entries.some(([, p]) => p.callback_failures) ? [...COLUMNS, ERRORS] : COLUMNS;

    const rowsHtml = entries.map(([pid, p]) => {
      const number = `#${p.number || pid.split('_').pop()}`;
      const name = (p.name ? `${Lang.player(p.name, teamName)} ${number}` : number) + (p.started === false ? ' ↑' : '');
      return `
        <tr>
          <th scope="row" title="${_esc(name)}">${_esc(name)}</th>
          <td class="role-cell">${_esc(Lang.or(`squad.role_short.${p.role}`, p.role))}</td>
          ${columns.map(([, value]) => { const v = value(p, full); return `<td${v === '—' || v === 0 || v === '0/0' ? ' class="val-none"' : ''}>${v}</td>`; }).join('')}
        </tr>
      `;
    }).join('');

    return `
      <details class="stats-team-detail" open>
        <summary><span class="team-label-${teamId.slice(-1)}">${_esc(label)}</span></summary>
        <table class="stats-player-table" aria-label="${tr('stats.players_of', { team: _esc(label) })}">
          <thead>
            <tr>
              <th class="player-col">${tr('stats.player')}</th><th class="role-col">${tr('stats.role')}</th>
              ${columns.map(([name]) => `<th title="${tr(`stats.meaning.${name}`)}">${tr(`stats.column.${name}`)}</th>`).join('')}
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </details>
    `;
  }

  // ── Formatters ────────────────────────────────────────────────────────────

  function _pct(val) {
    if (val == null) return '—';
    return `${val.toFixed(1)}%`;
  }

  function _esc(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }
})();

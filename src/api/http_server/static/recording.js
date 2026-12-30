// The recording of a match, read in the browser. The format is described in
// src/match_recording.py. tools/match-viewer.html holds an exact copy of this file.

'use strict';

(function () {
  const ROUTINE = new Set(['action', 'result', 'tick', 'engine_move']);
  const isRoutine = (a) => (a.action === 'Move' || a.action === 'Hold') && a.result === 'ok'
    && Object.keys(a.details || {}).every((key) => ROUTINE.has(key));

  // What was unpacked last stays so for a while: one picture asks for the same dozen ticks hundreds of times.
  const lately = new Array(128).fill(null);
  let turn = 0;
  function keep(cell, value) {
    if (lately[turn]) lately[turn].value = null;
    lately[turn] = cell;
    turn = (turn + 1) % lately.length;
    return (cell.value = value);
  }

  // A tick with the keys of version 1. The places stay the numbers of the file
  // until somebody asks: a match of 90 minutes has more than a million of them.
  class Tick {
    #open = null;
    constructor(line, players) {
      const [x, y, height] = line.ball;
      this.tick = line.tick;
      this.ball_position = [x / 1000, y / 1000];
      this.ball_height = height / 1000;
      this.ball_possession = line.own ?? null;
      this.score = { team_a: line.score[0], team_b: line.score[1] };
      this.actions = line.more ?? [];
      this.event_type = line.event ?? null;
      this.is_key_event = line.key ?? this.event_type !== null;
      this._players = players;
      this._places = line.pos;
    }

    get player_positions() {
      this.#open = this.#open || { value: null };
      if (this.#open.value) return this.#open.value;
      const positions = {}, players = this._players, places = this._places;
      for (let i = 0; i < players.length; i++) positions[players[i]] = [places[2 * i] / 1000, places[2 * i + 1] / 1000];
      return keep(this.#open, positions);
    }
  }

  /** The same tick with more men in it: their places are put to the others when somebody asks. */
  class FullerTick {
    #tick; #more; #open = { value: null };
    constructor(tick, more) {
      for (const key of Object.keys(tick)) if (key !== 'player_positions') this[key] = tick[key];
      this.#tick = tick;
      this.#more = more;
    }

    get player_positions() { return this.#open.value || keep(this.#open, { ...this.#tick.player_positions, ...this.#more }); }
  }

  class Recording {
    constructor() {
      this.lines = 0;       // read so far
      this.match = {};      // what was known before the first tick
      this.phases = [];     // as phase_transitions in meta.json
      this.ticks = [];      // without the records that only say "he moved" or "he stood still"
      this._players = [];
    }

    /** Read more whole lines; returns how many. */
    add(text) {
      let count = 0;
      for (let from = 0; from < text.length;) {
        let to = text.indexOf('\n', from);
        if (to < 0) to = text.length;
        const source = text.slice(from, to).trim();
        from = to + 1;
        if (!source) continue;
        count++;
        const line = JSON.parse(source);
        if (line.players) this._players = line.players;
        else if (line.pos) this.ticks.push(new Tick(line, this._players));
        else if (line.phase) this.phases.push({ tick: line.phase[0], old_phase: line.phase[1], new_phase: line.phase[2] });
        else if (line.format) this.match = line.match || {};
        else {    // version 1: a whole tick
          if (line.actions) line.actions = line.actions.filter((a) => !isRoutine(a));
          this.ticks.push(line);
        }
      }
      this.lines += count;
      return count;
    }

    /** The same for a whole match: a part at a time, so that the page can draw and answer in between. */
    async take(text) {
      let count = 0;
      for (let from = 0; from < text.length;) {
        const to = text.length - from < 4e5 ? text.length : text.indexOf('\n', from + 2e5) + 1 || text.length;
        count += this.add(text.slice(from, to));
        from = to;
        if (from < text.length) await new Promise((done) => setTimeout(done));
      }
      return count;
    }
  }

  Recording.FullerTick = FullerTick;
  window.MatchRecording = Recording;
}());

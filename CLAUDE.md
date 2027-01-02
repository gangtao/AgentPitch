# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

Agent Pitch is an LLM-powered soccer simulation where each player is an AI agent that writes its own `decide()` callback in Python, JavaScript, or Rust. Strategies are written by hand or by an LLM and kept in a library; a match only plays them and never calls an LLM. All strategy code runs inside language-specific sandboxes.

## Platform only

This open-source repository holds the platform: engine, design tools, viewer. Real clubs, national teams, their tactics and recorded matches are content and live in a separate repository, which depends on this one in a pinned version. So:

- Never add real teams, players, or replays here, also not in tests, docs, or screenshots. Use invented ones.
- Nothing here may need the content. Changes to the engine that shift match statistics are checked from the content repository; the *Simulate* workflow plays those seasons here, because public machines are free. Its logs are public: never print what a tool has written.

## Commands

```bash
# Install with all sandbox backends (JS via QuickJS, WASM via Wasmtime)
make install          # pip install -e '.[all]'

# Run tests
make test             # pytest
make test-cov         # pytest --cov
pytest tests/unit/test_player_id_format.py   # run a single test file

# Start the HTTP server + browser UI (port 8765)
make serve            # agent-pitch serve --data-dir ./data

# Docker
make docker-build && make docker-up   # build + run via docker compose
make docker-image && make docker-run  # build + run standalone image
```

The CLI entry point `agent-pitch` dispatches to:
- `agent-pitch run` — play one or more matches between two teams (`--team-a`, `--team-b`, `--strategy-a`, `--strategy-b`)
- `agent-pitch serve` — start the FastAPI HTTP server
- `agent-pitch generate-strategy` — generate one strategy via LLM (used by the UI subprocess)
- `agent-pitch cup-run` / `agent-pitch league-run` — tournament orchestration

## Architecture

### Data flow (per match)

```
Two teams (squad + strategy file) and a match config → MatchConfig
  → Sandbox: compile + cache the decide() callback
  → Tick Engine: runs ticks until match ends
      each tick: GameStateManager.build_tick_snapshot()
               → Sandbox.execute() → Action
               → ActionResolutionEngine.resolve()
               → Physics3D moves players and ball
               → MatchLog records tick
  → Recording (events.jsonl.gz, written while the match runs) and result (meta.json, written last)
```

### Layer boundaries (ADR-0006)

The `src/api/` layer must **not** import from `src/foundation/`. API-layer Pydantic models (in `src/api/http_server/`) mirror `src/foundation/config_models.py` independently. Cross-layer exceptions: `src/secrets_store.py`, `src/strategy_library.py`, `src/team_library.py`, `src/tactics_library.py`, `src/tactics_pack.py`, `src/match_recording.py` and `src/tactic/` (pure file I/O, no engine code).

### Key modules

| Path | Responsibility |
|------|---------------|
| `src/foundation/action.py` | `Action` base class + `Move`, `Pass`, `Shoot`, `Clear`, `Tackle`, `Hold`, `Take`, `Substitute` frozen dataclasses returned by every `decide()`; optional `loft`, `height` and `curve` steer the ball's flight |
| `src/foundation/sandbox/` | One backend per language: `RestrictedPythonSandbox` (`.py`), `QuickJSSandbox` (`.js`), `WasmtimeSandbox` (`.rs`); `MatchSandboxes` gives each team its own |
| `src/foundation/provider_abstraction/` | `PAL` — single async `generate()` entry point for all LLM calls; adapters for OpenAI, Anthropic, Gemini |
| `src/foundation/code_generation_pipeline/` | CGP: builds prompt → calls PAL → extracts code → compiles in sandbox (retry loop) |
| `src/foundation/system_prompt_builder/` | Jinja2 templates for generation prompts |
| `src/tactics_pack.py` | Tactics packs: read and check, install, update, remove, build. `src/api/http_server/pack_cli.py` is `agent-pitch pack` |
| `src/tactic/` | Described tactics: `base.py` is the tactic every description inherits (a strategy for the sandbox), `settings.py` the one list of settings, `presets.py` formations, roles, styles, `compiler.py` turns a `.yaml` strategy into Python. `tools/tactic_check.py` measures that every setting works, `tools/ability_check.py` the same for every ability of a player; `tools/tactic_docs.py` writes the tables of `docs/tactics.md` |
| `src/team_library.py` | Teams and the strategy each one plays (`tactics_of`); `entrant()` resolves who takes part in a match, series, cup or league |
| `src/tactics_library.py` | Reads the soccer-tactics skill (`system_prompt_builder/skills/soccer-tactics/`): picks the parts that a strategy request names, and serves the tactics guide |
| `src/foundation/action_resolution_engine/` | Translates `Action` instances into physics mutations |
| `src/core/game_state_manager.py` | Holds authoritative match state; builds per-tick snapshots |
| `src/core/physics/` | 3D physics in SI units: ball flight, kick solvers, player momentum, body contact. Pure functions, no randomness |
| `src/foundation/action_resolution_engine/physics3d.py` | Connects the physics to the tick phases: kicks, contacts, headers, saves |
| `src/foundation/action_resolution_engine/set_pieces.py` | How penalties end (pure functions) |
| `src/core/player_movement_system.py` | Where a `Move` aims, and whom a carrier runs into |
| `src/orchestration/tick_engine/` | Composition root: constructs the subsystems, runs tick loop |
| `src/match_recording.py` | The format of recordings, writing and reading: `read_ticks(match_dir)` gives the ticks of any version. Nothing else opens `events.jsonl(.gz)`; `static/recording.js` is its reader for the browser |
| `src/api/http_server/app.py` | FastAPI app; spawns CLI subprocesses for strategy generation, cup-run, league-run |
| `static/team-data.js`, `team-pages.js`, `team-pitch.js`, `config-teams.js` | Design → Teams: one shape for clubs and players, the pages as HTML, the pitch, and the controller with the unsaved draft of a team |
| `static/charts.js`, `charts.css` | Bars, sliders, tables and a scatter plot for teams and players; the content repository uses copies of both files. A chart must be understood without an explanation: the value first, a comparison as one small mark on it |
| `data/global-defaults.yaml` | Default simulation constants (field size, tick rate, physics knobs) |

### How players decide

Before you change how anybody plays, read `docs/thinking.md`. Stand in the shoes of the player: what is his purpose, what does he see, what could he do, what does it cost, what does the coach want? Rules name purposes, not places; settings of a tactic are weights in a choice, not coordinates. Every change has to pass the pause test: stop a match anywhere, and one sentence says why each man is where he is. A senseless position is fixed in the way he decides, not with one more rule for that place.

### Two match viewers

`src/api/http_server/static/app.js` and `tools/match-viewer.html` are separate copies of the viewer: change both. The 3D view (`static/motion3d.js`: poses, `static/scene3d.js`: WebGL, `static/pitch3d.js`: camera and overlay) and the reader of recordings `static/recording.js` are embedded verbatim in `match-viewer.html`; `tests/unit/field_renderer/test_pitch3d.py` and `tests/unit/test_match_recording.py` fail when they differ.

### Languages

- Every text people see is in `static/lang/*.json` and shown with `tr('key')` or `data-t`; messages of the server are written with `say("code", "English")`. See `docs/design.md`, Languages. `python tools/languages.py` lists what is missing; run it with `--write` after a change of `lang.js`, a language file or `match-viewer.html`.
- The ids in strategy files, the API and logs stay English.

### Settings and prompts

- The UI has two workspaces (`PAGES` in `static/shell.js`): Design produces teams and strategies, Play only uses them. Nothing in Play may call an LLM or change a strategy, and Play has no control for a strategy: one chooses teams, and `playsHtml` in `static/entrants.js` shows what each plays.
- Game-rule settings (Play → Setup) only reach matches if they are fields of `SimulationConfig`; `MatchParams` fields come from the match config.
- A match config holds conditions only (players per side, length, pitch, seed), never teams; `src/api/http_server/match_configs.py` has the built-in ones and decides what the lists show.
- The prompt templates in `system_prompt_builder/prompt_files/` exist for Python, JavaScript and Rust. A change to the `decide()` contract touches all three, the Rust crate template, and the version pinned in the tests.

### Left and right

x grows to the right, y grows down (screen coordinates). A team's left is at small y when it attacks towards +x and at large y otherwise; side = `(y - height/2) * d`, negative = left. Squad order within a role is left to right; `formation_and_role_system._lane` mirrors it for the team that attacks towards -x, also after half-time (issue #245).

### Player ID convention (ADR-0004)

All player IDs are strings with format `"{team_id}_{index}"` — e.g. `"team_a_0"`, `"team_b_3"`. Never integers. `team_id` is always `"team_a"` or `"team_b"`.

### Sandbox multi-language support

Strategy files use their extension to select a sandbox: `.py` (always available), `.js` (requires `quickjs` optional dep), `.rs` (requires `wasmtime` optional dep — compiles Rust to WASM per match). The `[all]` extras group installs both optional backends.

### pytest layout

- `tests/unit/` — fast, no I/O, no LLM calls
- `tests/integration/` — may touch file system
- `tests/performance/` — benchmark smoke tests
- `tests/conftest.py` — shared fixtures (`all_player_ids`, `team_a_ids`, `team_b_ids`)
- `pythonpath = ["."]` is set in `pyproject.toml` so `from tests.unit.x import ...` resolves from repo root

# AgentPitch — Design & Architecture

This document describes the design principles, layer boundaries, and data flows that make up the AgentPitch simulation engine.

---

## Overview

AgentPitch is an LLM-powered soccer simulation where every player on the field is an AI agent. Each player runs a `decide()` callback inside a language-specific sandbox. You or a large language model write it, in Python, JavaScript, or Rust.

**Design time and run time are separate.** At design time teams are built and their strategies written, by hand or with an LLM. A team names the strategy it plays (`src/team_library.py`). At run time a match, series, cup, or league only plays them: one chooses teams, never a strategy, and no LLM is called and no strategy changed. To try another tactic with a team, one duplicates the team and gives the copy that strategy. The HTTP API and `agent-pitch run` still accept a strategy beside a team, for scripts and older clients; the interface does not send one. Teams and strategies on disk are the only connection between the two.

The system has four layers:

```
┌─────────────────────────────────────────────────────┐
│  API  (FastAPI HTTP server + browser UI)             │
├─────────────────────────────────────────────────────┤
│  Orchestration  (TickEngine, CLI runners)            │
├─────────────────────────────────────────────────────┤
│  Core  (GameStateManager, movement & physics)        │
├─────────────────────────────────────────────────────┤
│  Foundation  (PAL, sandboxes, CGP, actions)         │
└─────────────────────────────────────────────────────┘
```

**Hard boundary:** The API layer must not import from `src/foundation/`. API-layer Pydantic models in `src/api/http_server/` mirror `src/foundation/config_models.py` independently. The only cross-layer exceptions are `src/secrets_store.py`, `src/strategy_library.py`, `src/team_library.py`, `src/tactics_library.py`, `src/tactics_pack.py`, `src/languages.py`, and `src/tactic/` — pure file I/O with no engine code.

---

## Layers

### Foundation (`src/foundation/`)

The lowest-level abstractions shared by every other layer.

| Module | Responsibility |
|--------|---------------|
| `action.py` | Immutable frozen dataclasses: `Action`, `Move`, `Pass`, `Shoot`, `Clear`, `Tackle`, `Hold`. `Action.from_tagged()` normalises return values from JS/Rust sandboxes. |
| `config_models.py` | Pydantic v2 `MatchConfig`: frozen, strictly validated, shared across core/orchestration. |
| `provider_abstraction/` | **PAL** — single async `generate()` entry point for all LLM calls. Adapter registry for OpenAI, Anthropic, Gemini, plus an `openai_compatible` type for custom endpoints. Lazy per-`(provider, api_key)` cache and retry/backoff logic. |
| `sandbox/` | One backend per language: `RestrictedPythonSandbox` (`.py`), `QuickJSSandbox` (`.js`), `WasmtimeSandbox` (`.rs`). Backends for JS and Rust are optional extras, lazy-loaded on first use. |
| `code_generation_pipeline/` | **CGP** — finds the `decide()` code in a model's answer (`extraction.py`, used by `generate-strategy`). Its `generate_strategy()` writes strategies through PAL without the UI; no command uses it at the moment (issue #236). |
| `system_prompt_builder/` | Jinja2 templates for generation prompts. Separate template sets for Python, JavaScript, and Rust. `src/tactics_library.py` adds football knowledge from `skills/soccer-tactics/` |
| `action_resolution_engine/` | 7-phase per-tick orchestrator (see [Tick loop](#tick-loop)). Stateless — tick-local state is re-initialised on every call. |

### Core (`src/core/`)

The stateful game simulation engine.

| Module | Responsibility |
|--------|---------------|
| `game_state_manager.py` | Single source of truth for all match state (player positions, ball, score, phase, cooldowns). Builds the per-tick snapshot passed to every `decide()` call. Deterministic kickoff via hash of a seed. |
| `player_movement_system.py` | Stateless functions that apply validated `Move` actions to player positions. Calibrated to ≈10 m/s maximum speed. |
| `physics/` | 3D physics in metres and seconds: ball flight, bounce, roll and goal frame (`ball.py`), kick solvers (`kicks.py`), player inertia (`players.py`), body contact (`contact.py`). No engine state, no randomness. |
| `match_log_system.py` | Records a `TickRecord` + `ActionRecord` per player per tick. Implements a `LIVE → FINALIZED` state machine; prevents double-finalization. Hands every tick to `src/match_recording.py`, which writes it to disk at once, and keeps only the last ten. |

### Orchestration (`src/orchestration/`)

Match execution and tournament coordination.

| Module | Responsibility |
|--------|---------------|
| `tick_engine/engine.py` | Composition root. Constructs all 7 subsystems, compiles strategies for both teams, runs the main tick loop, handles phase transitions (GOAL_SCORED pause, HALF_TIME, FULL_TIME). |
| `action_resolution_engine/engine.py` | Coordinates the 7 tick phases: snapshot → action generation → validation → movement → ball actions → tackle resolution → ball physics + goal detection. |
| `cli/` | `run` (`__init__.py`), `cup_runner.py`, `league_runner.py`: schedule matches and write series and tournament results to disk. `generate_strategy.py`: writes one strategy with an LLM. |

### API (`src/api/http_server/`)

FastAPI HTTP server on port 8765 with a browser UI. The UI has two workspaces: Design (teams, strategies, models) and Play (matches, arena, cup, league, setup). `static/shell.js` lists the pages of each. The pages load nothing from other servers; the two typefaces are in `static/fonts/`, and as data in `tools/match-viewer.html`, so that an exported replay stays one file.

- Accepts match/tournament creation requests, validates them against its own independent Pydantic models, and spawns CLI subprocesses for long-running work (strategy generation, cup/league runs).
- Serves live match events over SSE for the browser viewer.
- Reads strategy library and match output files directly from disk.

---

## Data flow

Writing a strategy with an LLM (`agent-pitch generate-strategy`):

```
Request + language
        │
        ▼
  generate_strategy.py
  ┌──────────────────────────────────────────┐
  │ 1. build_generation_prompt()  [Jinja2]   │
  │ 2. call the model             [LLM call] │◄─ second try
  │ 3. extract_decide_code()      [regex]    │   (with compile error feedback)
  │ 4. Sandbox.compile()          [validate] │
  └──────────────────────────────────────────┘
        │
        ▼
  Strategy library (data/strategies/), saved from the UI
```

Playing a match (`agent-pitch run`):

```
Match config (conditions) + two teams, each with a strategy file
        │
        ▼
  Tick Engine — run_match()
  ┌──────────────────────────────────────────────────────────────┐
  │ compile phase: load strategies into sandboxes for both teams │
  │ GameStateManager.start_match()   [initialise state]          │
  │                                                              │
  │ tick loop (tick 0 … total_ticks):                            │
  │   ActionResolutionEngine.resolve_tick()                      │
  │   ├─ Phase 1  build_tick_snapshot()                          │
  │   ├─ Phase 2  Sandbox.execute() → Action per player          │
  │   │           (25 ms signal timeout; fallback → Hold)        │
  │   ├─ Phase 3  action validation (range, cooldown)            │
  │   ├─ Phase 4  movement with momentum and contacts            │
  │   ├─ Phase 5  kicks: pass, shoot, clear                      │
  │   ├─ Phase 6  tackle resolution                              │
  │   └─ Phase 7  ball flight, headers, saves, goals             │
  │   MatchLog.record_tick()                                     │
  └──────────────────────────────────────────────────────────────┘
        │
        ▼
  MatchLog.serialize() → end of data/matches/<id>/events.jsonl.gz, then meta.json
```

---

## Tick loop

The 7-phase tick structure ensures all player decisions are based on the same snapshot and that physics mutations happen in a deterministic order:

| Phase | Action |
|-------|--------|
| 1 | Collect per-player snapshots (`game_state`, `player_state`, `history`) |
| 2 | Execute `decide()` in sandbox (25 ms budget; failure → `Hold`) |
| 3 | Validate actions (range checks, cooldown enforcement) |
| 4 | Move players: `PlayerMovementSystem` turns actions into intended moves, [3D physics](#3d-physics) carries them out |
| 5 | Kick the ball (pass, shoot, clear) |
| 6 | Resolve tackles |
| 7 | Fly the ball for one tick; control, headers, blocks, saves, goals, balls out of play |

All phases read from the Phase 1 snapshot, so no player can observe another player's action in the same tick.

**Cooldown:** A single per-player cooldown timer is triggered by `Pass`, `Shoot`, `Clear`, `Tackle`, and `Pickup`. While a cooldown is active the player can only `Move` or `Hold`. `Move` and `Hold` never trigger a cooldown. A man who has the ball taken off him gets one as well, 0.6 to 0.9 s depending on his anticipation: he is on the wrong foot and can run, but not tackle back at once.

---

## Sandbox system

Every player's `decide()` callback runs inside a language-specific sandbox that enforces a strict execution budget and restricts what the code can access. The sandbox system is defined by the `Sandbox` Protocol and implemented in `src/foundation/sandbox/`.

### Dispatch

```
  .py  →  RestrictedPythonSandbox   (always available)
  .js  →  QuickJSSandbox            (requires pip install -e '.[js]')
  .rs  →  WasmtimeSandbox           (requires pip install -e '.[wasm]')
```

All three implementations satisfy the same `Sandbox` Protocol:

```python
def compile(player_id: str, source: str) -> SandboxResult   # once per match
def execute(player_id, game_state, player_state, history) -> SandboxResult  # every tick
def disable(player_id: str) -> None                          # circuit breaker
```

### SandboxResult

Every call to `compile()` or `execute()` returns a `SandboxResult`:

```python
@dataclass
class SandboxResult:
    status: ExecutionStatus
    action: Optional[Action] = None
    serialization_ms: float = 0.0   # data-prep cost (deepcopy / json / msgpack)
    execution_time_ms: float = 0.0  # runtime cost (fn call / eval / wasm)
    error_type: Optional[str] = None
    error_message: Optional[str] = None
```

`serialization_ms + execution_time_ms` is the total cost of one `execute()` call, comparable across all three sandbox types. `error_type` carries the exception class name and `error_message` its text, which is sent back to the LLM when generated code is rejected.

`ExecutionStatus` values:

| Status | Meaning |
|--------|---------|
| `SUCCESS` | Valid `Action` returned |
| `COMPILE_ERROR` | Source failed AST compile or module-body execution |
| `TIMEOUT` | Exceeded 25 ms CPU-time budget |
| `EXCEPTION` | Callback raised an exception |
| `INVALID_RETURN` | Callback returned a non-`Action` value (or generator/coroutine) |
| `DISABLED` | Circuit breaker tripped; returns `Hold()` without calling the code |

Non-`SUCCESS` results are forwarded to `FallbackHandler`, which returns `Hold()` and records a `FallbackEvent` in the match log. The circuit breaker fires after 10 consecutive timeouts and suppresses further invocations for the rest of the match.

### Per-player state

Each sandbox keeps a `_contexts` dict keyed by `player_id`. For Python this is `PlayerSandboxContext` (holds `compiled_fn`, `module_globals`, timeout counter, and disabled flag). JavaScript uses `_QuickJSPlayerContext` (holds a `quickjs.Context`). Rust uses `_WasmPlayerContext` (holds a `wasmtime.Store`, `Instance`, and memory handle). A fresh context is installed on every `compile()` call — recompile always replaces prior state.

---

### Python sandbox (RestrictedPython)

**Source:** `src/foundation/sandbox/python_sandbox.py`

`compile()` runs in two steps:

1. **AST compile** via `compile_restricted()` (Zope RestrictedPython) — rewrites attribute access, subscript, and iteration to use guard hooks so the restricted globals dict controls what the code can touch.
2. **Module-body exec** in the restricted namespace — runs module-level code (imports, class definitions, helper functions) at compile time.

If a callable `decide` symbol is not found after both steps, the result is `COMPILE_ERROR`.

`execute()` procedure:

1. **Copy** `game_state`, `player_state`, and `history` before arming the timer, by pickling (copy cost is measured separately as `serialization_ms`). All players of a tick share one `history`, so it is pickled once per tick (`shared_argument.py`); every callback still gets its own copy.
2. **Arm timer** — `signal.setitimer(ITIMER_VIRTUAL, 25 ms)` pointing at `_timeout_handler`. The budget is CPU time, so a busy host cannot cause a timeout and seeded matches stay reproducible. Garbage collection is paused for the call.
3. **Call** `compiled_fn(gs_copy, ps_copy, h_copy)`.
4. **Disarm timer** immediately in the `finally` block and restore the prior `SIGVTALRM` handler.
5. **Validate return** — must be an `Action` instance that is not a generator or coroutine.

**Timeout sentinel:** `_SandboxTimeoutError` subclasses `BaseException`, not `Exception`, so an LLM-generated `except Exception` block cannot swallow it. A second safety net catches any `_SandboxTimeoutError` that fires inside an exception handler before the `setitimer(0)` call executes.

**Restricted namespace** (`src/foundation/sandbox/namespace.py`): the `module_globals` dict exposes:

- **7 Action classes** — `Action`, `Move`, `Pass`, `Shoot`, `Clear`, `Tackle`, `Hold` — available without import.
- **28 safe builtins** — numeric (`abs`, `max`, `min`, …), sequence (`len`, `range`, `sorted`, `zip`, …), type constructors (`int`, `str`, `list`, `dict`, …), and `isinstance`. Notably absent: `__import__`, `exec`, `eval`, `compile`, `open`, `print`, `getattr`, `setattr`, `globals`, `locals`.
- **5 RestrictedPython guards** — `_getitem_`, `_getattr_`, `_getiter_`, `_write_`, `_inplacevar_` — required for any dict/list access or augmented assignment to work at all.
- Augmented assignment (`+=`, `-=`, `*=`, `/=`) is allowed; bitwise and shift variants are blocked.

A fresh namespace dict is constructed for each player so cross-player state cannot leak.

---

### JavaScript sandbox (QuickJS)

**Source:** `src/foundation/sandbox/quickjs_sandbox.py`

Uses the `quickjs` PyPI binding. Each player gets a dedicated `quickjs.Context` (V8-style isolate — no shared heap).

`compile()` evaluates a security prelude first:

```javascript
globalThis.Date = undefined;
globalThis.setTimeout = undefined;
globalThis.setInterval = undefined;
globalThis.console = undefined;
globalThis.eval = function(){ throw new Error("eval blocked"); };
globalThis.Function = function(){ throw new Error("Function blocked"); };
Object.freeze(globalThis.Math);
```

Then evaluates the user source and verifies `typeof decide === 'function'`.

`execute()` procedure:

1. **Set time limit** — `ctx.set_time_limit(25 ms)`.
2. **Serialise** arguments to a JSON string (`serialization_ms`); `history` once per tick.
3. **Call** a small wrapper, captured before the user source runs, that does `JSON.parse`, `decide`, and `JSON.stringify` inside the context.
4. **Parse** the returned JSON string and call `Action.from_tagged(tagged)` to normalise the JS object dict into a Python `Action` subclass.

Timeout is detected by checking for `"interrupted"` in the `quickjs.JSException` message. The circuit breaker increments on each timeout and disables the player after 10 consecutive occurrences.

Cross-tick persistent state is supported: variables defined in the JS module body survive across `execute()` calls because the same `quickjs.Context` is reused.

---

### Rust / WASM sandbox (Wasmtime)

**Source:** `src/foundation/sandbox/wasm_sandbox.py`

Rust strategies are compiled to `wasm32-wasip1` WebAssembly via `cargo` at match start (result cached by `sha256(source)` under `~/.cache/agent-pitch/wasm/`). The compiled `.wasm` binary is then instantiated once per player using the `wasmtime` Python binding.

**Process-wide singletons:** a single `wasmtime.Engine` (with `epoch_interruption = True`) and a daemon thread (`wasmtime-epoch-ticker`) that calls `engine.increment_epoch()` every 1 ms. This gives ~1 ms timeout granularity via `store.set_epoch_deadline(n)` armed before each `decide()` call.

**Per-player isolation:** each player gets its own `wasmtime.Store` and `Instance` with independent linear memory. No memory is shared across players.

**WASI capability:** `linker.define_wasi()` with a restrictive `WasiConfig` (no inherit, no preopen) provides the 4 standard WASI helpers (`environ_get`, `environ_sizes_get`, `fd_write`, `proc_exit`) needed by the Rust standard library, but grants zero filesystem, network, clock, or environment access.

**Deterministic randomness:** a `host.random_u64` host function backed by splitmix64 is injected. The seed is derived from the sandbox seed XOR the player ID hash, making randomness reproducible per player across identical runs.

**Required exports** from the user's Rust strategy:

| Export | Signature | Purpose |
|--------|-----------|---------|
| `alloc_buf(len) → ptr` | `i32 → i32` | Allocate input buffer in wasm memory |
| `dealloc_buf(ptr, len)` | `i32, i32 → ()` | Free buffer |
| `decide(ptr, len) → status` | `i32, i32 → i32` | Execute decide logic; 0 = success |
| `return_ptr() → ptr` | `() → i32` | Pointer to output buffer |
| `return_len() → len` | `() → i32` | Length of output buffer |

`execute()` procedure:

1. **Serialise** `(game_state, player_state, history)` to MessagePack (`serialization_ms`).
2. **Arm epoch deadline** — `store.set_epoch_deadline(timeout_ms)`.
3. **Alloc** input buffer via `alloc_buf`, write payload into wasm linear memory.
4. **Call** `decide(ptr, len)` — raises `wasmtime.Trap` on timeout or memory fault.
5. **Read** output bytes via `return_ptr` / `return_len`, then dealloc both buffers.
6. **Decode** MessagePack output and call `Action.from_tagged()`.

Timeout is detected by `"epoch"` or `"interrupt"` in the `wasmtime.Trap` message, triggering the same circuit breaker as the other sandboxes.

> **macOS note:** Wasmtime's Cranelift JIT writes RWX pages. Apple-shipped Python (Xcode CLT) runs under Hardened Runtime without the `com.apple.security.cs.allow-jit` entitlement, which causes the kernel to SIGKILL the process on first wasm execution. Use Homebrew, python.org, or pyenv-built Python.

---

### Mixed-language matches

Because the sandbox is selected per strategy file extension, team A and team B can run entirely different languages in the same match — e.g. a Python strategy versus a Rust strategy. The `TickEngine` constructs one `Sandbox` instance per team and calls `compile()` / `execute()` through the shared protocol, so the rest of the engine is language-agnostic.

---

## Provider Abstraction Layer (PAL)

```python
async def generate(
    prompt: str,
    team_id: str,
    config: MatchConfig,
    *,
    provider_type: str | None = None,
    base_url: str | None = None,
) → LLMResponse
```

Constants: temperature `1.0`, up to `20000` output tokens (OpenAI: the model's own limit; OpenAI-compatible servers: `8000`), up to 3 retry attempts with exponential backoff (1 s, 2 s).

**Adapter registry:**

| Key | Adapter | Notes |
|-----|---------|-------|
| `openai` | `OpenAIAdapter` | Standard OpenAI API |
| `anthropic` | `AnthropicAdapter` | Anthropic API |
| `gemini` | `GeminiAdapter` | Google Gemini |
| `openai_compatible` | `OpenAIAdapter` | Custom `base_url` (DeepSeek, OpenRouter, Ollama, …) |

Adapters are cached lazily per `(provider, api_key)` tuple. Retriable errors (429, 5xx, connection/timeout) trigger the backoff loop; non-retriable errors (401, 403, 404, 400) fail immediately.

LLM provider and model settings are stored outside `MatchConfig` in `<DATA_HOME>/llm-providers.yaml` and `.secrets.json`, so they can be changed from the Config UI without affecting saved match configurations.

---

## Strategy lifecycle

A strategy is a plain source file (`.py`, `.js`, or `.rs`) containing a `decide()` function. The file is prefixed with a metadata comment block when written:

```
# Provider: anthropic
# Model: claude-opus-4-7
# Generated_by: code-generation-pipeline
# Language: python
# Version: 1
```

Strategies live in `data/strategies/`, each with a `.meta.json` file that says who wrote it. Every match keeps a copy of the two strategies it played.

A strategy changes only when you edit it. Between the matches of a series, cup, or league it stays as it is.

---

## Match output files

```
data/matches/match_<id>/
├── events.jsonl.gz        # the recording: a line for every tick, written while the match runs
├── meta.json              # result, teams, conditions; written last, so it says that the match is over
├── perf.json              # how long the ticks took on this machine
├── strategy_team_a.<ext>  # snapshot of team_a's code used in this match
└── strategy_team_b.<ext>  # snapshot of team_b's code used in this match
```

### Recordings

`src/match_recording.py` is the only code that knows the format. Every tool reads a match with

```python
from src.match_recording import read_ticks

for tick in read_ticks("data/matches/match_x"):     # the directory, or the file
    tick["tick"], tick["score"], tick["ball_position"], tick["ball_height"], tick["ball_possession"]
    tick["player_positions"]["team_a_3"]            # [x, y] in metres
    tick["actions"]                                 # player_id, team, action, result, details
    tick["is_key_event"], tick["event_type"]
```

and gets the same keys whatever version wrote the file. It reads one tick after the other, so a long match needs no more memory than a short one unless the caller keeps them. `routine=False` leaves out the records that only say that a player moved or stood still, which is several times faster; statistics and viewers do that.

| `format` in `meta.json` | File | A match of 18 / 90 minutes |
|---|---|---|
| missing: version 1 | `events.jsonl`, every tick written out in full, at the end of the match | 48 / 243 MB, and 17 / 84 MB of `perf.jsonl` |
| 2 | `events.jsonl.gz`, gzipped JSON lines | 1.5 / 7.2 MB |

Two thirds of version 1 were 235 000 records of "he moved", and most of the rest were positions with 15 decimals. In version 2 such a record is one letter or nothing, and lengths are whole millimetres. The lines, as `zcat events.jsonl.gz` shows them:

```
{"format":2,"match":{…}}                   what is known before the first tick: teams, seed, pitch, length, strategies
{"players":["team_a_0",…]}                 whose positions follow, until the next such line (after a red card)
{"phase":[0,"pre_match","kick_off"]}       tick, old phase, new phase
{"tick":7,"ball":[58964,28704,0],"own":"team_a","score":[0,0],"pos":[8417,33913,…],"acts":"HMMx…","more":[{…}],"event":"pass"}
```

The head of `src/match_recording.py` explains every key. What follows from the format:

- **Written while the match runs.** The memory of a match stays the same whatever its length. After every 50 ticks a reader sees all of them, so the viewer can show a match in progress (`GET /api/match/recording?start=<lines read so far>`), whoever plays it. No `meta.json` and a recording that has not grown for a minute: the match was cut off, and what there is can be watched.
- **The same match gives the same bytes.** Nothing that depends on the clock is in `events.jsonl.gz` or `meta.json`; that is why the times of the ticks have their own file.
- **Old recordings stay as they are** and open everywhere. Nothing converts them.
- **A new version** needs a new number, a branch in `decode()`, and the same in `static/recording.js`, which `match-viewer.html` holds as a copy.

Tournament output mirrors this structure:

```
data/cups/cup_<id>/
├── cup.json               # bracket, rounds, results, winner
└── matches/<match-id>/    # standard match output per bracket match

data/leagues/league_<id>/
├── league.json            # standings, matchdays, results
└── matches/<match-id>/    # standard match output per fixture
```

---

## Languages

The app speaks the language of the browser until one is chosen at the top right. The choice stays in the browser.

**One file per language.** `static/lang/en.json` and `static/lang/zh.json` hold key → text. English is the source; a text that a language lacks is shown in English. `static/lang.js` is all there is to it: `tr('key', { name })` in scripts, `data-t="key"` in HTML, and `{"one": …, "other": …}` where a number decides the form. A text is always a whole sentence with places for names and numbers, because their order differs between languages.

| Text | English stands in | Key |
|---|---|---|
| The page | `static/lang/en.json` | as the page names it |
| Messages of the server | the code: `say("pack.no_teams", "The pack has no teams")` (`src/languages.py`) | `api.<code>` |
| Settings, roles, styles, places of a [described tactic](tactics.md) | `src/tactic/settings.py`, `presets.py`, `catalog.py` | `tactic.…`, from the id |
| The tactics guide | `skills/soccer-tactics/` | whole files, `skills/guide/<language>/` |
| Names in a [tactics pack](packs.md#other-languages) | the pack | the original name |

The API sends `detail` in English and, for messages of its own, `code` and `values`. Ids in strategy files, the API, and match logs are the same in every language, and a model always gets the English tactics.

**A new language** is a copy of `en.json` with another name, for example `de.json`, with `language.name` and `language.locale` set. `python tools/languages.py` lists what is missing, with the English text; `--write` copies the texts of the replay viewer into `tools/match-viewer.html`, which has to stay one file. The guide is optional.

**After a change of the interface**, `tests/unit/test_languages.py` fails when a language lacks a text or has one too many, when a text is not used, and when a page or script writes words that are not in the files.

Chinese characters come from the fonts of the system (PingFang SC, Microsoft YaHei, Noto Sans CJK SC); nothing is downloaded.

---

## Key design decisions

### Player ID convention

All player IDs are strings of the form `"{team_id}_{index}"` (e.g. `"team_a_0"`, `"team_b_3"`). Never integers. This is enforced by the `GameStateDict` runtime validator and checked in tests.

### API layer boundary

The `src/api/` layer must not import from `src/foundation/`. Pydantic models are duplicated independently. This prevents HTTP validation logic from coupling to engine internals and allows the API models to evolve independently (e.g. versioning, extra UI fields).

### 7-phase tick orchestration

All 7 phases read from a single snapshot built at Phase 1. This makes the tick deterministic: no player can observe a sibling's action in the same tick, and physics mutations happen in a fixed, predictable order.

### Unified cooldown

A single cooldown timer per player (ticks) replaces earlier piecemeal cooldown rules. It is triggered only by `Pass`, `Shoot`, `Clear`, `Tackle`, and `Pickup`. `Move` and `Hold` are always available. This simplifies strategy authoring and prevents degenerate pass-immediately-recollect patterns.

### External LLM settings

Provider and model are not stored in `MatchConfig`. They live in `llm-providers.yaml` and `.secrets.json`, managed by the Config UI. This means a saved match config is reproducible regardless of which LLM is currently configured, and the LLM can be swapped without touching any match or tournament definition.

### Choosing a sandbox

The sandbox backend is chosen purely by file extension. Mixed-language matches work out of the box: team A can use a Python strategy while team B uses JavaScript or Rust. Optional backends are loaded lazily so the base install (Python-only) remains lightweight.

---

## 3D physics

`action_resolution_engine/physics3d.py` connects `src/core/physics/` to the tick phases. There is no other model: every match is played in three dimensions. The 2D and the 3D view of the viewer are two pictures of the same recorded match.

| Part | Model |
|------|-------|
| Ball flight | Gravity, quadratic drag (Cd 0.22), Magnus force from spin; 10 ms steps, 2.5 ms near the goal |
| Ground contact | Restitution 0.62 and rolling deceleration 0.9 m/s² (both configurable), both inside FIFA's test ranges; friction turns skidding into rolling |
| Goal | Posts and crossbar (2.44 m) are solid; goals and balls out of play are judged at the exact crossing point |
| Over the line | The ball is out when all of it is over the line. A ball at a man's feet is up to 90 cm ahead of him, the faster he runs the further, so he puts it out before he gets there himself. The lines are no walls: a man may run up to 2 m over them |
| Kicks | A solver finds the launch speed and angle that reach the target with the real flight model, capped by the player's power |
| Players | Top speed 5.5 + 0.225 × speed rating (m/s), acceleration 4–7 m/s² by speed rating, braking 8.5 m/s² |
| Ball at the feet | `dribble.py`: a ball that rolls by itself (it slides first, then slows down by 0.9 m/s² and the air) and changes its way only when he touches it. With each touch he decides when he wants to have it again, and plays it so that it is in front of his foot then. He runs on at his own pace and meets it; a turn is made of short touches, and he brakes for it |
| Tiredness | Work grows with the square of the speed. It costs condition according to `stamina`; the break at half-time gives 8% back. Tired players are less accurate, sprint for a shorter time and are up to 15% slower |
| Taking the ball off a man | Average of strength, technique and positioning of the defender, against dribbling and speed (a take-on) or strength, dribbling and technique (a tackle) |
| Body contact | `contact.py`: discs with a mass (from `strength` and height) that meet with their momentum, see below |
| Reach in the air | Body height plus jump height from `jumping`; keepers add their arms |
| Contacts | Checked along the whole path of a tick, so fast balls cannot pass through players; opponents need time to react |
| Saves | Reaction time, dive speed, reach and shot pace decide whether the keeper gets there. Pace counts less the longer he sees the ball coming. Hard shots are pushed away more often than held, many of them behind for a corner |
| Blocks | An opponent in the way deflects a shot, which usually goes on past him; he rarely traps it. Team-mates let it pass |
| Crosses | A defender out wide near his own goal line expects the cross and blocks it, mostly behind for a corner |
| Set pieces | `set_pieces.py`: penalties. The ratings and the sides that taker and keeper choose decide whether it goes in, is saved or misses; the kick itself flies like any other |

**Body contact.** Two players touch at 0.6 m (configurable) and then exchange momentum: nearly inelastic, with a little friction of arms and shirts. Only pairs that can meet within the tick are looked at.

- *Footing.* A man on his feet is harder to move than his mass alone. How much depends on his strength; it is most when he stands and fades towards 5 m/s. A runner has little of it against a push from behind.
- *Losing it.* A sudden change of speed of about 2.8 m/s (strength 10) makes a man stumble: for 0.6 s he has 40% of his push and 60% of his duel strength. It takes a third less from behind, and half as much again for the one who ran into the other and saw it coming. 1.7 times that brings him down: he slides, lies for 1.5 s and loses the ball.
- *Fouls.* Whoever ran into an opponent within 3 m of the ball and cost him his footing may have fouled him. It is judged like a tackle: from behind and at speed more often. One who tackles the same man is judged for the tackle only.
- *The whistle.* The referee looks before he decides: 0.8 to 1.8 s after an ordinary foul, longer in the penalty area (45 fouls of real matches: 0.8 to 2.0 s, penalties about 2 s). Until then play goes on and a goal of the fouled team counts. He shows the card about two seconds after the whistle, at the spot. The ball rolls on, the nearest man fetches it and plays it to the taker (`fetches_the_ball`, `brings_the_ball`), and nobody kicks before it is there.
- *Advantage (Law 5, `advantage.py`).* Play goes on after a foul when the fouled team keeps the ball, or is clearly nearest to it, in the other half or on a break. The referee judges by what he can see, not by ratings. A serious foul, one in the penalty area, an injury or a crowd round the ball stops play at once. The fouled man may keep his feet, a strong one more often. If the ball is lost, goes out or the attack is driven back within two seconds, the foul is called back with a free kick where it happened. A yellow card is shown at the next stoppage. The recording has `advantage` (`played` on the foul, then `came` or `called_back`), `kept_his_feet`, `card_due`, and `cards` where they are shown.
- *Shielding.* From the side or behind the carrier's body is between the defender and the ball. That counts in duels and in tackles, more for the heavier and stronger man.
- *In the air.* Whoever stands where the ball comes down is in the way of the man behind him, whose header is worth up to 45% less against his equal.
- *Team-mates* give way to each other: a quarter of the push, no stumbling.

The recording says who stumbled (`knocked`: `stumble` or `down`, with `knocked_by`) and which foul was a push (`push`). Leaning into each other and the arm that holds a man off are worked out by the viewer from the positions.

**Units.** Snapshots and logs keep positions as 2-tuples and velocities in units per tick; height is a separate field (`ball.height`, `ball_height` in a recorded tick). `physics3d.py` converts.

**The engine does not play.** It applies the Laws, the physics and the ratings. Where a player runs, when he slows down, and where a pass goes are decided by his strategy alone. The engine only tells every player what he could see: positions, velocities, and the path of a loose ball (`ball.path`). It moves players itself only at a dead ball: the taker walks to the spot, opponents who are not leaving by themselves retreat 9.15 m, towards their own side of the ball, and everybody leaves the area for a penalty. Who takes the restart, whether there is a wall, and the sides at a penalty are up to the strategies.

**Players think.** How the built-in tactic decides, and how a change to it is judged, is in [How a player thinks](thinking.md).

**3D view.** Four files without a library or any image or model file, so that a bundled replay stays a single file; `tools/match-viewer.html` contains exact copies, checked by a test.

| File | What it does |
|------|--------------|
| `static/motion3d.js` | Turns the recorded ticks into poses. While a foot is on the ground it moves back under the body exactly as fast as the body goes forward, and the leg angles follow from that, so feet do not slide. Walking, jogging and running he makes recorded strides (`clips3d.js`), made longer or shorter for the man and his speed: about 2.8 steps a second at 3.5 m/s, 3.4 at 6, 4.2 at 8. Nobody was recorded faster than 5 m/s, so a sprint is the stride of 5 m/s, longer and quicker, with the heel and the knee higher. Setting off, his first steps are short and quick, with the body low and the knee driven forward; stopping hard, the foot behind him leaves the grass early and the next one comes down in front of him. Only the legs of a man who runs fast sideways or backwards come from angles that depend on the speed. Where he sets off, stops or turns sharply, and when he shoots, passes, takes a ball on the ground, tackles, or turns, starts or stops with the ball at his feet, the clip that comes nearest to the next moments of the recording is played, and how a man carries himself, tires and leans is laid over it. A clip with the ball leads the whole body by itself, and its contact is on the moment of the contact in the recording; only the foot is put right for the last centimetres, and for a high ball he leans back. Long passes, crosses and clearances out of a walk or a jog are kicks recorded at CMU. A man without the ball turns to it, looks round and is on his guard the more the nearer it is, each in his own measure and time. A shot at goal is drawn larger than men do it, with the standing foot held beside the ball, because a man is some 45 pixels tall in the television picture. Running straight on with the ball he touches it in his stride, without a clip. Headers, balls taken with thigh or chest, slides, saves, falls and celebrations are poses of their own. Without clips (`create({ clips: null })`) every step comes from the tables. The poses only picture what the engine recorded; they never change it. The flat view takes the headings from it |
| `static/clips3d.js` | The movement itself, as numbers: 169 short clips and 13 strides. Written by `tools/motion/build.py`, not by hand; where it comes from, under which licences and what was changed is in `tools/motion/clips/SOURCES.md` |
| `static/body3d.js` | The figure of the players as numbers: a man in his kit with about 15,500, 4,800 and 1,700 triangles, for near, middle and far. Written by `tools/body/build.py` from the base mesh of MakeHuman (CC0), see `tools/body/SOURCES.md` |
| `static/scene3d.js` | Draws with WebGL 2: the body, pitch, goals, ball, stands, and the shadows of the sun |
| `static/pitch3d.js` | The camera, and what is written over the picture: names, the path of the ball, the small map. The television camera (`frames()`) works out which stretch of the pitch has to be seen: the ball, where it will be in the next three seconds, whoever can be played, the goal. That gives the zoom, within the sizes that men have in broadcasts (`TALL`) |

`tools/motion/` turns the source clips into `clips3d.js`: `bones.py` puts a movement on our figure, `cycles.py` cuts even strides out of long recordings (`cycles.npz` keeps them), `cmu.py` cuts the kicks and the running strides of CMU (`cmu.npz`), `build.py` writes the file. It needs numpy; the viewer needs none of it.

The figure stands in `body3d.js` with his arms half raised and his legs apart, because skin that is bound half way bends well in both directions. `fitted` in `scene3d.js` puts the 18 bones of a pose onto it and adds nine joints that turn half as much as the two bones they lie between: knees, hips, shoulders, elbows and the neck. So `motion3d.js` knows nothing of the figure, and every movement fits it. How strong a man is, and two ways in which heads differ, are second and third places of each corner (`more`, `face`); everything painted on him (face, hair, number, folds, laces) is worked out in the shader from where a corner lies in the file.

Without WebGL 2 the view says so; the flat view always works.

**Graphics over the picture.** `static/broadcast.js` holds what they say and how they are built (goals with assists, the part of the match, formations), `static/broadcast.css` their look, `app.js` decides when they are shown. `match-viewer.html` contains exact copies of the first two, checked by a test. The formation, style and settings in the line-ups come from `strategies.<side>.tactic` in `meta.json`, which `src/tactic` (`outline`) writes for described tactics.

---

## Testing

```
tests/
├── unit/          # fast, no I/O, no LLM calls
├── integration/   # may touch filesystem
└── performance/   # benchmark smoke tests
```

`conftest.py` provides shared fixtures (`all_player_ids`, `team_a_ids`, `team_b_ids`). `_reset_adapter_cache()` is available as a test helper to clear the PAL adapter cache between cases. The sandbox circuit breaker state can be reset per-test by constructing a fresh `RestrictedPythonSandbox` instance.

Run the full suite with `make test`; coverage (≥ 80% required) with `make test-cov`.

---

## Substitutions: slots and people

A substitute takes over the **slot id** of the player they replace: when the No. 10 comes off, `team_a_10` keeps existing and now describes the new player's attributes and shirt number. Strategies assign duties by id, so the tactical role carries over without any change to `decide()`.

- `GameStateManager.occupants` maps each slot to the roster id of the person in it. Bench players have roster ids after the starters (`team_a_11`, `team_a_12`, …) and never appear in snapshots under those ids.
- Every change is logged as an action with `action: "Substitution"` and `details: {substitution, team, slot, player_off, player_on, reason}`. Statistics and the viewer resolve slots to people per tick from these records.
- `src/core/substitution_manager.py` holds the bench and the limits of Law 3. Who comes off, when and for whom is up to the strategies (`Substitute`). The manager only replaces, unasked, somebody who cannot go on. Changes are made in the tick after they were asked for, while play is stopped.

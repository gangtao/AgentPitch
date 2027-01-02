# AgentPitch

English | [简体中文](README.zh-CN.md)

[![CI](https://github.com/gangtao/AgentPitch/actions/workflows/ci.yml/badge.svg)](https://github.com/gangtao/AgentPitch/actions/workflows/ci.yml)
[![Release](https://github.com/gangtao/AgentPitch/actions/workflows/release.yml/badge.svg)](https://github.com/gangtao/AgentPitch/actions/workflows/release.yml)
[![Docker Image](https://ghcr-badge.egpl.dev/gangtao/agentpitch/latest_tag?trim=major&label=docker)](https://github.com/gangtao/AgentPitch/pkgs/container/agentpitch)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)


An LLM-powered soccer simulation where every player on the field is an AI agent. You or a large language model write the tactics as code; a match plays them out.

![A match in the 3D view](docs/imgs/match/match_3d_view.png)

## Features

- **Strategies as code.** An LLM (or you) writes one `decide()` function per team in Python, JavaScript, or Rust. It runs in a sandbox, once per player per tick.
- **3D physics.** The ball flies, curves, bounces, rolls, and hits the woodwork. Players have momentum, height, and a jump; high balls are won in the air.
- **Real match rules.** Offside, fouls and cards, set pieces, substitutions, injuries, and extra time and shootouts in cups.
- **2D and 3D match viewer.** Runs in the browser with a free camera, an event feed, and statistics. Any match exports to a single HTML file.
- **Competitions.** Single matches, arena series, cups, and leagues.
- **Tactics packs.** Import a club or a league with its tactics as one file, or pass on your own.
- **Your language.** The app, the replays, the tactics guide and the settings of tactics speak English and Simplified Chinese; another language is [one more file](docs/design.md#languages).
- **Reproducible.** The same seed, strategies, and configuration give the same match.

## The two workspaces

| Workspace | What you do there |
|---|---|
| **Design** | Build teams and players, describe their tactics or write strategies by hand or with an LLM, read the tactics guide, connect models |
| **Play** | Play matches, arena series, cups, and leagues with them; set up match configs and game rules |

## Platform and content

This repository is the platform: the engine, the design tools, and the viewer. Teams, tactics, and recorded matches are content. You make your own, or import a [tactics pack](docs/packs.md): one file with a club or a whole league, whose teams can then be chosen in every match.

```bash
agent-pitch pack install river-league-1.0.pitchpack      # or Design → Teams → Import a pack
```

In the data folder they are ordinary files:

| Content | Where |
|---|---|
| Teams with their players | `data/configs/teams/<team>.yaml` |
| Strategies | `data/strategies/<strategy>.yaml` (described), `.py`, `.js` or `.rs` (code) |

A team file names its strategy, so in a match, series, cup, or league you choose teams only. To try another tactic, duplicate a team and give the copy that strategy. Two invented 11-a-side teams and two 5-a-side teams come with the platform, and the `baseline` strategy plays for them.

## Documentation

| Doc | Description |
|-----|-------------|
| [Design & Architecture](docs/design.md) | System layers, data flow, sandbox internals, and key design decisions |
| [Matches](docs/matches.md) | Running and replaying individual matches |
| [Describing tactics](docs/tactics.md) | Formation, style, team and player settings instead of code |
| [Strategies](docs/strategies.md) | Creating, editing, and managing player strategies |
| [Tactics packs](docs/packs.md) | Importing and making packs of teams with their tactics |
| [Series](docs/arena.md) | A series of matches between two teams |
| [Cup](docs/cup.md) | Single-elimination tournament setup and bracket view |
| [League](docs/league.md) | Round-robin league setup, matchdays, and standings |
| [Teams, models and setup](docs/config.md) | Teams and players, LLM providers, match configs, and game rules |

## How it works

Each player runs a `decide(game_state, player_state, history)` callback. Writing it and playing it are separate, like design time and run time of a program:

- **Design time.** You build a team and describe its tactics in settings, or write its strategy as code, by hand or with an LLM, in Python, JavaScript, or Rust. Players and tactics belong together: the strategy gives a role to each of them.
- **Run time.** In a match, series, cup, or league, teams play their strategies. No LLM is called and no strategy changes, so a result belongs to the team and its tactics.

All strategies run inside language-specific sandboxes, without access to the host.

```
Two teams, each with a strategy, and a match config
  → Sandbox                   (compile + cache the callback)
  → Tick Engine               (runs ticks until match ends)
      each tick: build snapshot → Sandbox.execute() → Action
               → ActionResolutionEngine
               → 3D physics        (ball flight, player momentum, contacts)
               → MatchLog records tick
  → Replay and statistics
```

## Requirements

- Python 3.11+
- To generate strategies: an API key for a supported LLM provider (OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter), or a local Ollama instance. The built-in `baseline` strategy plays without one.
- For Rust strategies only: a [Rust toolchain](https://rustup.rs) with the `wasm32-wasip1` target

## Installation

```bash
# Install with all sandbox backends (JS via QuickJS, WASM via Wasmtime)
make install          # pip install -e '.[all]'

# Python-only (no JS or Rust strategies)
pip install -e .
```

## Quickstart

**Nothing installed?** Each release from v0.8.0 on has a program for macOS (Apple silicon), Windows and Linux that brings everything it needs, Python included, and works without the internet. Download it from the [releases](https://github.com/gangtao/AgentPitch/releases), unpack it, and start `agentpitch`; the browser opens by itself. The programs are not signed, so macOS and Windows ask at the first start; `README.txt` in the package says what to do. Teams, tactics and matches are kept in `AgentPitch` in your home folder. Only two things need more: models that write tactics (an API key, or a model on your computer) and strategies in Rust (the Rust compiler).

One line, without cloning anything. With Docker, the latest release:

```bash
docker run --rm -p 8765:8765 -v "$PWD/data:/app/data" ghcr.io/gangtao/agentpitch:latest
```

Or with [uv](https://docs.astral.sh/uv/), the newest version from the main branch (`--refresh` looks for a newer one than last time):

```bash
uvx --refresh --python 3.12 --from "agent-pitch[all] @ git+https://github.com/gangtao/AgentPitch" agent-pitch serve
```

Both keep teams, strategies, and matches in the folder `data` where you run them. From a checkout:

```bash
# 1. Install
make install

# 2. Start the browser UI on http://localhost:8765
make serve
```

Open `http://localhost:8765` in your browser. To see a match right away, start one under **Play → Matches** and click **Start match**. The form suggests two teams and the match config `11v11-18min`; the teams play the built-in `baseline` strategy.

To generate your own strategies, open **Design → Models** and enter the API key of your provider. The key is stored locally in `data/.secrets.json` and sent only to that provider.

Supported providers: OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter, or a local Ollama instance (no key required).

## CLI commands

| Command | Description |
|---------|-------------|
| `agent-pitch serve` | Start the FastAPI server + browser UI (port 8765) |
| `agent-pitch run` | Play one or more matches: `--config data/configs/11v11-18min.yaml --team-a red --team-b blue`, and `--season-length N` for N matches |
| `agent-pitch generate-strategy` | Generate one strategy via LLM |
| `agent-pitch cup-run` | Run a cup tournament |
| `agent-pitch league-run` | Run a league tournament |
| `agent-pitch pack` | Install, list, remove, and build [tactics packs](docs/packs.md) |
| `agent-pitch check-match` | Warn about teams that keep the ball but never shoot, or rely on one shooter |
| `agent-pitch share-shots` | Spread a strategy's shots across its attackers |

## Make targets

```bash
make install              # install locally with all sandboxes
make test                 # run the test suite
make test-cov             # run tests with coverage (≥80% required)
make serve                # start server on port 8765

make docker-build         # build via docker compose
make docker-up            # run via docker compose (port 8765)
make docker-down          # stop compose container
make docker-image         # build standalone image agent-pitch:latest
make docker-run           # run standalone image with ./data volume mapped
```

## Match Viewer (standalone)

`tools/match-viewer.html` is a self-contained HTML file that replays any saved match with no server required. Open it directly in a browser.

**Folder picker mode** — select a match directory (contains `meta.json` and the recording, `events.jsonl.gz`):

```
Open tools/match-viewer.html → click "Select Match Folder" → pick data/matches/<match_id>/
```

**Bundled mode** — embed match data into a shareable single-file HTML:

```bash
python tools/bundle_match.py data/matches/<match_id>
# → tools/match-viewer-bundled-<match_id>.html  (opens with no loader, about 2 MB for 18 minutes)
```

The bundled file needs no other server. It speaks the language of the browser, and the list at the bottom right changes it. It holds the match compressed, for browsers from 2023 on, and it does not contain the strategies, so you can share a match without giving away the tactics.

## Supported LLM providers

Edit `data/llm-providers.yaml` to select your provider and model:

| Provider | Notes |
|----------|-------|
| OpenAI | `OPENAI_API_KEY` |
| Anthropic | `ANTHROPIC_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| DeepSeek | OpenAI-compatible, `DEEPSEEK_API_KEY` |
| OpenRouter | OpenAI-compatible, `OPENROUTER_API_KEY` |
| Ollama | Local, no key required |

## Strategy languages

| Extension | Sandbox | Extra dependency |
|-----------|---------|-----------------|
| `.py` | RestrictedPython | always available |
| `.js` | QuickJS | `pip install -e '.[js]'` |
| `.rs` | Wasmtime (compiles Rust → WASM) | `pip install -e '.[wasm]'` |


## Docker

```bash
# Build and run with docker compose
make docker-build && make docker-up

# Or build and run a standalone image
make docker-image && make docker-run
```

Or run a released image without building it:

```bash
docker run -d -p 8765:8765 -v "$PWD/data:/app/data" ghcr.io/gangtao/agentpitch:latest
```

The container maps `./data` as a volume so strategies and configuration persist between runs. The image includes the Rust toolchain.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, testing, and pull request guidelines.

## Credits

The players in the 3D view, their movement and their body, are made from:

- **100STYLE** by Ian Mason, Sebastian Starke and Taku Komura ([Zenodo](https://zenodo.org/record/8127870)), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: single strides were cut out, averaged, closed to loops and put on our figure, and their length, trunk and arms were adjusted.
- **Gameplay Football** by Bastiaan Konings Schuiling, public domain (Unlicense): turns, stops, starts, shots, passes, first touches, dribbling and tackles.
- **CMU Graphics Lab Motion Capture Database**: kicks with a run-up, and the strides of jogging and running. The data used in this project was obtained from [mocap.cs.cmu.edu](http://mocap.cs.cmu.edu). The database was created with funding from NSF EIA-0196217. Changed: cut, put on our figure and mirrored; the strides averaged, closed to loops and adjusted to other speeds.
- **MakeHuman** by the MakeHuman team ([GitHub](https://github.com/makehumancommunity/makehuman)), [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/): the body of the players. Changed: builds mixed, dressed as footballers, fewer triangles ([details](tools/body/SOURCES.md)).

Details and the full list of changes: [tools/motion/clips/SOURCES.md](tools/motion/clips/SOURCES.md).

## License

Apache 2.0 — see [LICENSE](LICENSE).

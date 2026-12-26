# Strategies

A **strategy** is a file containing a single `decide()` function that every player on one team calls each simulation tick to choose their next action. The Strategies section is where you author, generate, and manage these files.

Navigate to Strategies from the left sidebar.

---

## Strategy list

![Strategy list](imgs/strategy/strategy.png)

The list shows every strategy saved in your library (`data/strategies/`). Each row displays:

| Field | Description |
|-------|-------------|
| Language badge | `PY`, `JS`, or `RS` — the sandbox the strategy runs in. |
| Name | The unique identifier used to assign this strategy to a team when starting a match. |
| Timestamp | When the strategy file was last modified. |
| Tag | `BASELINE` for the initial hand-written default; LLM-generated strategies show the provider and model. |
| Size | Line count and file size. |

Click **Edit** to open the strategy in the editor, or **Delete** to permanently remove it. Click **+ New strategy** to create one.

---

## Creating a strategy

Clicking **+ New strategy** opens the creation form with two tabs: **Blank** and **LLM**.

### Blank tab — write code manually

![Manual strategy editor](imgs/strategy/strategy_manual.png)

Use the Blank tab to write a strategy from scratch or paste in existing code.

1. Enter a **Strategy Name** — alphanumeric characters, dashes, and underscores only (e.g. `my-strategy`).
2. Choose a **Language**: Python, JavaScript, or Rust.
3. Write your `decide()` function in the editor. The editor pre-fills a minimal skeleton:

```python
"""Strategy: my-strategy"""

def decide(game_state, player_state, history):
    """Return one of: Hold(), Move(direction), Pass(target_id), Shoot(), Tackle(...)"""
    return Hold()
```

Click **Save** (or scroll down to find it) to write the file to `data/strategies/<name>.<ext>`.

### LLM tab — generate with an AI model

![LLM strategy generation](imgs/strategy/strategy_llm.png)

Use the LLM tab to ask a language model to write the strategy for you.

1. Choose a **Language** (Python, JavaScript, or Rust).
2. Write a **Prompt** describing the playing style you want — for example:
   > *Write a strategy that focuses on dribbling through the midfield and shoots from outside the penalty area.*
   Leave the prompt empty to let the model apply general best-practice tactics.

   Name formations, styles and roles, in English or Chinese: `4-3-3, high press, false nine` or `5-4-1 防守反击，自由人`. The model then also gets their description from the [tactics skill](#tactics-skill).
3. Select a **Provider** and **Model** from the dropdowns (populated from your LLM Config).
4. Click **Generating…** to start. A status bar shows the active provider and elapsed time.

The model uses the `generation.jinja2` prompt template (version and size shown under the language picker) which injects the full `decide()` API contract, field dimensions, and player attribute schema before your prompt. Once generation completes the strategy is saved automatically and you are returned to the list.

---

## Tactics skill

`src/foundation/system_prompt_builder/skills/soccer-tactics/` holds football knowledge written for programs: positions as fractions of the pitch, distances and conditions instead of slogans.

| File | Content |
|---|---|
| `SKILL.md` | Playbook: coordinates, four phases, ten rules, overview of styles, formations and roles |
| `references/formations.md` | Nine formations plus 5v5 and 7v7: slots in attack and in the block, strengths, weaknesses, choice against an opponent |
| `references/styles.md` | Possession, high press, mid-block, counter, direct, wing play, catenaccio, relational play; a table of team settings and what they mean in code |
| `references/roles.md` | 37 roles from sweeper-keeper and libero to shadow striker and false nine: where to stand, runs, passes, transitions |
| `references/principles.md` | Build-up, pass selection, movement, block, pressing, marking, transitions, cover while attacking |
| `references/set-pieces.md`, `code-patterns.md`, `evidence.md` | Set pieces; a complete example strategy; studies and articles used |

The generation prompt always contains the playbook and, for Python, the example. It adds the entries that your prompt names; a formation brings its usual roles. The evolution prompt does the same with the comment at the top of the previous strategy. The folder is an ordinary skill, so assistants that support skills can also use it when you write a strategy together with them.

## The `decide()` contract

Every strategy, regardless of language, must export a function with this exact signature:

```python
def decide(game_state, player_state, history):
    ...
```

The engine calls it once per player per tick. The function must return one of the six `Action` subclasses listed below. Any other return type — or an unhandled exception — is silently substituted with `Hold()`.

### Parameters

#### `game_state` — shared match snapshot

A dict with the following structure:

| Key | Type | Description |
|-----|------|-------------|
| `tick` | `int` | Current simulation tick number. |
| `match_time_seconds` | `float` | Elapsed match time in seconds. |
| `half` | `int` | Current half (`1` or `2`). |
| `ticks_remaining` | `int` | Ticks left in the match. |
| `score` | `{"team_a": int, "team_b": int}` | Current score. |
| `ball.position` | `(float, float)` | Ball coordinates on the field. |
| `ball.velocity` | `(float, float)` | Ball motion per tick. |
| `ball.height` | `float` | Metres above the grass, `0.0` = on the ground. |
| `ball.vertical_velocity` | `float` | Climb per tick; negative = coming down. |
| `ball.possession` | `"team_a" \| "team_b" \| None` | Which team holds possession, or `None` for a loose ball. |
| `ball.carrier_id` | `str \| None` | Player ID of the ball carrier, e.g. `"team_a_2"`, or `None`. |
| `players` | `dict[str, PlayerRecord]` | All players keyed by ID (`"{team_id}_{index}"`). Each record has `team`, `role`, `position`, `velocity` (per tick), and `has_ball`. |
| `field.width` | `float` | Pitch width in game units. |
| `field.height` | `float` | Pitch height in game units. |
| `field.team_a_goal_x` | `float` | X coordinate of Team A's goal. |
| `field.team_b_goal_x` | `float` | X coordinate of Team B's goal. |
| `field.goal_top` | `float` | Y coordinate of the top of the goal mouth. |
| `field.goal_bottom` | `float` | Y coordinate of the bottom of the goal mouth. |
| `field.crossbar_height` | `float` | Height of the crossbar in metres. |
| `restart_kicker` | `str \| None` | Player who must take the current restart (kick-off, free kick, throw-in, corner, goal kick). See [Restarts](#restarts). |
| `my_team` | `"team_a" \| "team_b"` | This player's team. |
| `my_player_id` | `str` | This player's own ID, e.g. `"team_a_0"`. |

#### `player_state` — this player's attributes

Contains the full attribute profile of the calling player: `speed`, `skill`, `strength`, `dribbling`, `passing`, `shooting`, `stamina`, `discipline`, `height_cm`, `jumping`, `heading`, the mental attributes below, `save` (GK only), `role`, `position`, `velocity`, `health`, `has_ball`, and `player_id`.

Mental attributes (1-20, blank in the team editor = derived from the others):

| Attribute | Meaning | Who uses it | Blank |
|---|---|---|---|
| `vision` | Sees passes into space and through balls | strategy | `passing` |
| `decisions` | Picks the best of his options | strategy | `skill` |
| `composure` | Accuracy with an opponent within 3 m | engine, strategy | halfway between `skill` and `discipline` |
| `anticipation` | Reacts early to passes and loose balls | engine | `skill` |
| `off_ball` | Runs, support and timing without the ball | strategy | `skill` |
| `positioning` | Marking and cover | strategy | `discipline` |
| `flair` | Now and then does something nobody expects | engine, strategy | `dribbling` |

With `flair` above 10 a kick or a trick sometimes takes the opponents by surprise: 2% of the time per point, so one in five for a player with 20. Defenders then react 0.3 s later and the goalkeeper 0.15 s; in a duel the dribbler is 30% stronger. It can still go wrong.

#### `history` — recent action log

The last 10 ticks of the whole match, oldest first. Each entry has `tick`, `ball_position`, `ball_height`, `score`, and `actions`: one record per player with `player_id`, `team`, `action`, `result`, and `details`. Filter by `player_id` to see a player's own recent actions.

### Return values — the six actions

| Action | Arguments | Description |
|--------|-----------|-------------|
| `Hold()` | — | Stay in place. With the ball: braces against tackles. Without the ball: no-op. The universal fallback. |
| `Move(dx, dy, speed)` | `dx`, `dy`: direction vector; `speed`: `0.0`–`1.0` ratio | Move in the given direction. Only direction matters; the engine normalises the vector and scales by `player.speed × speed`. |
| `Pass(target_pos, power, loft=None)` | `target_pos`: `(x, y)` field coordinate; `power`: `1`–`20`; `loft`: launch angle in degrees, `0`–`60` | Kick the ball toward a field position, just hard enough to get there; `power` is the upper limit and is capped by `player.strength`. A pass aimed at a running team-mate is played in front of them. Without `loft` the engine keeps it on the ground, or chips it when it is long or an opponent is in the lane. Accuracy degrades with low `player.passing` skill. |
| `Shoot(angle, power, height=None, curve=0.0)` | `angle`: degrees from attack direction; `power`: `1`–`20`; `height`: metres at the goal line; `curve`: `-1`–`1` | Shoot at goal. `angle=0` aims straight at the centre. Error grows with distance and low `player.shooting`. `height` defaults to about waist-high (the bar is at 2.44). `curve` bends the flight onto the same target; positive turns it from +x toward +y. |
| `Clear(angle, power)` | `angle`: degrees off straight upfield; `power`: `1`–`20` | Kick the ball long to relieve pressure. Not aimed at the goal and not counted as a shot. |
| `Tackle(target_player_id)` | `target_player_id`: opponent player ID string | Attempt to win the ball from an opponent within tackle range. Success depends on `player.strength` vs the opponent's; an invalid ID substitutes `Hold()`. |

### Restarts

When `restart_kicker` is your own ID and you have the ball, play it with `Pass`, `Shoot`, or `Clear`. `Move` is refused. After about 2 seconds the engine passes to the nearest team-mate for you.

- **Free kicks within 34 m of the goal:** the best striker of the ball nearby takes it, after about 3 seconds. The engine sends up to five of the nearest defenders to form a wall. All other players are free to move into the box or mark somebody.
- **Penalties:** the engine takes them. The player with the highest `penalty` rating shoots, everyone else but the keeper waits outside the area. After a save the ball can be loose.

### Python sandbox

`import` is not available, not even `math`. Use the built-in functions (`abs`, `min`, `max`, `sum`, `len`, `range`, `sorted`, …) and write `x ** 0.5` for a square root. Helper functions and constants can stand next to `decide()` in the file.

### Ball flight and momentum

With 3D physics on (the default, see [config](config.md)), the pitch behaves like a real one:

- **The ball** slows down in the air and on the grass, bounces, and rolls on past its target. Feet reach up to about 1.3 m, a keeper's hands up to about 2.75 m. Heads reach body height plus jump: 0.30 m + 0.025 m per point of `jumping`, so 2.35 m for a player of 180 cm with jumping 10. Anything higher flies over.
- **Aerial duels** favour reach, `strength` and `jumping`. `heading` decides how clean and accurate the header is.
- **Headers** are played by the engine: whoever wins the duel heads at goal when close to it, away from danger near their own goal, and otherwise to a team-mate.
- **Players** need more than a second to reach top speed and about 5 m to stop from it. Lower the `speed` of a `Move` before reaching the target.
- **Loose balls:** a player who runs at the ball, or for whom a pass was meant, is steered to the point where he can meet it.
- **Keepers** save by reaction time and reach: close shots into the corner are hard, long shots at the body are easy.

Strategies written for the flat model still run unchanged; the new fields and parameters are optional.

### JavaScript and Rust strategies

For JavaScript (`.js`) and Rust (`.rs`) strategies the function must return a tagged object / enum instead of a Python class instance:

```js
// JavaScript
function decide(game_state, player_state, history) {
    return { type: "Move", dx: 1.0, dy: 0.0, speed: 0.8 };
}
```

A Rust strategy is a complete crate source: input structs, the `Action` enum, memory functions, and the logic. Create a strategy with language **Rust** to start from a working template and edit its `decide_logic` function. It is compiled to WebAssembly when a match starts.

Valid `type` values: `"Hold"`, `"Move"`, `"Pass"`, `"Shoot"`, `"Clear"`, `"Tackle"`. `loft`, `height`, and `curve` are optional in JavaScript; in Rust use the `Chip` and `PlacedShot` variants for them. Malformed returns fall back to `Hold()`.

---

## Strategy storage

Strategies are stored as plain files in `data/strategies/`:

```
data/strategies/
  baseline.py          # source code
  baseline.meta.json   # provenance sidecar (provider, model, timestamps)
```

The sidecar records who created the strategy (`"manual"` or `"llm"`), which provider and model were used, the original prompt, and token usage for LLM-generated strategies. It is written automatically — you do not need to manage it by hand.

During a match, evolved copies are archived under the match log directory (`data/logs/<match-id>/strategies/`) so the full generation history is preserved for review.

---

## Spreading the shots

Strategies with a lone striker tend to send most shots through him. `agent-pitch check-match` prints a warning when one player takes more than 60% of a team's shots, and the shot-sharing guard corrects it:

```bash
agent-pitch share-shots data/strategies/*-morocco.py            # add the guard
agent-pitch share-shots --remove data/strategies/*-morocco.py   # take it out again
```

The guard wraps `decide()` and only touches attacking players near goal: creators in range shoot instead of feeding an overused striker, two attackers join the carrier in the box, and an overused shooter squares the ball instead of trying another long shot. It works for Python strategies only.

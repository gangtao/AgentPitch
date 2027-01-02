# Strategies

A **strategy** is a file containing a single `decide()` function that every player on one team calls each simulation tick to choose their next action. The Strategies section is where you author, generate, and manage these files.

Most teams need no code: they [describe their tactics](tactics.md) and inherit everything else from the base tactic. This page is about strategies as code.

Find both under **Design → Strategies**.

---

## Strategy list

![Strategy list](imgs/strategy/strategy.png)

The list shows every strategy saved in your library (`data/strategies/`). Each row displays:

| Field | Description |
|-------|-------------|
| Language badge | `PY`, `JS`, or `RS` — the sandbox the strategy runs in. |
| Name | What a described tactic calls itself; for code the unique name by which a team refers to it. |
| Played by | The teams that play this strategy. |
| Timestamp | When the strategy file was last modified. |
| Tag | `BASELINE` for the initial hand-written default; LLM-generated strategies show the provider and model. |
| Language | Described, or the programming language with the number of lines. |

Click **Edit** to open the strategy in the editor, or **Delete** to permanently remove it. Teams that play a deleted strategy cannot play until they get another one. Click **+ New strategy** to create one.

---

## Creating a strategy

Clicking **+ New strategy** opens the creation form with three tabs: **Describe it**, **Write it yourself** and **With an LLM**. A draft stays in the form while you look something up on another page.

**For the team** says who will play it. Tactics and players belong together: a strategy gives roles to certain players, so one that suits one team rarely suits another. The team plays the strategy as soon as you save it. Choose **Any team** for a strategy that only looks at positions and attributes.

### Write it yourself

![Manual strategy editor](imgs/strategy/strategy_manual.png)

Write a strategy from scratch or paste in existing code. To start from a strategy you have, open it and click **Save a copy**.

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

### With an LLM

![LLM strategy generation](imgs/strategy/strategy_llm.png)

A language model writes the strategy. Connect one first under [Design → Models](config.md#models).

1. Choose a **Language**: Python, JavaScript, or Rust.
2. Choose a **Formation**, a **Style**, and **Roles** from the [tactics guide](#tactics-guide), or leave them to the model.
3. Describe the rest in your own words, in English or Chinese, for example *Win the ball high and go straight for goal* or *左边锋内切，前腰多远射*. Formations, styles and roles that you name here are found too.
4. The line below the text says which pages of the guide the model gets.
5. Choose a **Provider** and a **Model** and click **Generate**. This takes from seconds to several minutes. You can look at other pages meanwhile.

The new strategy is compiled and called once for each player at the kick-off of an 11v11 match. If that fails, the model gets one chance to correct it. Then check the code, give it a name, and save it.

**The rest of the prompt** shows what the model gets with every request: the `decide()` contract, the physics, and the rules.

### Try it

A strategy is played by a team. The line below the name of an open strategy shows which teams play it. Choose another team in **Give it to a team** and click **Give**: from then on that team plays it. To keep the team as it is, [duplicate it](config.md#creating--editing-a-team) first and give the strategy to the copy.

**Play** in the list and **Play a match** in the editor open the form for a new match with a team that plays the strategy at home. For a more reliable comparison, let two teams play a [series](arena.md).

---

## Tactics guide

![Tactics guide](imgs/strategy/tactics_guide.png)

**Design → Guide** explains 11 formations, 8 styles, 37 roles, principles, and set pieces in terms that a program can follow, with drawings of the formations, example code, and sources. The search knows other names and Chinese ones, such as *gegenpress* or *伪9*. **Use in a new strategy** adds a formation, style, or role to the form for the LLM.

The guide is the soccer-tactics skill in `src/foundation/system_prompt_builder/skills/soccer-tactics/`:

| File | Content |
|---|---|
| `SKILL.md` | Playbook: coordinates, four phases, ten rules, overview of styles, formations and roles |
| `references/formations.md` | Nine formations plus 5v5 and 7v7: slots in attack and in the block, strengths, weaknesses, choice against an opponent |
| `references/styles.md` | Possession, high press, mid-block, counter, direct, wing play, catenaccio, relational play; a table of team settings and what they mean in code |
| `references/roles.md` | 37 roles from sweeper-keeper and libero to shadow striker and false nine: where to stand, runs, passes, transitions |
| `references/principles.md` | Build-up, pass selection, movement, block, pressing, marking, transitions, cover while attacking |
| `references/set-pieces.md`, `code-patterns.md`, `evidence.md` | Set pieces; a complete example strategy; studies and articles used |

The generation prompt always contains the playbook and, for Python, the example. It adds the entries that your prompt names; a formation brings its usual roles. The folder is an ordinary skill. **Download as a skill** in the guide gives you a zip file for assistants that support skills, so that they know the same when you write a strategy with them.

## The `decide()` contract

Every strategy, regardless of language, must export a function with this exact signature:

```python
def decide(game_state, player_state, history):
    ...
```

The engine calls it once per player per tick. The function must return one of the eight `Action` subclasses listed below. Any other return type — or an unhandled exception — is silently substituted with `Hold()`.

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
| `ball.position` | `(float, float)` | Ball coordinates on the field. At a player's feet the ball is a real one: it rolls 0.3 to 1 m from him, and his touches keep it there. |
| `ball.velocity` | `(float, float)` | Ball motion per tick. |
| `ball.height` | `float` | Metres above the grass, `0.0` = on the ground. |
| `ball.vertical_velocity` | `float` | Climb per tick; negative = coming down. |
| `ball.path` | `[(float, float, float), ...]` | Where a loose ball will be if nobody touches it: `(x, y, height)` every 2 ticks from now, up to 5 seconds. Empty while somebody has the ball. |
| `ball.possession` | `"team_a" \| "team_b" \| None` | Which team holds possession, or `None` for a loose ball. |
| `ball.carrier_id` | `str \| None` | Player ID of the ball carrier, e.g. `"team_a_2"`, or `None`. |
| `ball.in_hands` | `bool` | A keeper holds the ball in his hands: nobody can take it off him. |
| `players` | `dict[str, PlayerRecord]` | All players keyed by ID (`"{team_id}_{index}"`). Each record has `team`, `role`, `position`, `velocity` (per tick), and `has_ball`. |
| `field.width` | `float` | Pitch width in game units. |
| `field.height` | `float` | Pitch height in game units. |
| `field.team_a_goal_x` | `float` | X coordinate of Team A's goal. |
| `field.team_b_goal_x` | `float` | X coordinate of Team B's goal. |
| `field.goal_top` | `float` | Y coordinate of the top of the goal mouth. |
| `field.goal_bottom` | `float` | Y coordinate of the bottom of the goal mouth. |
| `field.crossbar_height` | `float` | Height of the crossbar in metres. |
| `restart_kicker` | `str \| None` | Player who must take the current restart (kick-off, free kick, throw-in, corner, goal kick). See [Restarts](#restarts). |
| `restart` | `dict \| None` | The same restart in full: `type`, `team`, `spot` and `taker`. |
| `substitutions` | `dict \| None` | Whom the team can bring on, only while play is stopped. See [Substitutions](#substitutions). |
| `my_team` | `"team_a" \| "team_b"` | This player's team. |
| `my_player_id` | `str` | This player's own ID, e.g. `"team_a_0"`. |

**Left and right.** x grows to the right and y grows **down**, as in the match view. A team that attacks towards larger x has its left at small y; a team that attacks towards smaller x has it at large y. The side of a point is `(y - height / 2) * d`, with `d` = +1 or -1 for the direction of attack: negative is left, positive is right. Goals and shape change ends at half-time, so a left-back stays a left-back.

#### `player_state` — this player's attributes

Contains the full attribute profile of the calling player: `speed`, `skill`, `strength`, `dribbling`, `passing`, `shooting`, `stamina`, `discipline`, `foot` (`"left"`, `"right"` or `"both"`), `height_cm`, `jumping`, `heading`, the mental attributes below, `save` (GK only), `role`, `position`, `velocity`, `health`, `has_ball`, and `player_id`.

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
| `teamwork` | Plays for the others: passes, covers, runs back | strategy | 13 |
| `temperament` | Keeps his temper, commits fewer fouls | engine | `discipline` |

`discipline` says how closely a player follows the coach. With 14 or more he does all he is told. Below that his own habits count as well, half and more with 6: a strong dribbler takes men on, a fierce one goes in hard, a forward by nature goes forward. Where the coach asks for nothing special there is nothing to disobey, and no discipline keeps a man from stopping a goal.

Every ability shows in a match: `python tools/ability_check.py` lets two teams play each other that differ in one ability only and measures whether the better one does more of what it stands for.

With `flair` above 10 a kick or a trick sometimes takes the opponents by surprise: 2% of the time per point, so one in five for a player with 20. Defenders then react 0.3 s later and the goalkeeper 0.15 s; in a duel the dribbler is 30% stronger. It can still go wrong.

#### `history` — recent action log

The last 10 ticks of the whole match, oldest first. Each entry has `tick`, `ball_position`, `ball_height`, `score`, and `actions`: one record per player with `player_id`, `team`, `action`, `result`, and `details`. Filter by `player_id` to see a player's own recent actions.

### Return values — the eight actions

| Action | Arguments | Description |
|--------|-----------|-------------|
| `Hold()` | — | Stay in place. With the ball: braces against tackles. Without the ball: no-op. The universal fallback. |
| `Move(dx, dy, speed, touch=None)` | `dx`, `dy`: direction vector; `speed`: `0.0`–`1.0` ratio; `touch`: what to do with a loose ball that reaches him, see [First touch](#ball-flight-and-momentum) | Move in the given direction, wherever that leads: the engine never corrects a position. Only direction matters; the engine normalises the vector and scales by `player.speed × speed`. |
| `Pass(target_pos, power, loft=None, curve=0.0)` | `target_pos`: `(x, y)` field coordinate; `power`: `1`–`20`; `loft`: launch angle in degrees, `0`–`60`; `curve`: `-1`–`1` | Kick the ball toward a field position, just hard enough to get there; `power` is the upper limit and is capped by his strength (7 + `strength` / 2, and 2.5 more for a ball that lies still). The ball goes where you aim: for a running team-mate, aim at where he will be. Without `loft` the engine keeps it on the ground, or chips it when it is long or an opponent is in the lane. `curve` bends the flight of a ball in the air onto the same target, see [Ball flight](#ball-flight-and-momentum). Accuracy degrades with low `player.passing` skill. |
| `Shoot(angle, power, height=None, curve=0.0)` | `angle`: degrees from attack direction; `power`: `1`–`20`; `height`: metres at the goal line; `curve`: `-1`–`1` | Shoot at goal. `angle=0` aims straight at the centre. Error grows with distance and low `player.shooting`. `height` defaults to about waist-high (the bar is at 2.44). `curve` bends the flight onto the same target; positive turns it from +x toward +y. |
| `Clear(angle, power)` | `angle`: degrees off straight upfield; `power`: `1`–`20` | Kick the ball long to relieve pressure. Not aimed at the goal and not counted as a shot. |
| `Tackle(target_player_id, force=1.0)` | `target_player_id`: opponent player ID string; `force`: `0.2` (careful) to `1.5` (everything) | Attempt to win the ball from an opponent within tackle range. Success depends on `player.strength` against the opponent's and a little on `force`; the chance of a foul grows with its square. Nothing else holds a player back in his own penalty area. An invalid ID substitutes `Hold()`. |
| `Take()` | — | Go to the dead ball and take the restart of your team. At any other time it is a `Hold()`. |
| `Substitute(on=None)` | `on`: `id` of a man on the bench; `None` sends the most suitable one | Come off, see [Substitutions](#substitutions). |

### Restarts

When `restart_kicker` is your own ID and you have the ball, play it with `Pass`, `Shoot`, or `Clear`. `Move` is refused. After 2 seconds or more (see "Dead balls take time") the engine passes to the nearest team-mate for you.

`restart["type"]` is `kick_off`, `free_kick`, `corner_kick`, `throw_in`, `goal_kick`, `penalty` or `dropped_ball`.

- **Who takes it:** the nearest player, the keeper at goal kicks, the highest `penalty` rating at penalties. If somebody of the team returns `Take()` while the ball waits, he takes it instead; of several the nearest.
- **Dead balls take time**, about a fifth of what they take in reality: a throw-in 1.5 seconds, a goal kick 5, a corner 5.5, a free kick after an offside 4.5, a penalty 7. Use it to get back into shape. After a foul the taker may play it after 2 seconds, before the others are in order. If he would rather wait until somebody is free, he returns `Hold()`: up to 6 seconds at a free kick, 6.5 at a goal kick, 5 at a throw-in (6.5 when it is far from both goals) or a corner, 2 at the others, and longer in a match of more than 18 minutes. After that the ball is played for him.
- **Free kicks within 42 m of the goal** are taken after about 8 seconds, so that both teams can take up positions: get your players back and give each attacker a marker. Opponents must stay 9.15 m away. Whoever stands nearer and is not already leaving is led out towards his own side of the ball. The engine builds no wall: a strategy that wants one sends players there. Tactics that are described do it by themselves.
- **Penalties:** everyone else but the keeper waits outside the area. The taker chooses a side with the angle of `Shoot`: more than about 5 degrees is a side, less is the middle. The keeper dives with a `Move` along his line (`dy` 1 or -1, at least half speed) or waits with `Hold()`. Ratings give the chance to score. It falls by 0.18 when the keeper guesses the side and rises by 0.18 when he goes the wrong way. Into the middle it falls by 0.25 if he waits. A taker who does not shoot within 2 seconds gets a side by chance. After a save the ball can be loose.

### Substitutions

While play is stopped and the team can still change somebody, `game_state["substitutions"]` has `left` (changes that are possible now), `used`, `windows` (stoppages left in which the team may change) and `bench`: one entry per man with `id`, `role`, `number` and his attributes. A player who returns `Substitute(on=id)` comes off for that man, who takes over his player ID and his place. All changes at one stoppage cost one window; at half-time they cost none. The taker of the restart cannot come off.

Only a player who is too badly hurt to go on is replaced without being asked, and walks off if the bench is empty. Every player decides for himself, so let all of them work out the same list and look for their own ID in it. Described tactics do this by themselves; the setting `substitutions` says when.

### Python sandbox

`import` is not available, not even `math`. Use the built-in functions (`abs`, `min`, `max`, `sum`, `len`, `range`, `sorted`, …) and write `x ** 0.5` for a square root. Helper functions and constants can stand next to `decide()` in the file.

### Ball flight and momentum

The pitch behaves like a real one:

- **The ball** slows down in the air and on the grass, bounces, and rolls on past its target. Feet reach up to about 1.3 m, a keeper's hands up to about 2.75 m. Heads reach body height plus jump: 0.30 m + 0.025 m per point of `jumping`, so 2.35 m for a player of 180 cm with jumping 10. Anything higher flies over.
- **Aerial duels** favour reach, `strength` and `jumping`. `heading` decides how clean and accurate the header is. With an opponent at his shoulder, or at the very limit of his reach, a man heads at goal less accurately than alone and in good time.
- **First touch:** `Move(dx, dy, speed, touch=...)` says what a player does at once with a loose ball that reaches him on the way, without controlling it. With `Shoot` he heads a high ball at the goal and hits a low one first time (`angle` and `height` choose the spot), with `Pass` he heads it to a place or plays a low one on first time, with `Clear` he knocks it away. That is how wall passes, lay-offs and cut-backs are played. Such a kick goes astray more than one after control: the faster and the higher the ball comes, and the more it has to go on behind him instead of back to where it came from, the worse. `passing` and `skill` (for a shot `shooting` and `skill`) and `composure` decide how well he places it, `skill` how often he hits it cleanly at all; otherwise it runs on or squirts off his foot. A ball that an opponent played he has to read first. Offside and the back-pass to the keeper count as for any other pass. The log marks the kick with `first_time`. `power` counts for kicks, not for headers. Without `touch` he controls a low ball, and with a high one he follows his instinct: a header at goal when close to it, away in front of his own goal, otherwise to a team-mate; a low ball in front of his own goal goes behind when an opponent is close.
- **Players** run at most 5.5 + 0.225 × `speed` metres per second: 7.3 with a rating of 8, 8.7 with 14 and 10 with 20. They need more than a second to reach top speed and about 5 m to stop from it. Lower the `speed` of a `Move` before reaching the target.
- **Taking a man on:** the average of `dribbling` and `speed` against that of the defender's `strength`, `skill` and `positioning`. A defender who comes in at full speed the other way has to undo his run first and loses up to 40% of his power in the duel; one who stands his ground, backs off or runs along with the carrier has it easier. So stop or cut when somebody rushes at you, and do not rush at a dribbler.
- **Loose balls:** `ball.path` shows where the ball is going. Nobody goes there unless the strategy sends him, not even the team-mate a pass was meant for.
- **Tiredness:** running costs `current_health`, a sprint far more than a jog, `stamina` decides how much of it a player feels, and only the break at half-time gives a little back. A tired player kicks, tackles and saves worse, sprints for a shorter time and loses up to 15% of his speed.
- **Kicks on the run** are inaccurate, worst of all back across the body. Slow down before a long pass.
- **Curled passes:** `Pass(..., loft=24, curve=-0.8)` gives a ball in the air side spin. It still comes down at the target, but takes a bow of up to 3 m over 38 m. The inside of the right foot turns it to the kicker's left (negative: kicked along +x it turns towards -y), that of the left foot to his right; `foot` of the player says which he has, `both` can do either. Against his foot he needs the outside of his boot and gets only a third. So a right-footed man's corner from the left swings in and one from the right swings out. The ball sets out to the other side first: curled too much away from the goal it is over the line at once.
- **Keepers** save by reaction time and reach: close shots into the corner are hard, long shots at the body are easy. Whoever still runs when the ball is struck reacts later, above all the wrong way. Coming out makes the goal smaller. In his box he takes high balls with his arms up, further aside than a header, and the ball off a dribbler's feet when it has run away from him.
- **In his hands:** a keeper who catches the ball or picks it up in his own penalty area holds it (`ball.in_hands`) and cannot be tackled. After 8 seconds the other team gets a corner. A ball that a team-mate has just kicked to him he has to play with his feet.

`loft`, `height` and `curve` are optional.

### JavaScript and Rust strategies

For JavaScript (`.js`) and Rust (`.rs`) strategies the function must return a tagged object / enum instead of a Python class instance:

```js
// JavaScript
function decide(game_state, player_state, history) {
    return { type: "Move", dx: 1.0, dy: 0.0, speed: 0.8 };
}
```

A Rust strategy is a complete crate source: input structs, the `Action` enum, memory functions, and the logic. Create a strategy with language **Rust** to start from a working template and edit its `decide_logic` function. It is compiled to WebAssembly when a match starts.

Valid `type` values: `"Hold"`, `"Move"`, `"Pass"`, `"Shoot"`, `"Clear"`, `"Tackle"`, `"Take"`, `"Substitute"`. `loft`, `height`, and `curve` are optional in JavaScript; in Rust use the `Chip`, `Curl`, `PlacedShot`, `Run` and `Challenge` variants for them and for `touch` and `force`. Malformed returns fall back to `Hold()`.

---

## Strategy storage

Strategies are stored as plain files in `data/strategies/`:

```
data/strategies/
  press.py             # source code
  press.meta.json      # provenance sidecar (provider, model, timestamps)
  baseline.yaml        # a described tactic: the base tactic, nothing changed
```

The sidecar records who created the strategy (`"manual"` or `"llm"`), which provider and model were used, the original prompt, and token usage for LLM-generated strategies. It is written automatically — you do not need to manage it by hand.

A match never changes a strategy. It keeps a copy of both strategies in its own directory (`data/matches/match_<match-id>/strategy_team_a.py`), so a replay shows what was played even if you edit the strategy later.

---

## Spreading the shots

Strategies with a lone striker tend to send most shots through him. `agent-pitch check-match` prints a warning when one player takes more than 60% of a team's shots, and the shot-sharing guard corrects it:

```bash
agent-pitch share-shots data/strategies/*-morocco.py            # add the guard
agent-pitch share-shots --remove data/strategies/*-morocco.py   # take it out again
```

The guard wraps `decide()` and only touches attacking players near goal: creators in range shoot instead of feeding an overused striker, two attackers join the carrier in the box, and an overused shooter squares the ball instead of trying another long shot. It works for Python strategies only.

# Teams, models and setup

The switch at the top chooses between two workspaces. **Design** is where you prepare: teams, strategies, models. **Play** is where matches run. The settings are on the side where you need them:

| Page | Contents |
|---|---|
| Play → Setup | [Match configs](#match-configs), [Game rules](#game-rules), [Storage](#storage) |
| Design → Teams | [Teams and players](#teams) |
| Design → Models | [LLM providers](#models) |

Changes take effect on the next match unless otherwise noted. Every form has **Discard** and **Save** buttons; use **Reset to Defaults** to restore factory values.

---

## Game rules

![Game config](imgs/config/config_game.png)

The Game rules page controls simulation physics and rules for every match. These values are loaded from `data/global-defaults.yaml` and saved back there on **Save**.

### A. Match defaults

> These values do not change matches. Tick rate, duration, field size, and seed come from the match configuration ([Match configs](#match-configs)), and the goal is always 7.32 units wide unless its YAML sets `goal_height`. Sections B to J apply to every match.

| Field | Default | Unit | Description |
|-------|---------|------|-------------|
| Tick Rate | `10` | ticks/sec | How many simulation steps run per real second. Higher values increase physics fidelity at the cost of CPU. |
| Duration | `5` | minutes | Simulated length of a match. The match clock always shows 90 minutes; see [Match length](#match-length). |
| Field Width | `100` | units | Horizontal span of the pitch. |
| Field Height | `60` | units | Vertical span of the pitch. |
| Goal Width | `7.32` | units | Distance between the posts. Stored as `goal_height` in config files, a name from the flat model. |
| Default Seed | `42` | integer | Random seed used when a match config does not specify one, ensuring reproducible results. |

### Match length

A match is simulated in fewer minutes than the 90 it stands for. At **18 minutes** the 2026 clubs produce about as many shots, fouls, corners and goals as real matches. Ball and players always move at real speed, so the number of attacks depends on the length you choose:

- **Reference Length** (`reference_minutes`, default `18`) is the length at which tiredness, injuries and fouls match a real game. In matches of another length the engine scales them: after 30 minutes players are as tired as after 18, and just as many get hurt. Set `0` to switch this off.
- Success rates (passes, shots, duels, saves) never change with the length.
- A strategy can do the same for its tempo: `tick + ticks_remaining` is the length of the match in ticks. The 2026 clubs alternate attacking phases with calm possession when a match lasts longer than 18 minutes.
- At **45 minutes** the totals are the same, and players also run, walk and pass about as much as in reality. Such a match takes 2.5 times as long to simulate.
- Matches shorter than 18 minutes have fewer chances and goals, in proportion to their length.

### B. Action mechanics

These knobs govern how player actions resolve during each tick.

| Field | Default | Unit | Description |
|-------|---------|------|-------------|
| Action Cooldown | `10` | ticks | Minimum ticks between successive actions per player (1 second at the default tick rate). |
| First Touch | `4` | ticks | Ticks a player needs after receiving or winning a loose ball before he can kick it. Never longer than the action cooldown. |
| Pass Max Deviation | `8` | units | Maximum positional error of a 25-unit pass at skill = 1. Error scales down as skill rises, and up with distance and with an opponent close to the passer. |
| Shot Max Angle | `0.3` | radians | Maximum angular deviation for a shot at minimum skill. |
| Duel Contrast | `2.5` | exponent | How strongly the better player wins tackles and dribbles. `1` = plain ratio of the ratings (18 beats 14 in 56% of duels), `2.5` = 65%. |
| Tackle Clean Share | `0.55` | fraction | Probability that a successful tackle cleanly wins the ball (vs. a loose deflection). |
| Tackle Blocked Floor | `0.15` | fraction | Minimum deflection probability even on a failed tackle. |
| Tackle Block Speed Min | `1` | u/tick | Minimum speed of a deflected ball after a blocked tackle. |

The page also exposes additional sections (C–F) for goalkeeper physics, stamina, match-flow timing, and formation snap — all scrollable below the visible area.

### C. Goalkeeper / ball physics

Controls how the goalkeeper interacts with shots and how the ball behaves on deflections.

| Field | Default | Description |
|-------|---------|-------------|
| GK Caught Share | `0.60` | Fraction of saves resulting in a clean catch (vs. a parry). |
| GK Block Speed Factor | `0.40` | Speed multiplier applied to the ball on a parried save. |
| Ball Control Range GK | `1.5` | Radius within which the GK can claim the ball. |
| Ball Control Range Outfield | `1.0` | Radius within which outfield players can claim the ball. |

### D. Stamina / health

| Field | Default | Description |
|-------|---------|-------------|
| Health Max | `100` | Maximum health/stamina for each player. |
| Health Drain Factor | `1.0` | Global multiplier on health drain per tick. Increase to make matches more physically demanding. |
| Health Floor | `0.6` | Minimum effectiveness multiplier when a player is exhausted (60% at zero stamina). |

### E. Match-flow timing

| Field | Default | Unit | Description |
|-------|---------|------|-------------|
| Goal Reset Ticks | `30` | ticks | Pause after a goal before kick-off resumes. |
| Half-time Pause Ticks | `60` | ticks | Pause at half-time before the second half begins. |
| Min Player Separation | `1.0` | units | Minimum enforced distance between players to prevent overlap. |

### F. Formation system

| Field | Default | Description |
|-------|---------|-------------|
| Formation Snap | `off` | When enabled, the engine nudges each player toward their dynamic phase-aware formation anchor each tick. Off by default — strategies fully own positioning. Turn on for a system-assisted helper. |

### G. Match rules

| Field | Default | Description |
|-------|---------|-------------|
| Offside | `on` | IFAB Law 11: a free kick when an offside player plays a pass. |
| Fouls and Cards | `on` | Challenges can be fouls: free kick, penalty, yellow or red card. |
| Foul per Tackle | `0.35` | Chance that a tackle is a foul, for a player with `offensive` 10. It grows in proportion to that rating. |
| Foul when Dribbled Past | `0.25` | Chance that a defender who has just been dribbled past brings the carrier down (3D physics). |
| Caution in own Box | `0.25` | Multiplies both chances inside the player's own penalty area. |
| Yellow Card Share | `0.20` | Share of fouls that bring a yellow card. |
| Straight Red Share | `0.006` | Share of fouls that bring a red card. Two yellow cards also send a player off. |

The defaults give about 13 fouls, 3 yellow cards and 0.3 penalties in a nine-minute match, which has about as many goals and shots as a real one. A real match has about 25-29 fouls; a shorter match cannot fit them all without spending most of its time on free kicks.

### H. Realism

![Realism settings](imgs/config/config_game_realism.png)

| Field | Default | Description |
|-------|---------|-------------|
| Defensive Shape | `on` | When a team is out of possession, players caught too far upfield are pulled back toward their own goal. The player nearest the ball is never touched. |
| Defensive Shape Strength | `0.8` | How much of a player's motion the engine may take over (0–1). |
| Walk-in Restarts | `on` | Takers of free kicks, throw-ins, corners and goal kicks run to the ball while the clock runs. Off restores the old teleport. |
| Long Shot Save Bonus | `0.5` | Extra keeper skill against long shots, ramping up from the edge of the penalty area. |
| Keeper Positioning | `on` | Keeps goalkeepers on the line between the ball and the centre of the goal instead of standing at a post. |
| 3D Physics | `on` | Simulates ball height, drag, spin, bounce and roll, headers, player momentum and reaction-based saves. Off restores the flat model with constant ball speed. |
| Crossbar Height | `2.44` | Height of the bar above the grass in metres. |
| Ball Bounce | `0.62` | Share of its vertical speed the ball keeps in a bounce. `0` = dead ball. |
| Rolling Resistance | `0.9` | Deceleration of a rolling ball in m/s². Lower = faster pitch. |
| Headers | `on` | Off: outfield players wait until a high ball drops to chest height. Keepers still use their hands. |
| Slower with the Ball | `1.0` | Scales how much of his top speed a player loses with the ball at his feet: 3% for the best dribblers, 15% for an average player, 20% for a clumsy one. `0` turns it off. |
| Risk at Speed | `1.0` | Scales how much weaker a carrier is in tackles and duels when he runs: up to 10% for the best technique, 30% for an average one. |
| Heavy Touches | `0.03` | Chance per tick that a carrier at 8 m/s pushes the ball too far and has to chase it. Lower at lower speed and with better technique. |
| Setup before a Kick | `5` | A player slows down before he shoots or passes, for at most this many ticks. He plays the ball on the run only when an opponent is on top of him. |
| Ball out of Play | `15` | Shortest time in ticks between the ball leaving the pitch and the restart. The ball flies, bounces and rolls on meanwhile. |
| Sprint Endurance | `9` | Seconds a player of stamina 10 can sprint flat out. Then he runs at 70% of his top speed until he has jogged for a while. `0` = everybody can sprint all match. |
| Error on the Run | `1.0` | Scales how much running spoils passes and shots. |

### I. Substitutions

Only teams with a `bench` make substitutions.

| Field | Default | Description |
|-------|---------|-------------|
| Substitutions | `on` | Master switch. |
| Max Substitutions | `5` | Changes per team. A player who came off cannot return, and a sent-off player cannot be replaced. |
| Substitution Windows | `3` | Stoppages in which a team may make changes. Half-time does not count. |
| Extra-time Substitution | `on` | One more change and window in extra time. |
| Fatigue Threshold | `50` | Players below this health come off at the next stoppage. |

### J. Injuries

| Severity | Performance | What happens |
|----------|-------------|--------------|
| Knock | 90% | Wears off after 150 ticks. |
| Minor | 75% | Lasts for the match. The player comes off at the next stoppage if a change is available. |
| Major | 45% | Play stops with a dropped ball. The player is replaced, or leaves the team a player short if no change is available. A keeper without a replacement stays on. |

The performance multiplier applies to shooting, passing, movement speed, ball control, dribbling, tackling and saving.

| Field | Default | Description |
|-------|---------|-------------|
| Injuries | `on` | Master switch. |
| Injury per Challenge | `0.02` | Chance that a fair challenge hurts a fresh, average player. Doubled for a careless foul, ×4 for reckless, ×8 for excessive force. Low stamina and tiredness raise it. |
| Non-contact Rate | `0.00002` | Chance per tick that a sprinting player pulls up. |
| Minor / Major Share | `0.27` / `0.10` | Severity split; the rest are knocks. |

---

## Match configs

![Match list](imgs/config/config_match.png)

This page manages named match configurations. Each configuration is a reusable preset that defines match parameters and references two teams by slug. Configurations are stored as YAML files under `data/configs/`.

Two built-in configurations ship out of the box:

| Name | Teams | Duration | Field |
|------|-------|----------|-------|
| `5v5` | Red Lions (5) vs Blue Sharks (5) | 5 min | 60 × 40 |
| `11v11` | Red Lions vs Blue Sharks | 5 min | 100 × 60 |

Click **+ New Config** to create a new one, or **Edit** to modify an existing one.

### Creating / editing a match config

![Match config form](imgs/config/config_match_glob.png)

Give the configuration a unique **Name**. Then set the match parameters:

| Field | Description |
|-------|-------------|
| Seed | Random seed for this specific config (overrides the global default). |
| Tick Rate | Ticks per second for this match. |
| Duration | Simulated minutes; see [Match length](#match-length). |
| Pitch Length | Length of the pitch, 1 unit = 1 m. |
| Pitch Width | Width of the pitch. |

### Team selection

![Team selection](imgs/config/config_match_team_selection.png)

Below the match parameters, pick the two teams that will play. **Team A** and **Team B** are dropdowns populated from the team configs managed under **Design → Teams** — pick any pair from the list. Roster sizes and per-player attributes are owned by the team configs themselves; the match config only references them by slug.

To create, edit, or delete teams, open **Design → Teams** (next section).

Click **Save** to write the configuration to disk. Click **Back to list** (top-right) to return without saving.

---

## Teams

![Teams list](imgs/config/config_teams.png)

A team is its players, their roles, and the tactics written for them. In a match, series, cup, or league you choose teams, and each plays its own tactics. Teams are stored as `data/configs/teams/<slug>.yaml`.

Four built-in teams ship out of the box. They play the `baseline` strategy:

| Slug | Display name | Size |
|------|--------------|------|
| `red` | Red Lions | 11 |
| `blue` | Blue Sharks | 11 |
| `red5` | Red Lions (5) | 5 |
| `blue5` | Blue Sharks (5) | 5 |

Each row in the list shows the name, the tactics, and the size of the squad. Use **Edit** to open the team in the editor, **Delete** to remove it (refused with an inline error if any match config still references the slug), or **+ New team** to create a new one.

### Creating / editing a team

![Teams editor](imgs/config/config_teams_edit.png)

| Field | Description |
|-------|-------------|
| Name | 1–64 character name shown in the live and replay viewers, match list, and cup pages. |
| Team ID | Filename stem. Must match `^[a-z0-9_-]+$`. Read-only when editing an existing team. |
| Home shirt / Away shirt | Shirt colors as `#rrggbb` or from the picker, both optional. When two teams would look alike, the visitors change first. Goalkeepers get their own color automatically. |
| Tactics | The strategy this team plays. A team without tactics of its own plays a strategy that is called like the team, otherwise `baseline`. |

**Write tactics for this team** opens the form for a new [strategy](strategies.md#creating-a-strategy). The model gets the squad with the roles and attributes of all players, and the team plays the strategy as soon as you save it.

Below them is the squad. The list on the left holds 5–11 starting players and up to 15 substitutes, each with his shirt number, position and the averages of his technical, physical and mental attributes. The order matters: the players of a position stand side by side **from left to right**, as the team sees it, unless the strategy places them itself. Leave the bench empty for a team that makes no changes. Click a player, or walk through the list with the arrow keys, to edit him on the right. **Remove** is disabled when only five players remain, and a note appears unless exactly one player is a goalkeeper.

Attributes go from 1 to 20. Drag the bar or type the number. A **blank** attribute is dimmed and shows the value the engine will use instead, because it follows another attribute; × makes a value blank again. A line below the attributes explains the one you point at.

| Group | Attribute (field) | Description | Blank |
|-------|-------------------|-------------|-------|
| | Name, Number | Shown above the player and on his shirt. | `Player {N}`, place in the squad |
| | Position (`role`) | GK, DEF, MID or FWD. Exactly one GK per team. | |
| Technical | Saving (`save`) | Goalkeepers only: reach and reliability. | position |
| | Technique (`skill`) | Ball control, tackling and everything without a rating of its own. | position |
| | Passing (`passing`) | Accuracy of passes, crosses and clearances. | technique |
| | Shooting (`shooting`) | Accuracy of shots. | technique |
| | Dribbling (`dribbling`) | Getting past an opponent with the ball. | position |
| | Heading (`heading`) | Clean contact and accuracy of headers. | technique |
| | Penalties (`penalty`) | Converting penalty kicks. | shooting |
| Physical | Speed (`speed`) | Top speed. | position |
| | Stamina (`stamina`) | How slowly he tires and how long he can sprint. | 10 |
| | Strength (`strength`) | Holding off opponents and winning duels. | position |
| | Jumping (`jumping`) | Jump height and aerial duels. | strength |
| | Height (`height_cm`) | 150–215 cm. Taller players reach higher balls and are heavier; a tall keeper covers more of the goal. | GK 188, DEF 184, MID 179, FWD 181 |
| Mental | Vision, Decisions, Composure, Anticipation, Off the ball, Positioning, Flair | See [mental attributes](strategies.md). | another attribute |
| | Discipline (`discipline`) | Keeps his place in the formation. | position |
| | Aggression (`offensive`) | Wins more tackles, and commits more fouls. | 10 |

"Position" means the usual value for a goalkeeper, defender, midfielder or forward (`ROLE_DEFAULTS`). The bundled teams have only a name and a position per player and rely on these.

Click **Save** to write the team to disk. Click **Back to list** (top-right) to return without saving.

---

## Models

![LLM config](imgs/config/config_llm.png)

The Models page configures the AI providers that can write strategies. Each provider panel exposes:

| Field | Description |
|-------|-------------|
| API Key | Secret key for authentication. Stored in the secrets file, never in YAML. Use **Reveal** to view, **Clear** to remove. |
| URL | Base endpoint for the provider's API. |
| Model | Which model to use for code generation (selected from a dropdown of known models). |
| Connection Test | Validates the key and endpoint with a live API call. Status shows **OK** (green), **Not tested** (amber), or an error. |

Built-in providers configured out of the box:

| Provider | Default Model | Endpoint |
|----------|--------------|----------|
| OpenAI | `gpt-4o` | `https://api.openai.com/v1` |
| Anthropic | `claude-sonnet-4-6` | `https://api.anthropic.com` |
| Gemini | `gemini-2.0-flash` | `https://generativelanguage.googleapis.com` |
| DeepSeek | `deepseek-v4-flash` | `https://api.deepseek.com` |
| OpenRouter | `ai21/jamba-large-1.7` | `https://openrouter.ai/api/v1` |
| Ollama | `qwen2.5-coder:7b` | `http://localhost:11434/v1/` (local) |

### Custom providers

![Custom provider](imgs/config/config_llm_customer_config.png)

Click **+ Add Custom Provider** at the bottom of the page to add any OpenAI-compatible endpoint (e.g. vLLM, LM Studio, Azure OpenAI). Custom providers have the same fields as built-in ones and include a **Remove** button to delete them.

API keys are resolved in this priority order: UI field → environment variable → secrets file.

---

## Storage

The Storage page shows the **data home** directory — the root folder where AgentPitch persists strategies, match configs, logs, and provider settings.

The directory is fixed when the server starts and cannot be changed here. Use `agent-pitch serve --data-dir PATH` to choose another one (default: `./data`).

# Teams, models and setup

The switch at the top chooses between two workspaces. **Design** is where you prepare: teams, strategies, models. **Play** is where matches run. The settings are on the side where you need them:

| Page | Contents |
|---|---|
| Play → Setup | [Match configs](#match-configs), [Game rules](#game-rules), [Storage](#storage) |
| Design → Teams | [Teams and players](#teams) |
| Design → Models | [LLM providers](#models) |

Changes take effect on the next match unless otherwise noted. Forms have **Discard** and **Save** buttons, which can be used when something has changed. If something is missing or out of range, the line beside them says what. Leaving a page with changes asks first. **Reset to defaults** brings back the values the game comes with.

---

## Game rules

![Game config](imgs/config/config_game.png)

The Game rules page holds what is the same in every match. **What is played** and **How it feels** are for everybody: offside, fouls and cards, headers, substitutions, injuries, how easy it is to score, how much the better man wins. The numbers behind the game are folded under **Fine tuning**, in groups. Every rule says in a sentence what it does and which value is usual; one click goes back to it, and a small square marks what you have changed. Shares are also shown in percent.

The values are loaded from `data/global-defaults.yaml` and saved back there on **Save**. The tables below list all of them with their effect, by topic.

Tick rate, length, pitch and seed are not here: they belong to the [match configs](#match-configs). The goal is 7.32 m wide unless a config sets `goal_height`.

### Match length

A match is simulated in fewer minutes than the 90 it stands for. Ball and players always move at real speed and teams play at a natural pace, so a short match has fewer of everything: at the default of **18 minutes** about a quarter of the fouls and corners and half of the shots of a real match. Only two things do not depend on the length:

- **Goals.** A match brings about as many as a real one, whatever its length, because scoring is easier the shorter it is: shots go nearer to where they were aimed, and keepers save fewer of them, above all from close range. On a small pitch chances come all the time, so shots get less help there, and none on the 60 m of the five-a-side matches. **Goals** (`goals_level`, default `1`) makes it easier or harder.
- **Tiredness and injuries.** After 18 minutes players are as tired as after 90, and as many get hurt.

What to know when you change it:

- **Reference Length** (`reference_minutes`, default `18`) is the length from which goals, tiredness and injuries are scaled. Set `0` to switch the scaling off: every shot is then as hard as the physics make it.
- To compare with real matches, compare **per minute of play**. In a real match the ball is in play for about 56 of 90 minutes, in a simulated one almost all the time.
- At **90 minutes** shots, fouls, corners and throw-ins come about as often per minute of play as in reality. Such a match takes five times as long to simulate.
- Passes, duels and fouls never depend on the length.
- A strategy sees the length as `tick + ticks_remaining`, in ticks. Described tactics slow down now and then when a match lasts longer than 18 minutes.

### Action mechanics

These knobs govern how player actions resolve during each tick.

| Field | Default | Unit | Description |
|-------|---------|------|-------------|
| Action Cooldown | `10` | ticks | Minimum ticks between successive actions per player (1 second at the default tick rate). |
| First Touch | `4` | ticks | Ticks a player needs after receiving or winning a loose ball before he can kick it. Never longer than the action cooldown. |
| Pass Max Deviation | `8` | units | Maximum positional error of a 25-unit pass at skill = 1. Error scales down as skill rises, and up with distance and with an opponent close to the passer. |
| Shot Max Angle | `0.25` | radians | Maximum angular deviation for a shot at minimum skill. |
| Duel Contrast | `2.5` | exponent | How strongly the better player wins tackles and dribbles. `1` = plain ratio of the ratings (18 beats 14 in 56% of duels), `2.5` = 65%. |
| Tackle Clean Share | `0.55` | fraction | Probability that a successful tackle cleanly wins the ball (vs. a loose deflection). |
| Tackle Blocked Floor | `0.15` | fraction | Minimum deflection probability even on a failed tackle. |
| Tackle Block Speed Min | `1` | u/tick | Minimum speed of a deflected ball after a blocked tackle. |

### Goalkeeper / ball physics

Controls how the goalkeeper interacts with shots and how the ball behaves on deflections.

| Field | Default | Description |
|-------|---------|-------------|
| GK Caught Share | `0.60` | Fraction of saves resulting in a clean catch (vs. a parry). |
| GK Block Speed Factor | `0.40` | Speed multiplier applied to the ball on a parried save. |
| Ball Control Range GK | `1.5` | Radius within which the GK can claim the ball. |
| Ball Control Range Outfield | `1.0` | Radius within which outfield players can claim the ball. |

### Stamina / health

| Field | Default | Description |
|-------|---------|-------------|
| Health Max | `100` | Condition of a fresh player. |
| Health Drain Factor | `1.0` | How tired running makes. At `1.0` a player of stamina 14 loses about 15 of 100 in a match, one of 8 about 25. `0` = nobody tires. |
| Health Floor | `0.6` | Minimum effectiveness multiplier when a player is exhausted (60% at zero stamina). |

### Match-flow timing

| Field | Default | Unit | Description |
|-------|---------|------|-------------|
| Goal Reset Ticks | `30` | ticks | Pause after a goal before kick-off resumes. |
| Half-time Pause Ticks | `60` | ticks | Pause at half-time before the second half begins. |
| Bodies Touch At | `0.6` | metres | Distance between two players at which their bodies meet and push each other (`min_player_separation`). `0` = they run through each other. |

### Match rules

| Field | Default | Description |
|-------|---------|-------------|
| Offside | `on` | IFAB Law 11: a free kick when an offside player plays a pass. |
| Fouls and Cards | `on` | Challenges can be fouls: free kick, penalty, yellow or red card. |
| Time to the Whistle | `1.2` | Seconds the referee usually looks at a foul before he whistles or lets play go on. Until then the ball is in play. `0` whistles at once. |
| Foul per Tackle | `0.13` | Chance that an ordinary tackle is a foul, for a player with `offensive` 10 and usual force. It grows in proportion to that rating and to the square of the `force` his strategy chooses, and it is up to three times as high from behind and at speed, and less than half from the front. |
| Foul when Dribbled Past | `0.14` | Chance that a defender who tackled and was dribbled past brings the carrier down; it depends on the challenge in the same way. One who did not tackle hardly ever does. |
| Yellow Card Share | `0.18` | Share of fouls that bring a yellow card. |
| Straight Red Share | `0.006` | Share of fouls that bring a red card. Two yellow cards also send a player off. |

Whether a challenge is a foul depends on how it is made: most of all from behind, at speed and from too far away, seldom by a man who stands in the way. A player who runs into an opponent near the ball and makes him stumble or fall can be penalised in the same way; shoulder to shoulder seldom is. With these defaults an 18-minute match has about nine fouls and one or two yellow cards, a little more per minute of play than a real one.

### Realism

![Realism settings](imgs/config/config_game_realism.png)

| Field | Default | Description |
|-------|---------|-------------|
| Walk-in Restarts | `on` | Takers of free kicks, throw-ins, corners and goal kicks run to the ball while the clock runs. Off restores the old teleport. |
| Crossbar Height | `2.44` | Height of the bar above the grass in metres. |
| Ball Bounce | `0.62` | Share of its vertical speed the ball keeps in a bounce. `0` = dead ball. |
| Rolling Resistance | `0.9` | Deceleration of a rolling ball in m/s². Lower = faster pitch. |
| Headers | `on` | Off: outfield players wait until a high ball drops to chest height. Keepers still use their hands. |
| Slower with the Ball | `1.0` | Scales how much of his top speed a player loses with the ball at his feet: 3% for the best dribblers, 15% for an average player, 20% for a clumsy one. `0` turns it off. |
| Risk at Speed | `1.0` | Scales how much weaker a carrier is in tackles and duels when he runs: up to 10% for the best technique, 30% for an average one. |
| Heavy Touches | `0.03` | Chance per tick that a carrier at 8 m/s pushes the ball too far and has to chase it. Lower at lower speed and with better technique. |
| Ball out of Play | `15` | Shortest time in ticks between the ball leaving the pitch and the restart; corners and goal kicks take about 5 seconds in any case, unless this is 0. The ball flies, bounces and rolls on meanwhile. |
| Sprint Endurance | `9` | Seconds a player of stamina 10 can sprint flat out. Then he runs at 70% of his top speed until he has jogged for a while. `0` = everybody can sprint all match. |
| Error on the Run | `1.0` | Scales how much running spoils passes and shots. |

### Substitutions

Only teams with a `bench` make substitutions.

| Field | Default | Description |
|-------|---------|-------------|
| Substitutions | `on` | Master switch. |
| Max Substitutions | `5` | Changes per team. A player who came off cannot return, and a sent-off player cannot be replaced. |
| Substitution Windows | `3` | Stoppages in which a team may make changes. Half-time does not count. |
| Extra-time Substitution | `on` | One more change and window in extra time. |

### Injuries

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

A match config holds the **conditions** of a match: how many players a side has, how long it lasts, and the pitch. It does not say who plays. Teams are chosen when a [match](matches.md), [series](arena.md), [cup](cup.md), or [league](league.md) starts, and only teams that start with that number of players are offered. Configs are stored as `data/configs/<name>.yaml`.

These come with Agent Pitch. Their names say what they are:

| Name | Players | Length | Pitch |
|------|---------|--------|-------|
| `11v11-18min` | 11 against 11 | 18 minutes | 105 × 68 m |
| `11v11-90min` | 11 against 11 | 90 minutes | 105 × 68 m |
| `5v5-18min` | 5 against 5 | 18 minutes | 60 × 40 m |

`11v11-18min` is the usual one. A match of 90 minutes takes five times as long to play, some minutes, and its recording takes about 300 MB on the disk.

Click **+ New config** to create one, or **Edit** to change one.

### Creating / editing a match config

![Match config form](imgs/config/config_match_glob.png)

A new config gets a **Name** made from its values, such as `7v7-20min`, until you type another one.

| Field | Description |
|-------|-------------|
| Players per side | 5 to 11. A team can play if it starts with exactly this many players; substitutes do not count. |
| Duration | Simulated minutes; see [Match length](#match-length). |
| Pitch length, width | In metres. |
| Tick rate | Ticks per second. |
| Seed | The seed of a match for which you choose none. |

Click **Save** to write the config to disk, or **Save as…** beside its name for another copy. **Back to list** at the top right returns without saving.

### Configs from older versions and from packs

Before, a config also named two teams, and the number of players followed from them. Such files still open and play, and matches, series, cups, and leagues that were played with them are not touched. In the interface the two teams count for nothing but the number of players. Saving the config there writes it without teams.

Two kinds of files are left out of the lists, because you have not made them and the configs above do their work:

- a config from a [tactics pack](packs.md) with the same players, length, tick rate, and pitch as one of the three above (the seed may differ),
- `11v11` and `5v5`, which older versions brought, as long as you have not changed them. (The pitch of `11v11` was 100 × 60 m.)

Nothing is deleted. The files stay in `data/configs/` and work by their name, in the API and with `agent-pitch run --config`. A config that you made or changed is always in the list.

### On the command line

```bash
agent-pitch run --config data/configs/11v11-18min.yaml --team-a red --team-b blue
```

A file that names teams itself (`team_a: red` and `team_b: blue` beside `match:`) needs neither option.

---

## Teams

![Teams list](imgs/config/config_teams.png)

A team is its players, their roles, and the tactics written for them. In a match, series, cup, or league you choose teams, and each plays its own strategy. Teams are stored as `data/configs/teams/<slug>.yaml`.

Four built-in teams ship out of the box. They play the `baseline` strategy:

| Slug | Display name | Size |
|------|--------------|------|
| `red` | Red Lions | 11 |
| `blue` | Blue Sharks | 11 |
| `red5` | Red Lions (5) | 5 |
| `blue5` | Blue Sharks (5) | 5 |

The page lists the installed [packs](packs.md) and your own teams. Click one to open it. **+ New team** creates a team, **Import a pack** brings teams that somebody else has made.

### Looking at teams

![A team](imgs/config/config_team.png)

| Page | Shows |
|---|---|
| A pack | All its teams in a table: how strong they are in each line, or how they play. Click a heading to sort. |
| A team | The eleven on the pitch. Beside it: how strong it is in each line, next to the mean of its pack, what it does better and worse than the others and who matters (**Overview**); everybody's ratings, or who starts and who is on the bench by position (**Squad**); what the coach asks for, with a slider for each setting that goes from less to more (**How it plays**). The arrows lead to the next team of the pack. |
| A player | His ratings. The mark on each bar is the mean of all players in his position, from all installed teams. Below are the players most like him. |
| **Players** | Everybody from all teams, by position, pack and rating; the first hundred. |
| **Compare** | Up to four players, or two teams, side by side. The best value of each row stands out. |

The search finds teams and players of all packs and your own, by their name in either language. Every page has an address of its own, so the back button and bookmarks work.

**Overall** weighs the ratings that matter in the position of a player (finishing, movement, composure and body for a centre-forward, speed and dribbling for a winger, and so on), and a line is as strong as the mean of its starters. Both only put players and teams in order: matches do not use them.

### Creating / editing a team

![Editing a team](imgs/config/config_teams_edit.png)

**Edit** turns the page of a team into its form; the pitch stays beside it and shows at once what you change. Nothing counts until you press **Save**, and the page says so as long as something is not saved. You can go from player to player and back in the meantime.

- **Team**: name, shirts and strategy, as below.
- **Squad**: all players. Click one to change his ratings, number and position. **+ Add player** and **+ Add substitute** bring in somebody new.
- **How it plays**: shape, style, settings and changes during the match, with the same form as under [Strategies](tactics.md). Click a player on the pitch to choose his role and instructions. When other teams play the same strategy, you are asked first: change it for all of them, or give this team a copy of its own.
- **Who starts**: drag a player onto another one, on the pitch or from the bench below it, and they change places. With the keyboard, press space on one and then on the other. On the page of a player, *Change places with* does the same.

The role and the instructions belong to the place: whoever plays there has them.

| Field | Description |
|-------|-------------|
| Name | 1–64 character name shown in the live and replay viewers, match list, and cup pages. |
| Team ID | Filename stem. Must match `^[a-z0-9_-]+$`. Made from the name unless you type another one. Read-only when editing an existing team. |
| Home shirt / Away shirt | Shirt colors as `#rrggbb` or from the picker, both optional. When two teams would look alike, the visitors change first. Goalkeepers get their own color automatically. |
| Strategy this team plays | The team plays it in every match. A new team starts with `baseline`. A team that names no strategy plays the one that is called like the team; if there is none, it cannot be chosen under Play until you give it one. |

**Write tactics for this team** opens the form for a new [strategy](strategies.md#creating-a-strategy). The model gets the squad with the roles and attributes of all players, and the team plays the strategy as soon as you save it.

**Duplicate**, on the page of a team or in the list, makes a second team with the same players, shirts and strategy, called *Red Lions copy*, and opens it. Give the copy another strategy to try a different tactic with the same players; let the two play a [series](arena.md) to compare them.

A squad has 5–11 starting players and up to 15 substitutes, each with his shirt number, position and the averages of his technical, physical and mental attributes. The order matters: the players of a position stand side by side **from left to right**, as the team sees it, unless the strategy places them itself. Leave the bench empty for a team that makes no changes. **Remove** is disabled when only five players remain, and a note appears unless exactly one player is a goalkeeper.

Attributes go from 1 to 20. Drag the bar or type the number. A **blank** attribute is dimmed and shows the value the engine will use instead, because it follows another attribute; × makes a value blank again. A line below the attributes explains the one you point at.

| Group | Attribute (field) | Description | Blank |
|-------|-------------------|-------------|-------|
| | Name, Number | Shown above the player and on his shirt. | `Player {N}`, place in the squad |
| | Position (`role`) | GK, DEF, MID or FWD. Exactly one GK per team. | |
| Technical | Saving (`save`) | Goalkeepers only: reach and reliability. | position |
| | Technique (`skill`) | Ball control, winning the ball and everything without a rating of its own. | position |
| | Passing (`passing`) | Accuracy of passes, crosses and clearances. | technique |
| | Shooting (`shooting`) | Accuracy of shots. | technique |
| | Dribbling (`dribbling`) | Getting past an opponent with the ball. | position |
| | Heading (`heading`) | Clean contact and accuracy of headers. | technique |
| | Foot (`foot`) | `left`, `right` or `both`: which way he can curl a corner or a cross. | `right` |
| | Penalties (`penalty`) | Converting penalty kicks. | shooting |
| Physical | Speed (`speed`) | Top speed: 26 km/h with 8, 31 with 14, 36 with 20. | position |
| | Stamina (`stamina`) | How slowly he tires and how long he can sprint. | 10 |
| | Strength (`strength`) | Holding off opponents, keeping his feet, winning duels, hard kicks. | position |
| | Jumping (`jumping`) | Jump height and aerial duels. | strength |
| | Height (`height_cm`) | 150–215 cm. Taller players reach higher balls and are heavier; a tall keeper covers more of the goal. | GK 188, DEF 184, MID 179, FWD 181 |
| Mental | Vision, Decisions, Composure, Anticipation, Off the ball, Positioning, Flair | See [mental attributes](strategies.md). | another attribute |
| | Discipline (`discipline`) | Does what the coach asks of him. Without it he follows his own habits more. | position |
| | Teamwork (`teamwork`) | Passes rather than going alone, covers and runs back for the others. | 13 |
| | Temperament (`temperament`) | Keeps his temper and commits fewer fouls. | discipline |
| | Aggression (`offensive`) | Wins more tackles, and commits more fouls. | 10 |
| Looks | Skin (`look.skin`) | 1 (lightest) to 6 (darkest). | by chance |
| | Hair (`look.hair`) | `black`, `dark_brown`, `brown`, `blond`, `red`, `grey` or `none`. | by chance |
| | Beard (`look.beard`) | `true` or `false`. | by chance |
| | Build (`look.build`) | `slim`, `normal` or `strong`: only how wide he is drawn. | by chance |

"Position" means the usual value for a goalkeeper, defender, midfielder or forward (`ROLE_DEFAULTS`). The bundled teams have only a name and a position per player and rely on these.

The looks are only for the 3D view: the match, the strategies and the AI that writes them do not know them. They are stored with the recording, so a replay shows them too. A player without them looks as chance has it, always the same for the same name. In the team file:

```yaml
players:
  - name: Nova
    role: FWD
    look: {skin: 4, hair: none, beard: true, build: strong}
```

The bundled teams have no looks filled in. Fill them in only for players whose looks you know.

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

# Describing tactics

English | [简体中文](tactics.zh-CN.md)

A team does not need a program. It inherits the **base tactic**, a complete way to play, and describes only what is different: the settings of the team, the role of each player, and what changes during the match. Football management games work the same way.

```yaml
# strategies/red_lions.yaml
name: Red Lions
style: high_press
formation: 4-3-3

team:
  mentality: attacking
  passing: shorter
  defensive_line: higher

players:
  full_backs: {crossing: more}          # a group
  DM: {role: anchor}
  LCM: {role: box_to_box, look_for: [ST, LW]}
  LW: {role: inside_forward, shooting: more}
  ST: {role: false_nine}
  RCB: {mark: striker}

playmakers: [DM, LCM]

changes:
  - when: {from_minute: 75, score: losing}
    team: {mentality: very_attacking, passing: more_direct}
```

![A tactic as a form: the team on the left, the settings of the chosen player on the right](imgs/strategy/tactic-form.png)

**Design → Strategies → New strategy → Describe it** opens the form: choose a formation and a style, then change settings for the team or click a player. The tab *Text* shows the same description as above; both can be edited. Options you have chosen are filled, underlined ones come from the style, the role or the base tactic. Click a chosen option again to go back to that.

You can also put the file into the `strategies/` folder of the data directory. From then on it is a strategy like any other: a team can play it, and it takes part in matches, series, cups, leagues and [tactics packs](packs.md).

A model can write the description for you: **With an LLM**, *The model writes: Settings (no code)*. It gets all settings below, the pages of the tactics guide that your request names, and the squad if you choose a team. A wrong word goes back to it with the correction. This needs about a third of the prompt of a generated program, and you can change the result in the form.

## What inherits from what

base tactic → `style` → `team` → `role` → the player's own settings. Each level counts more than the one before; whatever it does not mention stays as it was. When the base tactic gets better, every described team does.

Three words to know:

- **Usual.** Every setting has an option that means "nothing special". It is **bold** in the tables below and need not be written.
- **Mentality** moves several settings a little. What you set yourself counts more.
- **Player settings are relative.** `passing: shorter` for one player means shorter than his team.

| Entry | What it is |
|---|---|
| `name`, `description` | for people |
| `style` | a set of team settings to start from |
| `formation` | who plays where; its places are the names for everything below. Without one, the roles in the squad decide |
| `formation_with_ball` | the shape in attack when it is another one, for example `3-2-5` |
| `formation_without_ball` | the shape in defence when it is another one, for example `4-4-2`. A `4-3-3` that says nothing defends as `4-4-2` |
| `team` | [team settings](#team-settings) |
| `players` | [player settings](#player-settings) by place (`LW`) or group (`defenders`, `centre_backs`, `full_backs`, `midfielders`, `wingers`, `forwards`, `strikers`, `goalkeeper`) |
| `playmakers` | places the others look for while the attack is built, the first one most |
| `takers` | who takes `corners`, `free_kicks` near their goal, `penalties`, and the `throw_ins` that go long into the box: a place, or several in order of preference. Without it the best nearby takes them. |
| `changes` | up to six descriptions for a part of the match |
| `tune` | numbers instead of words, for fine work |
| `code` | functions that replace single decisions |

A player entry can also have:

- `role`: a set of player settings with a name; his own settings count more. Without one he plays what is usual for his place, for example an advanced forward up front and a deep-lying playmaker in front of the defence. That usual role counts less than the style and the settings of the team.
- `look_for`: places he likes to pass to, such as `[ST, LW]`
- `mark`: one opponent he follows: a shirt number, `playmaker`, `striker` or `dribbler`
- `with_ball`, `without_ball`: his place in the other shape, see below
- `note`: a sentence for people: why he plays like this
- `tune`: numbers for him alone

The players of a squad take the places in the order of the formation: goalkeeper, defence, midfield, attack, each from left to right. A squad for 4-3-3 therefore has four defenders, three midfielders and three forwards.

## One shape with the ball, another without

Real teams defend in one formation and attack in another. Name the shapes, and everybody takes the nearest place in them. Where the nearest is not the right one, say so:

```yaml
formation: 4-2-3-1
formation_with_ball: 3-2-5
formation_without_ball: 4-4-2
players:
  LB: {role: inverted_full_back, with_ball: LDM, note: "Steps into midfield next to the pivot"}
  RB: {with_ball: RCB}
  RDM: {with_ball: RAM}
```

A role belongs to his place in `formation`; the shapes only change where he stands. A big change of shape costs strength, because the ball changes sides often.

## Changes during the match

`when` takes `from_minute`, `to_minute` (of 90, whatever the length of the simulation) and `score`: `losing`, `losing_by_two`, `drawing`, `winning`, `winning_by_two`, `not_winning`, `not_losing`. A change says only what is different from the rest of the description. With `formation_with_ball` or `formation_without_ball` it also changes the shape, for example `5-4-1` to hold a lead or `3-2-5` to chase a goal; who stands where in the new shape is said again under its `players`. When several hold, the last one in the list counts.

## Your own code

What the settings cannot say goes into `code`: Python functions with the names below. Each gets everything the base tactic knows about the moment and returns an [action](strategies.md), or `None` to leave the decision to the base tactic. So you write one idea, not a whole strategy.

```yaml
formation: 4-4-2
code: |
  def corner(g):
      # the taker plays it short when a team-mate is free near him
      if g["taker"] != g["id"] or not g["ready"]:
          return None
      near = [p for q, p in g["mates"] if g["distance"](p["position"], g["position"]) < 12 and g["free"](p["position"]) > 4]
      return Pass(target_pos=near[0]["position"], power=9) if near else None
```

| Function | When it is asked |
|---|---|
| `position` | always, for his place: return `(x, y)` or `None` |
| `on_ball` | he has the ball in open play |
| `support` | a team-mate has the ball |
| `defend` | an opponent has the ball |
| `loose_ball` | nobody has the ball |
| `corner` | before a corner, for us or against us |
| `restart` | before any other restart |
| `goalkeeper` | the goalkeeper, always |

`g` contains:

| Facts | |
|---|---|
| `me`, `id`, `position`, `line`, `side` | the player: his state, id, place on the pitch, line (`CB`, `WG`, …) and side (+ left) |
| `home` | the place the base tactic wants him to take |
| `players`, `mates`, `opponents` | everybody; `mates` is a list of `(id, player)` |
| `ball`, `ball_at`, `carrier`, `path` | where the ball is, how far up the pitch (0 to 1), who has it, where a loose ball will be |
| `we_attack`, `taker`, `ready`, `offside_line` | our attack, who takes the restart, may he kick, the last defender (0 to 1) |
| `tactic` | his settings as numbers |
| `memory` | a dict that stays from one call to the next |
| `game` | the whole [game state](strategies.md) |

| Helpers | |
|---|---|
| `at(forward, y)` | a spot by how far up the pitch it is |
| `forward(spot)`, `distance(a, b)`, `free(spot)`, `lane(a, b)`, `xg(spot)` | measure |
| `go(spot, speed)`, `walk(spot)`, `meet()` | actions: run there, take up a position, get the loose ball |
| `options()`, `play(option)`, `shot()`, `clear()` | passes he sees, best first; play one; shoot; the best clearance as `(score, action)` |

A run that your code asks for is carried out like every other: a player who shifts keeps to his run for a moment and pushes off gently. Ask for more than 80% of his speed when he has to go at once.

The code runs in the same sandbox as every [strategy](strategies.md).

## Does a setting do anything?

Every setting has a measured effect: `python tools/tactic_check.py` lets two equal teams with opposite settings play each other and measures what the setting promises. A setting that keeps no promise is removed.

## All settings

<!-- written by tools/tactic_docs.py from src/tactic -->

### Team settings

**General**

| Setting | Options | What it does |
|---|---|---|
| `mentality` | very_defensive, defensive, **balanced**, attacking, very_attacking | How much the team risks to score. It moves many of the other settings a little; what you set yourself still counts. |
| `tempo` | slow, **normal**, fast | How long a player with room keeps the ball before he plays it. |
| `width` | narrow, **normal**, wide | How far the team spreads with the ball. |
| `men_forward` | few, **normal**, many | How many join the attack; the others stay behind the ball. |

**Passing**

| Setting | Options | What it does |
|---|---|---|
| `passing` | much_shorter, shorter, **mixed**, more_direct, much_more_direct | Short and safe to feet, or early and far forward. |
| `possession` | take_risks, **normal**, keep_it | What the ball is worth to the team when nothing is on. |
| `through_balls` | rarely, **normal**, often | Passes behind their last defender. |
| `attack_down` | left, **both_sides**, right, wings, middle | Where the attacks go. |
| `overload` | left, **none**, right | Short passes with many men on one side until the others have come over, then the long ball to the man who waits alone on the far wing. |

**Final third**

| Setting | Options | What it does |
|---|---|---|
| `runs_in_behind` | rarely, **normal**, often | How often the forwards start behind the last line. |
| `crossing` | rarely, **normal**, often, early | Crosses from the wings; early ones come before the goal line is reached. |
| `dribbling` | less, **normal**, more | How readily players take on an opponent. |
| `shooting` | work_it_in, **normal**, shoot_early | Work the ball into the box, or shoot at the first chance. |
| `long_shots` | rarely, **normal**, often | Shots from outside the box. |
| `full_backs` | stay_back, **normal**, overlap | Whether they stay, follow or overlap. |

**Without the ball**

| Setting | Options | What it does |
|---|---|---|
| `defensive_line` | much_deeper, deeper, **normal**, higher, much_higher | How far from its own goal the back line stands. |
| `pressing` | own_box, own_half, **midfield**, their_half, everywhere | How far up the pitch the ball is attacked. |
| `pressers` | one, **two**, three | How many go to the man on the ball. |
| `marking` | **zonal**, mixed, man_to_man | Zonal: everybody guards his place and takes who comes into it. Man to man: everybody follows his opponent. |
| `tightness` | loose, **normal**, tight | Distance between a marker and his man, and from how far he picks him up. |
| `tackling` | stay_on_feet, **normal**, hard | Stay on your feet, or go in hard: more balls won, more fouls. |
| `block_width` | narrow, **normal**, wide | Narrow closes the middle, wide closes the wings. |
| `between_the_lines` | close, **normal**, apart | How close back line, midfield and forwards stay together. Close leaves no room between them, apart keeps forwards up for the counter. |

**Transitions**

| Setting | Options | What it does |
|---|---|---|
| `after_losing_the_ball` | regroup, **normal**, counter_press | Hunt it at once, or get back into the block first. |
| `after_winning_the_ball` | keep_it, **normal**, counter | Go forward while they are out of place, or keep the ball and build. |

**Bench**

| Setting | Options | What it does |
|---|---|---|
| `substitutions` | early, **normal**, late, only_when_hurt | When fresh men come on: two after an hour, two more after 70 minutes, one near the end, and whoever is worn out. All of it 15 minutes earlier or later, or only for injured men. |

**Set pieces**

| Setting | Options | What it does |
|---|---|---|
| `corners` | **mixed**, near_post, middle, far_post, penalty_spot, short | Where corners go. |
| `corner_defence` | **mixed**, man_to_man, zonal | Three men guard the goal area and the others take a man each; or nearly everybody a man; or everybody a zone. |
| `throw_ins` | **normal**, long | To a free man, or long into the box like a corner, with the tall ones in front of the goal. |

### Player settings

**Movement**

| Setting | Options | What it does |
|---|---|---|
| `forward_runs` | hold_position, **normal**, get_forward | Join the attack, or hold the position behind it. |
| `runs_in_behind` | never, **normal**, often | Start behind the last defender. Midfielders and full-backs do it only when told to. |
| `position` | stay, **normal**, roam | Stay where the formation puts him, or roam to find the ball. |
| `width` | narrow, **normal**, wide | Stand further inside or on the touchline. |
| `build_up` | **normal**, drop_between | A midfielder who drops between the two centre-backs when two or more press them: the centre-backs move apart and the full-backs go up. |
| `support_run` | **overlap**, underlap | A full-back runs past the man on the ball outside, along the line, or inside him into the gap next to their centre-back. |

**With the ball**

| Setting | Options | What it does |
|---|---|---|
| `dribbling` | less, **normal**, more | Take opponents on, or pass. |
| `run_with_ball` | outside, **normal**, inside | A wide player cuts inside or goes outside. |
| `on_the_ball` | play_quickly, **normal**, hold_it_up | Play it at once, or hold it up until others arrive. |
| `shooting` | less, **normal**, more | How good a chance he needs. |

**Passing**

| Setting | Options | What it does |
|---|---|---|
| `passing` | shorter, **normal**, more_direct | Shorter or more direct than the team. |
| `risk` | safe, **normal**, risky | Only safe passes, or the difficult one that opens the defence. |
| `direction` | inside, left, **normal**, right, outside | Where he looks first. |
| `crossing` | less, **normal**, more, early | Crosses when he is out wide. |

**Without the ball**

| Setting | Options | What it does |
|---|---|---|
| `pressing` | less, **normal**, more | Go to the ball earlier or later than the team. |
| `marking` | zonal, **normal**, tight | Guard the zone, or stay close to a man. |
| `tackling` | stay_on_feet, **normal**, hard | Stay on his feet, or go in hard. |

**Goalkeeper**

| Setting | Options | What it does |
|---|---|---|
| `sweeping` | stay_on_line, **normal**, sweep | Stay on the line, or stand high and sweep up balls behind the defence. Only for the goalkeeper. |
| `distribution` | short, **normal**, long | Short to a defender, or long to the forwards (to those he looks for, if you name some). Only for the goalkeeper. |

### Styles

| Style | Team settings |
|---|---|
| `balanced` | none |
| `positional_possession` | passing: shorter, possession: keep_it, tempo: slow, width: wide, defensive_line: higher, pressing: their_half, after_losing_the_ball: counter_press, after_winning_the_ball: keep_it, shooting: work_it_in, long_shots: rarely |
| `high_press` | tempo: fast, passing: more_direct, defensive_line: higher, pressing: everywhere, pressers: three, after_losing_the_ball: counter_press, after_winning_the_ball: counter, runs_in_behind: often, between_the_lines: close |
| `mid_block` | after_losing_the_ball: regroup, block_width: narrow, between_the_lines: close |
| `low_block_counter` | mentality: defensive, defensive_line: deeper, pressing: own_half, block_width: narrow, after_losing_the_ball: regroup, after_winning_the_ball: counter, runs_in_behind: often, passing: more_direct |
| `direct_play` | passing: much_more_direct, tempo: fast, crossing: early, possession: take_risks, men_forward: many |
| `wing_play` | width: wide, attack_down: wings, crossing: often, full_backs: overlap, corners: far_post |
| `catenaccio` | mentality: very_defensive, defensive_line: much_deeper, pressing: own_box, marking: man_to_man, tightness: tight, tackling: hard, after_losing_the_ball: regroup, after_winning_the_ball: counter |
| `relational_play` | width: narrow, attack_down: middle, passing: shorter, tempo: fast, dribbling: more, through_balls: often |

### Roles

| Role | Plays as | Player settings |
|---|---|---|
| `goalkeeper` | GK | none |
| `sweeper_keeper` | GK | sweeping: sweep, distribution: short |
| `line_keeper` | GK | sweeping: stay_on_line, distribution: long |
| `centre_back` | CB | none |
| `stopper` | CB | marking: tight, pressing: more, passing: shorter |
| `covering_centre_back` | CB | pressing: less, forward_runs: hold_position, tackling: stay_on_feet |
| `man_marker` | CB, FB, WB, DM, CM | marking: tight, forward_runs: hold_position, risk: safe |
| `ball_playing_centre_back` | CB | risk: risky, passing: more_direct, dribbling: more |
| `libero` | CB | forward_runs: get_forward, risk: risky, pressing: less, dribbling: more |
| `wide_centre_back` | CB | forward_runs: get_forward, width: wide |
| `full_back` | FB, WB | none |
| `defensive_full_back` | FB, WB | forward_runs: hold_position, crossing: less, dribbling: less |
| `attacking_full_back` | FB, WB | forward_runs: get_forward, width: wide, crossing: more |
| `underlapping_full_back` | FB, WB | forward_runs: get_forward, support_run: underlap |
| `inverted_full_back` | FB, WB | width: narrow, crossing: less, direction: inside |
| `wing_back` | FB, WB | forward_runs: get_forward, width: wide, crossing: more, run_with_ball: outside |
| `anchor` | DM, CM, AM | forward_runs: hold_position, position: stay, risk: safe, shooting: less |
| `ball_winner` | DM, CM, AM | pressing: more, tackling: hard, passing: shorter, risk: safe |
| `deep_lying_playmaker` | DM, CM, AM | forward_runs: hold_position, risk: risky, on_the_ball: hold_it_up, pressing: less |
| `half_back` | DM, CM, AM | forward_runs: hold_position, position: stay, risk: safe, pressing: less, build_up: drop_between |
| `segundo_volante` | DM, CM, AM | forward_runs: get_forward, runs_in_behind: often, shooting: more |
| `box_to_box` | DM, CM, AM | forward_runs: get_forward, position: roam, pressing: more |
| `mezzala` | DM, CM, AM | forward_runs: get_forward, width: wide, risk: risky, dribbling: more |
| `carrilero` | DM, CM, AM | width: wide, risk: safe, forward_runs: hold_position |
| `number_10` | AM, WG, ST | position: roam, risk: risky, pressing: less |
| `enganche` | AM, WG, ST | position: stay, on_the_ball: hold_it_up, risk: risky, pressing: less |
| `trequartista` | AM, WG, ST | position: roam, dribbling: more, risk: risky, pressing: less |
| `shadow_striker` | AM, WG, ST | forward_runs: get_forward, runs_in_behind: often, shooting: more |
| `winger` | WG, WM, AM, WB | width: wide, run_with_ball: outside, dribbling: more, crossing: more |
| `inside_forward` | WG, WM, AM, WB | run_with_ball: inside, dribbling: more, shooting: more, runs_in_behind: often, crossing: less |
| `raumdeuter` | WG, WM, AM, WB | position: roam, runs_in_behind: often, shooting: more, dribbling: less, pressing: less |
| `wide_midfielder` | WG, WM, AM, WB | crossing: more, pressing: more |
| `defensive_winger` | WG, WM, AM, WB | forward_runs: hold_position, pressing: more, marking: tight |
| `wide_playmaker` | WG, WM, AM, WB | width: narrow, risk: risky, on_the_ball: hold_it_up, crossing: less |
| `advanced_forward` | AM, WG, ST | runs_in_behind: often, dribbling: more, shooting: more |
| `poacher` | AM, WG, ST | runs_in_behind: often, position: stay, dribbling: less, shooting: more, on_the_ball: play_quickly |
| `target_man` | AM, WG, ST | on_the_ball: hold_it_up, runs_in_behind: never, dribbling: less, position: stay |
| `deep_lying_forward` | AM, WG, ST | forward_runs: hold_position, risk: risky, on_the_ball: hold_it_up |
| `false_nine` | AM, WG, ST | forward_runs: hold_position, position: roam, dribbling: more, risk: risky |
| `pressing_forward` | AM, WG, ST | pressing: more, tackling: hard, runs_in_behind: often |
| `second_striker` | AM, WG, ST | position: roam, runs_in_behind: often, shooting: more |

### Formations

| Formation | Places |
|---|---|
| `4-3-3` | GK, LB, LCB, RCB, RB, LCM, DM, RCM, LW, ST, RW |
| `4-2-3-1` | GK, LB, LCB, RCB, RB, LDM, AM, RDM, LW, ST, RW |
| `4-4-2` | GK, LB, LCB, RCB, RB, LM, LCM, RCM, RM, LS, RS |
| `4-1-4-1` | GK, LB, LCB, RCB, RB, LM, LCM, DM, RCM, RM, ST |
| `4-5-1` | GK, LB, LCB, RCB, RB, LM, LCM, DM, RCM, RM, ST |
| `4-3-1-2` | GK, LB, LCB, RCB, RB, LCM, AM, DM, RCM, LS, RS |
| `4-2-4` | GK, LB, LCB, RCB, RB, LCM, RCM, LW, LS, RS, RW |
| `3-4-3` | GK, LWB, LCB, CB, RCB, RWB, LCM, RCM, LW, ST, RW |
| `3-4-2-1` | GK, LWB, LCB, CB, RCB, RWB, LAM, LCM, RCM, RAM, ST |
| `3-5-2` | GK, LWB, LCB, CB, RCB, RWB, LCM, DM, RCM, LS, RS |
| `5-3-2` | GK, LWB, LCB, CB, RCB, RWB, LCM, DM, RCM, LS, RS |
| `5-4-1` | GK, LWB, LCB, CB, RCB, RWB, LM, LCM, RCM, RM, ST |
| `3-2-5` | GK, LCB, CB, RCB, LDM, RDM, LW, LAM, ST, RAM, RW |
| `2-3-5` | GK, LCB, RCB, LDM, DM, RDM, LW, LAM, ST, RAM, RW |

### Numbers for `tune`

| Number | Usual | From | To | What it does |
|---|---|---|---|---|
| `press` | 0.4 | 0.0 | 1.0 | how far up the pitch the team attacks the ball |
| `line` | 0.55 | 0.0 | 1.0 | height of the back line |
| `keep` | 0.9 | 0.0 | 1.8 | what having the ball is worth: high, and nobody risks it |
| `direct` | 0.5 | 0.0 | 1.4 | what playing forward early is worth |
| `width` | 1.0 | 0.7 | 1.25 | spread in possession |
| `overlap` | 0.55 | 0.0 | 1.0 | how high the full-backs go, and how often they overlap |
| `cross` | 0.5 | 0.0 | 1.2 | how readily wide players cross |
| `serve` | 1.0 | 0.0 | 4.0 | what a cross is worth against other passes |
| `flank` | 0 | -1 | 1 | 1: the attack goes outside and into the box for the cross, -1: wide men turn inside |
| `commit` | 0.8 | 0.0 | 1.0 | how many men join the attack |
| `behind` | 0.55 | 0.0 | 1.0 | how often forwards run in behind |
| `mark` | 0.55 | 0.0 | 1.0 | how far from his place a defender picks up a man |
| `left` | 0.0 | -4.0 | 4.0 | side of the attack: + left, - right |
| `shoot` | 0.014 | 0.004 | 0.06 | how good a chance must be before he shoots |
| `long` | 0.8 | 0.0 | 1.6 | how readily he shoots from outside the box |
| `look` | 26.0 | 4.0 | 70.0 | ticks a man with room takes before he plays the ball |
| `fear` | 1.0 | 0.3 | 2.5 | how much a lost ball weighs when he passes |
| `through` | 0.0 | -0.05 | 0.12 | extra worth of a pass behind the last defender |
| `split` | 0 | -1 | 1 | 1: looks for the pass behind their last defender and for the man who starts there, -1: leaves it |
| `toward` | 0.0 | -5.0 | 5.0 | passes to the wing (+) or inside (-) |
| `dribble` | 1.0 | 0.2 | 4.0 | how readily he takes on a defender |
| `inside` | 0 | -1 | 1 | wide men with the ball: 1 cut inside, -1 go outside |
| `early` | 0 | 0 | 1 | 1: crosses early instead of going to the goal line |
| `forward` | 0.0 | -0.25 | 0.25 | stands further forward (+) or back (-) in attack |
| `wider` | 1.0 | 0.4 | 1.4 | stands wider or narrower than his place in attack |
| `roam` | 1.0 | 0.4 | 2.5 | how far from his place he looks for the ball |
| `free` | 0 | -1 | 1 | 1: goes where the ball is, on either side, -1: keeps his place |
| `runner` | by line | 0.0 | 0.3 | from how far behind their last line he runs in behind; 0: never |
| `lost` | 15 | -80 | 80 | ticks after losing the ball: + everybody hunts it, - everybody back first |
| `won` | 0 | -80 | 80 | ticks after winning the ball: + quickly forward, - keep it first |
| `hunters` | 2 | 1 | 4 | how many go to the man on the ball |
| `tackle` | 1.0 | 0.5 | 1.5 | from how far he tackles |
| `force` | 1.0 | 0.2 | 1.5 | how hard he goes in: more balls won, more fouls |
| `man` | 0.0 | 0.0 | 1.0 | 0 zonal marking, 1 man to man |
| `gap` | 1.6 | 0.8 | 4.0 | metres between a marker and his man |
| `compact` | 1.0 | 0.75 | 1.3 | width of the team without the ball |
| `circulate` | 0.0 | 0.0 | 1.5 | how long the ball goes from side to side against a team that stands ready, until a gap opens |
| `between` | 1.0 | 0.75 | 1.3 | distance between the three lines: smaller is more compact |
| `fresh` | 0.0 | -0.3 | 1.0 | how much earlier (-) or later (+) tired players are replaced, as a share of the match; 1: only when somebody is hurt |
| `sweep` | 1.0 | 0.4 | 1.6 | keeper: how far off his line he stands and how early he comes for a ball behind the defence |
| `launch` | 0 | -1 | 1 | keeper: 1 kicks it long, -1 plays it short even under pressure |
| `drop` | 0 | 0 | 1 | 1: drops between the two centre-backs while the attack is built, if they are pressed by two or more |
| `lure` | 0 | -1 | 1 | 1: many men on the left until the others have come over, then across to the right; -1 the other way round |
| `under` | 0 | 0 | 1 | full-back: 1 runs past the winger on the inside, not along the line |
| `hurl` | 0 | 0 | 1 | throw-ins near their goal: 1 long into the box, with the tall ones in it |
| `corner_zonal` | 0.5 | 0.0 | 1.0 | corners against us: 0 everybody a man, 1 everybody a zone |

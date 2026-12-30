---
name: soccer-tactics
description: Football (soccer) tactics turned into rules a program can follow - formations, playing styles, team settings as in football management games, 37 player roles and what each does with and without the ball in attack, defence and transition, with findings from match-data research. Use it whenever you write, review or improve a decide() strategy for Agent Pitch or any other soccer simulation, set up a team's formation and roles, or are asked to make a team play like a real one, even if the request only names a role ("false nine", "libero", 伪9, 自由人, 后腰) or a style ("gegenpress", "low block", 高位逼抢, 防守反击).
---

# Soccer tactics for strategy code

Turn a tactical idea into positions, distances and conditions. A strategy that only says "midfielders support" gives eleven players chasing one ball; a good one tells every player where to be in each phase and when to leave that place.

## How to use the files

1. Read the playbook below. It is enough for a balanced team.
2. Choose a style and a formation: `references/styles.md`, `references/formations.md`.
3. Give every slot one role and read only those entries in `references/roles.md`.
4. For distances, pressing, pass selection and transitions read `references/principles.md`; for corners and free kicks `references/set-pieces.md`.
5. Start the code from `references/code-patterns.md`. The example there runs in the Agent Pitch sandbox.

`references/evidence.md` lists the studies and articles behind the numbers. Numbers marked *(engine)* were measured in Agent Pitch, *(data)* in real matches. All others are starting values to tune.

## A player decides, he does not carry out a drawing

Tables of positions are where a player starts from, not where he has to be. For each player: look (who has the ball, who can hurt us, where will they be in a second), list what he could do now, score what each brings that no team-mate already brings, less what it costs, and keep the choice for half a second or more. Role and style shift the weights. Stop the match at any moment: one sentence must say why he stands there.

## Playbook

### Coordinates

All positions are fractions, so they work on any pitch and in both halves:

- `adv`: 0 = own goal line, 1 = opponent's goal line. `adv = (x - own_goal_x) * d / width` with `d = +1` or `-1`.
- `lat`: -1 = left touchline, 0 = middle, +1 = right touchline, seen by the attacking team. `lat = (y - height/2) * d / (height/2)`. In Agent Pitch y grows downwards, so this holds in both directions and both halves; a squad lists the players of a line from left to right.
- `ball` below means the ball's `adv`. `line` means the `adv` of the second-last opponent (offside line).
- Distances are in pitch units, about 1 m on a 100 x 60 pitch.

Lanes by |lat|: centre 0-0.25, half-space 0.25-0.6, wing 0.6-1.

### Four phases

A player's job changes with the phase, so branch on it before anything else.

| Phase | How to recognise it | Team job |
|---|---|---|
| Attack | a team-mate has the ball, or had it last and the pass is on its way | be wide and deep, offer passes, keep cover behind the ball |
| Lost it | possession changed less than about 3 s ago | nearest 2-3 press at once, the others run back goal-side |
| Defence | the opponent has the ball | be narrow and short, one presses, one covers, the rest hold lines and mark |
| Won it | you gained the ball less than about 3 s ago | look forward first; if no free runner, make one safe pass |

### Rules that hold for every team

1. **One presses, one covers.** Only the nearest player goes to the ball carrier. The second stays 3-5 behind him on the line to the goal. Everybody else holds shape. Rank players by distance to decide this.
2. **Stay goal-side.** A defender stands between his man and his own goal, a step towards the ball.
3. **Compact near the ball.** Block of 25-35 from the last defender to the first forward, lines 10-15 apart, sliding to the ball's side. The five players nearest the ball matter most.
4. **Big with the ball.** One player on each wing, at most two in the same lane and three on the same line, so that passing triangles appear.
5. **Two or three passes for the carrier.** One short and safe, one between the lines, one behind or to the far side. Without the ball, move to where no opponent stands within 4 of the passing line.
6. **Cover while attacking.** Keep 4-5 outfield players behind the ball when it is in the opponent's half, one more than the forwards they leave up, mostly in the centre and half-spaces.
7. **Time runs.** Stand level with `line`, start when the passer can play, run into the gap between centre-back and full-back. Never wait offside.
8. **Pass where the value rises.** Compare chance of arriving x value there with the loss if it fails. Losing the ball near your own goal costs most.
9. **Make chances from cut-backs and passes behind the defence.** They score about five times as often as an ordinary pass before a shot *(data)*. Outside the box shoot only when free and central.
10. **Stop to pass, slow down under pressure.** Take the pace off before a pass of more than 10, aim it at where the receiver will be, and let him come to meet it. Sprint only to press, recover or run behind.
11. **Nothing is certain.** Add a small error to every score, larger for players with low `decisions` or `composure` under pressure, so that players choose well most of the time but not always.
12. **In your own box with opponents near: out or away.** A safe pass out of the box, otherwise a long clearance to the side. Never across your own goal.
13. **Let the best players decide.** Compare `dribbling`, `shooting` and `passing` of all team-mates (17+ is a star). Look for him in the last third, let him take on his man and shoot from distance; give the opponent's star a marker and a second man.

### Styles at a glance

| Style | Press from | Back line | On the ball | Suits |
|---|---|---|---|---|
| Positional possession | high | high | short, patient, wait for the free man | passing, skill |
| High press / gegenpress | high | high | quick and forward after winning it | speed, stamina |
| Mid-block | halfway | middle | mixed | balanced squads |
| Low block and counter | own half | deep | few direct passes to fast forwards | weaker team, fast forwards |
| Direct play | middle | middle | long to a target man, fight for the second ball | strong, tall forwards |
| Wing play | middle | middle | wide overloads, crosses | wingers, headers |
| Catenaccio | own half | deep with a libero | counter | strong markers |

### Formations at a glance

| Formation | Strong | Weak | Best answer to |
|---|---|---|---|
| 4-3-3 | midfield three, wide press | striker alone, space behind full-backs | 4-4-2 |
| 4-2-3-1 | double pivot, number 10 between the lines | few men in the box | most shapes |
| 4-4-2 | two strikers, simple compact block | outnumbered in midfield | 3-4-3, teams that build with two |
| 4-3-1-2 (diamond) | centre overload | wings | 4-4-2, 4-2-3-1 |
| 4-1-4-1 | hard to play through | striker isolated | possession teams |
| 3-5-2 / 5-3-2 | centre, two strikers, spare defender | wings | 4-4-2, diamond |
| 3-4-2-1 / 5-4-1 | five attackers and five defenders in turn | wing-backs must run a lot | 4-3-3 |

Common change of shape: defend in 4-4-2 or 4-5-1, attack in 3-2-5 (a full-back moves inside or stays, the other goes high).

### Roles at a glance

- **Goalkeeper**: goalkeeper, sweeper-keeper
- **Centre-back**: centre-back, stopper, covering centre-back, man-marker, ball-playing centre-back, libero, wide centre-back
- **Full-back**: full-back, attacking full-back, inverted full-back, wing-back
- **Deep midfield**: anchor, ball-winner, deep-lying playmaker, half-back, segundo volante
- **Central midfield**: box-to-box, mezzala, carrilero
- **Attacking midfield**: number 10, enganche, trequartista, shadow striker
- **Wide**: winger, inside forward, raumdeuter, wide midfielder, wide playmaker
- **Forward**: advanced forward, poacher, target man, deep-lying forward, false nine, pressing forward, second striker

Combine roles that complete each other:

- stopper + covering centre-back; man-markers + libero
- anchor beside a playmaker or box-to-box, never two who both go forward
- inside forward + attacking full-back; winger + inverted full-back
- target man + shadow striker or poacher; false nine + two wide runners
- at most one player without defensive work

A role may differ with and without the ball, for example inverted full-back in attack and ordinary full-back in the block.

### Order of decisions in decide()

1. Taking a restart? Play it.
2. On the ball: shoot, pass, dribble or clear, by value.
3. Loose ball: the nearest one or two go, the others take their attack or defence position.
4. Defence: pressing rank, then cover, then mark or hold the block.
5. Attack: role position, then role run if its trigger is met, then step into a free passing line.

Assign slots in a stable way, for example by the number at the end of the player id within each of GK, DEF, MID and FWD. A slot that depends on the current position makes two players swap jobs every tick.

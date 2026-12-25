# Styles and team settings

Contents: Team settings / Positional possession / High press / Mid-block / Low block and counter / Direct play / Wing play / Catenaccio / Relational play / Changing during the match

## Team settings
Aliases: instructions, settings, mentality, tempo, team instructions, 球队指令, 心态, 节奏

The dials a manager turns, similar to those in football management games, and what they mean in code:

| Setting | Low | Normal | High | In code |
|---|---|---|---|---|
| Mentality | cautious | balanced | attacking | players who join the attack 3 / 4-5 / 6; required pass safety +0.1 / 0 / -0.1 |
| Pass length | short | mixed | direct | weight of the `adv` gained in the pass score 0 / 0.02 / 0.05 |
| Tempo | patient | normal | fast | wait for a better option up to 20 / 10 / 3 ticks |
| Width | narrow | normal | wide | multiply attacking `lat` by 0.8 / 1 / 1.1 |
| Dribbling | rare | mixed | often | dribble if 6 / 4 / 2 units are free ahead |
| Shots from distance | work it in | mixed | shoot on sight | least chance outside the box 0.08 / 0.06 / 0.035 |
| Crossing | cut-back, low | mixed | early and high | cross from `adv` 0.92 / 0.85 / 0.75 |
| Press starts at | own half | halfway | everywhere | ball `adv` up to 0.45 / 0.65 / 0.95 |
| Back line | deep | normal | high | add -0.06 / 0 / +0.07 to its `adv` |
| Pressing intensity | contain | normal | hunt | 1 / 2 / 3 players near the ball |
| After losing it | drop back | mixed | counter-press | press for 0 / 2 / 4 s |
| After winning it | keep it | mixed | counter | runners ahead of the ball 1 / 2 / 3-4 |
| Marking | loose | normal | tight | distance to the man 4 / 2.5 / 1.3 |
| Tackling | stay on feet | normal | hard | tackle within 1.0 / 1.4 / 1.8 |
| Focus of play | left | both | right | bonus for passes to that side 0.004 |

Settings that contradict each other: a high press with a deep back line (a hole in midfield); direct passes with patient chance creation; counter-pressing with dropping back; building short under pressure with weak passers.

Single players can get their own settings, as player instructions do: hold position, get forward, roam, move into the channels, stay wide, cut inside, risk more or fewer passes, shoot less, mark one opponent.

## Positional possession
Aliases: possession, tiki-taka, tiki taka, juego de posicion, positional play, 控球, 传控, 位置打法, 传切
Settings: short, patient, wide, high line, press high, counter-press 4 s

- Fill the five lanes; when a player leaves his zone, a neighbour takes it.
- Hold the ball until an opponent comes, then play to the man he left.
- Keep wingers wide and high even if they do not touch the ball: they open the half-spaces.
- Attack 3-2-5 or 2-3-5, so five can press at once after a loss.
- Danger: passes without progress, and the space behind the high line. The keeper must sweep.
- Formations: 4-3-3, 4-2-3-1, 3-2-5.

## High press
Aliases: gegenpress, gegenpressing, counterpress, high pressing, 高位逼抢, 高压, 重金属, 前场压迫
Settings: fast, forward passes, high line, press everywhere, 3 hunters, counter-press 4 s, counter after winning it

- The striker presses a centre-back from the inside so that he must play wide; winger and full-back close the wing, midfielders take the short passes.
- Everybody moves up together, the back line too.
- After winning the ball high, shoot within 10 s: the opponent is out of shape.
- Danger: long balls behind and tired players. Sprint only on a trigger and jog into place otherwise; the back line drops when the carrier is free to play long.
- Formations: 4-3-3, 4-2-3-1, 4-2-4.

## Mid-block
Aliases: mid block, balanced, medium block, 中位防守, 均衡, 平衡
Settings: mixed, normal line, press from halfway, 2 near the ball, drop back

- Let their centre-backs have the ball, close the centre, press when the ball goes to the wing or back.
- Lines 10-12 apart; nobody leaves his line without a trigger.
- After winning it, one forward pass if a runner is free, otherwise keep it.
- Danger: balls over the top; keep one centre-back covering.
- Formations: 4-4-2, 4-2-3-1, 4-1-4-1.

## Low block and counter
Aliases: low block, counter-attack, counterattack, counter attack, park the bus, 防守反击, 防反, 低位防守, 摆大巴, 密集防守
Settings: direct, fast after winning it, deep line, press in own half, drop back, narrow

- Back line at the edge of the box, midfield 8-10 in front, both narrow. Leave the wings, defend the crosses.
- Do not leave the block to win the ball; block shots and passes into the box.
- Leave one or two fast forwards up, on the shoulder of the last defenders and towards the wing their full-back has left.
- Counter fast: first pass forward, second into the run, with four or five players joining.
- Clear long and wide when there is no pass.
- Danger: long spells under pressure, corners, second balls at the edge of the box: an anchor stays there.
- Formations: 5-4-1, 4-4-2, 4-1-4-1, 5-3-2.

## Direct play
Aliases: direct football, route one, long ball, long balls, 长传冲吊, 长传, 直接打法, 高举高打
Settings: long, fast, normal line, high crosses

- From the back or keeper to the target man, 25-45 long, high (loft 28-35).
- Win the second ball: two midfielders within 10 of the landing point, a runner beyond the target man.
- Squeeze up behind the ball as it flies.
- Danger: gives the ball away; needs height and strength in front.
- Formations: 4-4-2, 4-2-4, 3-5-2.

## Wing play
Aliases: wide play, crossing game, 边路进攻, 边路, 两翼齐飞, 下底传中, 传中
Settings: wide, mixed length, goal-line crosses

- Make two against one on the wing: winger and full-back, the midfielder as the third man.
- Reach the goal line, then cut back; cross high only if your headers are better.
- In the box: near post, far post, penalty spot, edge.
- Danger: both full-backs forward. Only one at a time, or a double pivot behind them.
- Formations: 4-4-2, 4-3-3, 3-5-2.

## Catenaccio
Aliases: man-to-man, man marking system, 链式防守, 盯人防守, 人盯人
Settings: deep line, tight marking, drop back, counter

- Two or three man-markers on their forwards, a libero 4-8 behind them who marks nobody.
- One player goes forward from the back when space opens, another stays for him.
- Danger: decoy runs that pull markers away; the libero keeps opponents onside.
- Formations: 5-3-2, or 4-4-2 with one defender behind.

## Relational play
Aliases: relationism, functional play, total football, 关系型打法, 自由换位, 全攻全守
Settings: short, expressive, narrow around the ball

- Players gather around the ball, 6-12 apart, and combine with one-twos and diagonal runs.
- Positions are loose; only the cover behind the ball is fixed. In total football whoever leaves a position is replaced by a team-mate.
- Danger: no width and an empty far side after a loss. Needs high skill and dribbling.
- Formations: 4-3-1-2, 4-2-3-1.

## Changing during the match
Aliases: game management, leading, trailing, 领先, 落后, 比赛管理

| Situation | Change |
|---|---|
| Leading, last fifth of the match | line -0.05, one runner less, safer passes, more time on the ball |
| Trailing, last fifth | line +0.05, one or two runners more, press higher, shoot earlier |
| A man short | give up a forward: 4-4-1 or 5-3-1, press only in your own half |
| Tired team (average health below 60) | press from halfway, more passes backwards, no sprints without a trigger |
| Opponent's best player decides the game | one ball-winner marks him within 2 when he is in your half |

# Principles by phase

Contents: Build-up / Middle third / Final third / Pass selection / Movement without the ball / Defensive block / Pressing / Marking / Transitions / Cover while attacking / Checks

## Build-up
Aliases: build up, playing out from the back, 后场组织, 后场出球

- Make the pitch big: centre-backs split to |lat| 0.3-0.45, full-backs to the wing, one midfielder 10-15 in front of them in the centre.
- If two opponents press two centre-backs, create a third passer: the keeper, a full-back who stays, or a midfielder who drops between them.
- Draw the opponent in, then play past him. A carrier with no opponent within 6 walks forward until somebody comes; that somebody leaves a man free.
- Do not play square passes in front of your own goal under pressure. If no pass has at least a 75% chance, play long to the side.

## Middle third
Aliases: midfield, 中场推进

- Occupy five lanes: two on the wings, two in the half-spaces, one in the centre. Neighbours stand at different heights, so passes go diagonally.
- Look for the player between the opponent's midfield and defence. He should receive half turned, 8 or more from the nearest opponent *(engine: 91% of such passes arrive, 73% with 3-5)*.
- Third man: A plays to B, who is marked, B lays it off at once to C, who faces forward. C starts moving when A plays.
- Overload one side with three or four players, then switch to the far winger. Switch when 7 or more opponents are on the ball's side.

## Final third
Aliases: finishing, chance creation, 进攻三区, 倒三角, cut-back, cutback

- Shots after a through ball or a cut-back score more than 25% of the time, after an ordinary pass 5%, after a solo run about 10% *(data)*. High crosses score 1-2 times in 100 *(data)*; use them when you have the better headers.
- So reach the goal line at |lat| 0.3-0.6, then pass back to the penalty spot or the edge of the box.
- Fill the box when the ball is wide: near post, centre, far post, and one at the edge for the cut-back. Three attackers against four defenders is normal *(data)*.
- Patient teams recycle the ball when the box is closed; direct teams shoot or cross early. Choose one.
- *(engine)* Goals per shot: 23% inside 12, 14% from 12-16, 8% from 16-20, 5% beyond.

## Pass selection
Aliases: passing, pass choice, 传球选择, 传球路线

Score every option and take the best:

`score = p * (value(target) + keep) - (1 - p) * loss(target)`

- `p`, chance to arrive. Falls with length, with opponents near the line of the pass and near the receiver, rises with space around the passer. *(engine)* Ground passes: 97% if no opponent is within 6 of the line, 80% at 3-4, 72% below 1. High passes: 47-68%.
- `value` grows with `adv`, sharply near the goal and in the centre. Add a bonus for every opponent who is behind the ball after the pass.
- `keep`, what having the ball is worth: large for possession teams, near zero for direct ones.
- `loss` is largest when the ball is lost in your own third and in the centre.

Order of preference when options are close: behind the defence, between the lines, diagonal forward, switch, square, back. A back pass is good when it frees a player who faces forward.

Safety by zone: own third at least 85% safe, middle third 75%, final third 50%.

Targets are not only team-mates but also the space next to them: 9 and 17 ahead, 8 ahead and 7 to the side, 9 to the side. Such a pass is on when he gets there before the nearest opponent, and before the goalkeeper; compare the running times, not the distances. Passes behind the defence arrive less often than they look.

Each line passes differently. Share of passes that go forward and how many arrive in real matches *(data)*:

| Line | Forward | Arrive | Character |
|---|---|---|---|
| Centre-back | 55% | 90% | safe, ends pressure, one long switch |
| Full-back | 44% | 79% | down the line, or inside to the midfielder |
| Holding midfielder | 40% | 89% | keeps it moving, first pass past the press |
| Central midfielder | 42% | 85% | between the lines, switches |
| Attacking midfielder | 38% | 76% | risks the ball for the last pass |
| Winger | 26% | 78% | back or inside, cross and cut-back |
| Striker | 22% | 75% | lays the ball off |

Multiply `loss` by about 1.1 for centre-backs and 0.75 for wingers and strikers; possession teams raise it, direct teams lower it.

## Own box
Aliases: clearing, clearance, 解围, 禁区防守, 回传

With opponents in your box a lost ball is close to a goal. Losing it there costs up to 0.9 x exp(-0.13 x distance to goal).

- Pass only out of the box to a man with space around him, away from the centre.
- No square or back passes across the goal; the goalkeeper only when nobody is within 10 of him.
- Otherwise clear: long and wide, towards the nearer touchline. A man within 4 right in front of the kick blocks it: turn it to the side, or put the ball into touch.
- When nobody presses and the box is empty, play normally.

## Mental attributes and chance
Aliases: vision, decisions, composure, flair, mistakes, 精神属性, 天赋, 失误

Football is chance: the same situation must not always end the same way. Score the options, then add an error to every score before you compare them.

- Error: larger with low `decisions`, and with low `composure` when an opponent is within 5. Mostly small, now and then large.
- Hold the error still for about 12 ticks, otherwise the player changes his mind every tick.
- `vision`: how many of the spaces and long passes he considers at all.
- `off_ball`, `positioning`: how quickly he notices where to run or whom to mark; low values sleep for a second or two now and then.
- `flair` above 10: a few times per match let him take the option that puts most opponents out of the game although its score is lower, or shoot from an odd place. The engine makes such a kick surprising. Hardly ever in the own half.
- Even the best player takes his best option only about three times in four.

## Movement without the ball
Aliases: off the ball, 无球跑动, runs

Players have the ball for about three minutes per match; what they do without it decides who is free.

- **Offer**: leave the shadow of the nearest opponent. Test small steps of 3-5 sideways and take the one with the clearest line.
- **Behind**: start from `line`, 5-15 beside the carrier's lane, run diagonally into the gap between two defenders. Trigger: carrier unpressed and facing forward.
- **Blind side**: start behind the defender's back, on the side away from the ball.
- **Double movement**: two or three steps short, then behind, or the other way round.
- **Decoy**: a run that a defender follows opens the space he leaves; a team-mate uses it at once. A player who walks with a marker into a harmless area helps as much as one who gets free.
- **Overlap** outside and **underlap** inside a wide carrier. Trigger: he has the ball and faces one defender.
- **Late arrival** at the edge of the box when the ball reaches the goal line.
- Do not stand within 8 of another team-mate, and do not run towards the carrier when he has space.

## Stars

Every record in `game_state["players"]` holds the attributes of that player, also of opponents. In reality the top scorer has about 30% of his team's goals and the main shooter 11-28% of the shots, the main creator plays the last pass before every fifth to eighth shot. Without its star a good team loses little: he changes who creates and finishes more than how much.

- Star value: `max(0, min(1, (max(dribbling, shooting, passing) - 15) / 4))`.
- Pass selection: past the halfway line add up to 0.005 x star value x chance of arriving. More makes the attack predictable.
- Chance value of a receiver: x (0.6 + shooting / 36), and less with a defender within 4.5.
- Dribbler (17+): halve his fear of a duel, isolate him on the wing. Below 14: lay the ball off when somebody is on his back.
- A closely marked striker is a poor target: halve the value of a receiver with a defender within 1.5. Otherwise one man takes half of all shots.
- Shooter (17+): accepts worse chances from distance. A striker shoots from inside the box; long shots belong to midfielders and wingers.
- Creator (`passing` 17+): stands between the lines, gets the ball facing the goal, takes corners and free kicks.
- Two holding midfielders: the better attacker goes forward, the other one stays.
- Defending: let the marker of a star stay closer, never leave him to follow the ball; when a dribbler of 17+ has the ball the second man comes within 2.

## Defensive block
Aliases: block, defensive shape, 防守阵型, 防守落位

| Block | First press at ball `adv` | Back line `adv` at ball 0.5 | Length |
|---|---|---|---|
| High | up to 0.95 | 0.38-0.45 | 30-35 |
| Middle | up to 0.65 | 0.28-0.34 | 28-32 |
| Low | up to 0.45 | 0.15-0.22 | 22-28 |

- The back line follows the ball: up when it is played back or a team-mate presses the carrier, down when an unpressed opponent can play forward. Keep its distance to the ball steady: a line that drops far from the ball was the clearest sign of a failed defence *(data)*.
- Compactness of the whole team hardly differed between good and bad defending; the five defenders nearest the ball being close together did *(data)*. Shorten distances there first.
- Slide 40-50% of the ball's distance from the middle. The far winger comes in to |lat| 0.3; the far full-back stays with the furthest attacker.
- Protect in this order: the centre in front of goal, the half-spaces, the wings.
- Whoever leaves the line to challenge is covered by his neighbours, who close the gap.

## Pressing
Aliases: press, 逼抢, 压迫

Triggers that start a press: a back pass, a slow or bad pass, a heavy touch, a receiver facing his own goal, the ball at the touchline, a pass to the keeper.

- Run so that you block one side and the pass into the middle, and leave the pass to the wing. The touchline then works as an extra defender.
- The first presser slows down 2 before the carrier and waits for the mistake; the tackle comes when he is within reach and you are goal-side.
- Two others take the nearest short passes. If the press is played through, everybody runs back behind the ball.
- Move up together. A press by two players only opens the pitch.

## Marking
Aliases: man marking, zonal, 盯人, 区域防守

- **Zonal**: guard a place in the block; pick up whoever enters it and hand him over when he leaves.
- **Man-to-man**: follow one opponent everywhere. It stops a key player, but he can drag you away, so keep a spare defender behind.
- **Mixed** (usual): zones in midfield, tight marking in the last third.
- Distance to your man: 1-1.5 near your box, 3-4 in midfield, further if the ball is on the other side.

## Transitions
Aliases: transition, counter-press, 攻防转换, 反抢

**Won it.**
- First look: a runner behind the defence. Second: a free player between the lines. Otherwise a safe pass away from where you won it.
- Bring 4-5 players into the counter: about three times the odds of a shot compared with 1-3 *(data)*.
- Be quick: 71% of counters of up to 5 s ended in a shot, 32% of those of 6-11 s. After a win in the opponent's half 61%, in the own half 34% *(data)*.

**Lost it.**
- Nearest 2-3 press; the closest other player blocks the forward pass; the back line drops while the carrier is free and stops at the edge of the box.
- With more men than the opponent within 10 of the ball, 36% are won back in 5 s, with fewer 30% *(data)*. So press if you have the numbers there, otherwise drop back.
- After 3-5 s without success, return to the block.

## Cover while attacking
Aliases: rest defence, rest defense, 进攻保护, 留守

- 3-2 or 2-3 behind the ball: the deeper line guards long passes, the higher line of midfielders kills the counter where it starts.
- In the Bundesliga the covering group had 3.7 players against 2.0 attackers on average, the deepest 44 m from the own goal, the group 28 m wide, the nearest defender 5 m from an attacker. More men, a compact group and a quick regain went with success *(data)*.

## Checks

- Average distance between neighbours in attack above 8, in defence below 15.
- Never more than two of your players within 5 of the ball, except while counter-pressing.
- When you attack, at least 4 outfield players behind the ball.
- Every role visibly differs in average position. If not, the roles exist only in the comments.

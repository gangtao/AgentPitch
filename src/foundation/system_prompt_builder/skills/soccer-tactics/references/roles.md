# Player roles

Every entry has the same parts: where to stand in attack and in the block, what to do without the ball, what to do with it, which passes to look for, and what changes in transition. `ball` and `line` are `adv` values, `lat` as in the playbook. "Needs" names the ratings that decide whether a player can do the job; give the role to whoever has them.

Contents
- Goalkeeper: goalkeeper, sweeper-keeper
- Centre-back: centre-back, stopper, covering centre-back, man-marker, ball-playing centre-back, libero, wide centre-back
- Full-back: full-back, attacking full-back, inverted full-back, wing-back
- Deep midfield: anchor, ball-winner, deep-lying playmaker, half-back, segundo volante
- Central midfield: box-to-box, mezzala, carrilero
- Attacking midfield: number 10, enganche, trequartista, shadow striker
- Wide: winger, inside forward, raumdeuter, wide midfielder, wide playmaker
- Forward: advanced forward, poacher, target man, deep-lying forward, false nine, pressing forward, second striker

## Goalkeeper
Aliases: keeper, GK, shot-stopper, 门将, 守门员
Needs: save, height_cm, jumping

- Attack: stay on the line ball - middle of the goal, 5-15 out, open for a back pass.
- Defence: on the same line; 1-4 out when the ball is within 30, so the angle gets smaller. Come out for a loose ball only if you are there clearly first.
- With the ball: a free defender first; if none is at least 85% safe, long to the side.
- Transition: after a catch look for a runner for 1-2 s, then play safe.

## Sweeper-keeper
Aliases: sweeper keeper, ball-playing goalkeeper, 出击型门将, 清道夫门将, 门卫
Needs: save, speed, passing

- Attack: stand 15-30 out when the ball is in the opponent's half; act as an extra passer between the centre-backs.
- Defence: guard the space behind a high line. When a pass goes behind it and your way to the ball is shorter than the striker's, run at once and clear or collect. Back to 1-4 out when the ball is within 30.
- With the ball: play through the first pressers to a free midfielder; lofted to a wide player if they press man for man.
- Fits: high line, possession, high press. Risky with a slow keeper.

## Centre-back
Aliases: central defender, CB, centre back, center-back, 中卫, 中后卫
Needs: strength, heading, height_cm, discipline

- Attack: `adv` about ball - 0.25, not beyond 0.55, |lat| 0.3. Stay behind the ball, 5-8 from the opponent left up front.
- Defence: hold the line with the partner, 8-12 apart, goal-side of the striker in your zone. Head and clear first, play second.
- Without the ball: step up when a back pass is played, drop when an unpressed opponent can play long.
- With the ball: safest pass forward or sideways; carry it into free space until somebody comes.
- Passes: to the anchor, the full-back, the other centre-back.
- Transition: ball lost - drop towards the own box, delay, do not dive in. Ball won - pass within 1-2 s or clear.

## Stopper
Aliases: aggressive centre-back, stopping centre-back, front-foot defender, 上抢型中卫, 突前中卫, 拦截型中卫
Needs: strength, heading, skill

- Attack: as centre-back.
- Defence: 2-4 in front of the partner. Go with a striker who drops, tight at his back (1-1.5), so that he cannot turn. Attack high balls in front of the line.
- Without the ball: move out as the pass is played, not after it has arrived. Return to the line when the ball has gone past.
- With the ball: simple pass at once.
- Transition: ball lost - first to challenge the outlet striker.
- Fits: next to a covering centre-back or in front of a libero. Two stoppers leave a hole behind.

## Covering centre-back
Aliases: cover, covering defender, cover centre-back, 保护型中卫, 拖后中卫, 补位中卫
Needs: speed, skill, discipline

- Attack: deepest outfield player, `adv` ball - 0.3, central, 2-4 behind the line of the others.
- Defence: 2-4 behind the partner, on the line between the ball and the goal. Do not follow a striker who drops. Take whoever breaks through and passes behind the line.
- Without the ball: turn and run early when an opponent winds up a long pass; you must be nearer to the goal than the runner.
- With the ball: safe pass.
- Transition: ball lost - run back first, look second.

## Man-marker
Aliases: man marker, man-marking centre-back, marking centre-back, 盯人中卫, 盯人后卫
Needs: strength, speed, heading, discipline

- Attack: near your man even now: 5-8 from him, goal-side, so that he is no outlet when the ball is lost.
- Defence: choose one opponent, normally their most advanced or best forward, and keep him (store his id). Stand 1-1.5 goal-side and a step towards the ball; 2-3 if the ball is far. Follow him through midfield, hand him over only when a team-mate already stands with him.
- Without the ball: watch the man, not the ball. Arrive with the pass; win it in front of him or stop him from turning.
- With the ball: play it to the nearest free team-mate.
- Transition: ball won - release your man only when the ball has left your half.
- Fits: with a libero or a covering centre-back behind. Without cover one lost duel is a chance.

## Ball-playing centre-back
Aliases: ball-playing defender, BPD, ball playing centre back, 出球中卫, 组织型中卫
Needs: passing, skill, dribbling

- Attack: |lat| 0.35-0.45, `adv` ball - 0.22. Offer width in the build-up.
- With the ball: carry it forward while nobody presses; when a midfielder comes out to you, pass to the man he left. Do not dribble past the last opponent.
- Passes: through the first line to the half-space (15-25 long), diagonal to the far winger (30-45, loft 25-30), long behind the defence when a runner starts.
- Defence: as centre-back.
- Transition: ball won - the first forward pass of the counter is yours.
- Fits: next to a covering centre-back, in possession teams.

## Libero
Aliases: sweeper, free defender, 自由人, 清道夫, 拖后自由人
Needs: skill, passing, speed, discipline

- Defence: mark nobody. 4-8 behind the other defenders, central, |lat| at most 0.25, shifted half way towards the ball. Collect passes behind them, take over any opponent who has beaten his marker, cover the gap when a team-mate steps out.
- Step out yourself only if an opponent carries the ball freely through the centre and all others are busy marking.
- Attack: after winning the ball move up as the spare man: `adv` up to ball - 0.05 in the centre when no opponent is within 8 and an anchor or marker stays behind.
- Without the ball: free for a back pass; third man in midfield combinations.
- With the ball: carry it into midfield to outnumber them there, then pass between the lines or play a one-two.
- Transition: ball lost while you are forward - sprint back through the middle; the anchor takes your place until you arrive.
- Danger: you stand behind the line and keep opponents onside; attacks through the wings pull you out of the centre.

## Wide centre-back
Aliases: outside centre-back, overlapping centre-back, wide centre back, 边中卫, 边侧中卫, 三中卫边路
Needs: speed, strength, passing

- Attack (back three): |lat| 0.4-0.5, `adv` ball - 0.18. Behind an opponent's wing you may overlap when the wing-back is inside and two others stay back.
- Defence: half-space on your side; go out to the winger if the wing-back is high. The middle centre-back then slides over.
- With the ball: carry it up the half-space; pass to wing-back or number 10.
- Transition: ball lost - close the space behind the wing-back first.

## Full-back
Aliases: full back, FB, fullback, left-back, right-back, defensive full-back, 边后卫, 边卫
Needs: speed, stamina, strength

- Attack: |lat| 0.8, `adv` about ball - 0.08, behind the winger as the safe pass. Go past him only if the other full-back stays.
- Defence: |lat| 0.5-0.6 when the ball is central, out to the winger when it comes to him: 2 away, between him and the goal, showing him the touchline. With the ball on the far side come in to |lat| 0.25 and watch the far post.
- With the ball: along the line to the winger, inside to the midfielder, back to the centre-back.
- Transition: ball lost - straight back towards the near post, then out to your man.

## Attacking full-back
Aliases: overlapping full-back, offensive full-back, attacking fullback, 助攻型边后卫, 进攻型边卫, 套边, 插上边后卫
Needs: speed, stamina, passing

- Attack: |lat| 0.95, `adv` ball + 0.05 to + 0.15 on the ball's side.
- Without the ball: overlap: when the winger has the ball and faces one defender, sprint past him on the outside and stay onside. If the winger stands at the line, run inside him (underlap).
- With the ball: to the goal line, then cut-back or cross. If the way is closed, back to the midfielder.
- Defence: as full-back.
- Transition: ball lost - you are the most stretched player. If more than 15 behind the ball's line, run to the half-space in front of the centre-back, not to your corner; the anchor covers the wing meanwhile.
- Fits: behind an inside forward. The other full-back or a pivot must stay.

## Inverted full-back
Aliases: inside full-back, inverted fullback, inverted wing-back, 内收型边后卫, 内收边卫, 伪边卫
Needs: passing, skill, stamina

- Attack: leave the wing when your team has the ball safely. |lat| 0.2-0.3, `adv` ball - 0.12, next to the anchor. The winger on your side stays at the touchline.
- Without the ball: show between their forwards and midfielders; if their winger follows you, the pass to your own winger is open.
- With the ball: quick forward pass between the lines, or switch to the far side.
- Defence: ordinary full-back.
- Transition: ball lost - you stand where counters start: press or block the pass to their striker for 3 s, then back to the wing on the short way.
- Fits: with a true winger. Weak against a fast winger if you come back slowly.

## Wing-back
Aliases: wing back, WB, complete wing-back, 翼卫, 边翼卫
Needs: stamina, speed, passing

- Attack: the only wide player on your side: |lat| 0.95, `adv` up to ball + 0.12. Far side: high at the far post when the other wing-back crosses.
- Defence: in the back five, `adv` as the centre-backs, |lat| 0.75. Go out to their wide player only if the outer centre-back has closed up behind you.
- With the ball: run up the line, cross or cut back, or combine with the number 10 inside.
- Transition: ball won - sprint; you are the counter's width. Ball lost - sprint back past the ball. Save `sprint_energy` in between.

## Anchor
Aliases: holding midfielder, defensive midfielder, number 6, No 6, screening midfielder, single pivot, 后腰, 单后腰, 防守型中场, 站桩后腰
Needs: discipline, skill, strength

- Attack: in the centre behind the ball, `adv` ball - 0.15, never past 0.65. Always free for the back pass.
- Defence: 8-12 in front of the centre-backs, |lat| at most 0.3, on the line ball - goal. Close the pass to their striker and number 10 by standing in it. Leave the zone only for an opponent who enters it with the ball.
- Without the ball: move with it sideways, small steps, always half turned.
- With the ball: one or two touches, to a player who faces forward; switch the side when the near side is full.
- Transition: ball lost - you kill the counter: go to the ball if you can reach it in 2 s, otherwise run back in the centre and delay. If a centre-back is pulled out, take his place.
- Fits: every team that sends both full-backs or two midfielders forward.

## Ball-winner
Aliases: ball-winning midfielder, destroyer, BWM, 扫荡型后腰, 抢断型中场, 工兵, 屠夫
Needs: strength, stamina, speed, offensive

- Attack: `adv` ball - 0.1, near the ball, ready for the loss.
- Defence: hunts. First or second presser whenever the ball is within 15 of you in midfield. Tight on their playmaker.
- Without the ball: watch for loose touches and square passes, start before the ball arrives.
- With the ball: give it to the nearest playmaker.
- Transition: ball lost - always one of the pressers.
- Fits: next to a player who holds the position. With one yellow card only shadow.

## Deep-lying playmaker
Aliases: regista, deep lying playmaker, DLP, playmaker, 组织核心, 拖后组织核心, 组织型后腰, 节拍器
Needs: passing, skill

- Attack: 10-18 behind the ball or in front of the centre-backs, |lat| up to 0.35, where nobody is within 6. Come to the ball in the build-up, stay behind it later.
- Without the ball: never stand still in an opponent's shadow; move 3-6 sideways after every pass. If one man follows you, take him away and let a team-mate use the centre.
- With the ball: look forward before anything else. Hold it for up to 10 ticks if unpressed and a runner is about to start.
- Passes: between the lines, switch to the far winger (30-45, loft 25-30), behind the defence to a runner. Give his forward passes a bonus (+0.01) and let team-mates give passes to him a bonus.
- Defence: beside the anchor, cut out passes instead of tackling.
- Transition: ball won - the first pass goes to you if you are free. Ball lost - drop into the centre.
- Fits: with a ball-winner or anchor who covers for him.

## Half-back
Aliases: dropping midfielder, 半后卫, 后撤型后腰, 三中卫后腰
Needs: passing, discipline, strength

- Attack: drop between the centre-backs in the build-up: `adv` as theirs, lat 0, while they move out to |lat| 0.45 and the full-backs go high. When the ball is past 0.6, step up in front of them.
- Defence: anchor; fills the back line when a centre-back leaves it.
- With the ball: free man against two pressing strikers: carry or pass through them.
- Transition: ball lost - already in place: third centre-back.

## Segundo volante
Aliases: second pivot, volante, 插上型后腰, 第二后腰
Needs: stamina, passing, shooting

- Attack: starts beside the anchor. When the ball reaches 0.6 in your team's safe possession, run through the half-space to the edge of the box; arrive late.
- Defence: second pivot, |lat| 0.2.
- With the ball: carry it through midfield, shoot from the edge if free.
- Transition: ball lost - counter-press if near, otherwise sprint back beside the anchor.
- Fits: only with an anchor who stays.

## Box-to-box
Aliases: box to box, B2B, number 8, No 8, 全能中场, 八号位, 中前卫, 跑动型中场
Needs: stamina, speed, skill

- Attack: `adv` ball + 0 to + 0.08, |lat| 0.2-0.35. Arrive at the penalty spot or the edge when the ball is wide and past 0.8.
- Defence: `adv` in the midfield line, beside the anchor; picks up runners from midfield.
- Without the ball: go when the other central midfielder stays, stay when he goes.
- With the ball: simple passes, runs with the ball into open space.
- Transition: both ways: support the counter as the third runner; run back to goal-side as soon as the ball is lost.
- Watch `sprint_energy`: one long run, then hold.

## Mezzala
Aliases: half-space midfielder, channel midfielder, attacking number 8, 内锋型中场, 肋部中场, 前插型中场
Needs: skill, passing, dribbling, stamina

- Attack: the half-space on your side, |lat| 0.4-0.55, `adv` ball + 0.05 to + 0.15, between their full-back and centre-back lines.
- Without the ball: runs into the gap between full-back and centre-back when the winger holds the ball wide; moves out to the wing when the winger comes in.
- With the ball: turn and drive at the back line; through balls, cut-backs, shots from the half-space.
- Defence: in the midfield line on your side, helps the full-back against two.
- Transition: ball lost - press at once, you are near.
- Fits: with an anchor and a more careful partner.

## Carrilero
Aliases: shuttler, shuttling midfielder, 穿梭型中场, 补位中场, 边中场
Needs: stamina, discipline, skill

- Attack: |lat| 0.4, `adv` ball - 0.05: beside the ball, not ahead. Gives the safe pass and covers the full-back who has gone forward.
- Defence: slides between centre and wing; first to go out to their wide midfielder in a narrow formation.
- With the ball: keeps it moving to the other side.
- Transition: ball lost - fills the full-back's place.
- Fits: diamond and other teams without wide midfielders.

## Number 10
Aliases: advanced playmaker, attacking midfielder, No 10, number ten, 前腰, 十号位, 进攻组织者, 攻击型中场
Needs: passing, skill, dribbling

- Attack: between their midfield and defence: `adv` half way between their midfield line and `line`, |lat| up to 0.35 on the ball's side, 8 or more from everybody.
- Without the ball: drift away from the holding midfielder; as soon as he follows, the space he leaves belongs to a runner. At the edge of the box for cut-backs.
- With the ball: turn if nobody is within 3, otherwise lay it off. Run at the back line to make one leave it.
- Passes: through ball into the run of a forward first, then the wide player, then recycle. Shoot when central and inside 18.
- Defence: beside or just behind the striker: stand in the pass to their holding midfielder.
- Transition: ball won - the first forward pass goes to you; ball lost - press the holding midfielder.

## Enganche
Aliases: classic number 10, 古典前腰, 传统前腰, 站桩前腰
Needs: passing, skill

- Attack: fixed place behind the strikers, lat 0 ± 0.15, `adv` line - 0.12. The team finds him there.
- Without the ball: little movement, but always half turned and out of the passing shadow.
- With the ball: hold it until a runner starts, then play him in; needs three runners around him.
- Defence: stays up as the outlet, blocks one passing line.
- Fits: two strikers and three hard-working midfielders. Useless without runners.

## Trequartista
Aliases: free role, roaming playmaker, 自由前腰, 三中场前腰, 自由攻击手, 自由角色
Needs: skill, dribbling, passing, shooting

- Attack: no fixed place. Every 10-20 ticks go to the freest spot within 20 of the ball and beyond midfield (largest distance to the nearest opponent, `adv` counts double).
- Without the ball: from between the lines to either wing; opponents who follow you leave gaps.
- With the ball: dribble, one-two, pass, shot: the best value wins, risk allowed (+0.05).
- Defence: almost none; stay near the passing line for the counter.
- Transition: ball won - outlet.
- Fits: only one such player, with two pivots or three workers behind.

## Shadow striker
Aliases: false ten, second-wave striker, 影锋, 影子前锋
Needs: shooting, speed, stamina

- Attack: starts at the number 10's place, `adv` line - 0.12, but thinks as a forward.
- Without the ball: when the striker drops or pulls a defender aside, run through that gap. When the ball is wide, arrive late at the penalty spot, 5-8 behind the striker's run. Follow every shot for the rebound.
- With the ball: few touches, shoot early inside the box.
- Passes: lay-offs and one-twos with the striker.
- Defence: with the striker first line of the press.
- Transition: ball won - second runner beside the striker.
- Fits: behind a target man, deep-lying forward or false nine.

## Winger
Aliases: traditional winger, wide winger, 边锋, 传统边锋, 下底型边锋
Needs: speed, dribbling, passing

- Attack: |lat| 0.95, `adv` level with `line` on the ball's side; stay wide even if the ball does not come. Far side: |lat| 0.7, move to the far post when a cross comes.
- Without the ball: start wide, run behind the full-back when the passer can play; come short when the full-back drops off.
- With the ball: run at the full-back if he has no help within 6; go outside to the goal line, then cut back to the penalty spot, otherwise cross.
- Passes: cut-back first, near post second, far post high third.
- Defence: midfield line, |lat| 0.7, follow their full-back.
- Transition: ball won - sprint up the line behind their full-back.

## Inside forward
Aliases: inverted winger, wide forward, cut inside winger, 内切边锋, 逆足边锋, 内切型边锋
Needs: shooting, dribbling, speed

- Attack: starts at |lat| 0.7-0.85; in the final third comes into the half-space, |lat| 0.35-0.5, and leaves the wing to the full-back.
- Without the ball: diagonal run from outside to inside, between full-back and centre-back, on the full-back's blind side; far post when the ball is on the other side.
- With the ball: dribble inside towards the edge of the box; shoot at the far corner inside 18; slip the ball to the overlapping full-back if he is free.
- Defence: midfield line or press on the full-back, blocking the pass inside.
- Transition: ball won - run diagonally at the goal.
- Fits: with an attacking full-back.

## Raumdeuter
Aliases: space investigator, space interpreter, 空间猎手, 空间阅读者, 自由边锋
Needs: shooting, skill, discipline

- Attack: starts wide, then searches for the gap: of several spots in the box and between the lines take the one furthest from any opponent and inside the carrier's reach.
- Without the ball: the whole job. Stand still when others run, run when defenders look at the ball; arrive, do not wait.
- With the ball: one or two touches; shot or square pass.
- Defence: covers his wing loosely; needs a full-back and midfielder who help.
- Fits: with other players who draw attention.

## Wide midfielder
Aliases: defensive winger, tracking winger, 边前卫, 防守型边锋, 防守型边前卫
Needs: stamina, discipline, passing

- Attack: |lat| 0.8, `adv` ball + 0 to + 0.08.
- With the ball: early cross, or a safe pass inside; rarely dribbles.
- Defence: |lat| 0.6 in the midfield line; doubles their winger with the full-back; follows their full-back to the goal line.
- Without the ball: on the far side come in to |lat| 0.3.
- Transition: ball lost - back beside the central midfielders before anything else.
- Fits: 4-4-2 and low blocks.

## Wide playmaker
Aliases: wide creator, 边路组织者, 边路组织核心
Needs: passing, skill, dribbling

- Attack: starts wide at |lat| 0.75, comes inside to |lat| 0.3-0.45 between the lines to receive.
- With the ball: through balls and switches; the full-back uses the free wing.
- Without the ball: leaves the wing early enough for the full-back to arrive.
- Defence: midfield line; the central midfielder on that side covers more.
- Fits: opposite a direct runner on the other wing.

## Advanced forward
Aliases: striker, centre-forward, channel forward, number 9, 前锋, 中锋, 突前前锋, 单箭头
Needs: speed, shooting, skill

- Attack: on the shoulder of the last defender: `adv` line, |lat| up to 0.3, on the side away from the marker.
- Without the ball: run behind when the carrier is free, into the channel between centre-back and full-back; pull a centre-back wide. In the box attack the near post, then the space in front of the keeper.
- With the ball: shoot inside 14; otherwise hold it and wait for support.
- Defence: closes the centre, starts the press on a trigger.
- Transition: ball won - first run of the counter, diagonal, away from the last defender.

## Poacher
Aliases: goal poacher, fox in the box, 抢点前锋, 禁区杀手, 机会主义前锋, 门前终结者
Needs: shooting, skill, heading

- Attack: between the centre-backs, `adv` line, |lat| up to 0.2; does not take part in the build-up.
- Without the ball: the last 16 count. Start behind the defender, move across him as the cross is played: near post on low balls, far post on high ones. Follow every shot.
- With the ball: shoot first time; if not possible, back to a midfielder.
- Defence: little; blocks the pass between the centre-backs.
- Fits: with creators and crosses. Bad in a team that has to defend with eleven.

## Target man
Aliases: target forward, 支点前锋, 高中锋, 站桩中锋, 柱式中锋, 桥头堡
Needs: strength, height_cm, heading, jumping

- Attack: central, `adv` line, near the weaker or smaller centre-back. Move to where the long ball lands and get there first.
- Without the ball: put yourself between the ball and the defender; far post for crosses.
- With the ball: hold it, back to goal, up to 15 ticks, and lay it off to a player who faces forward.
- Passes: short, back or sideways, to runners who go past you.
- Defence: heads away corners at the near post; blocks the centre.
- Transition: ball won - outlet for the high ball.
- Fits: with shadow striker, second striker or wide runners within 12.

## Deep-lying forward
Aliases: deep lying forward, link striker, 拖后前锋, 回撤型前锋, 策应型前锋
Needs: skill, passing, strength

- Attack: `adv` line - 0.08, |lat| up to 0.25. Comes to the ball, but returns to the line when the attack reaches the box.
- Without the ball: drops when midfield needs a pass, at most 10; if the centre-back follows, a runner goes behind him.
- With the ball: lay-offs, one-twos, passes into the channel.
- Defence: presses the holding midfielder.
- Fits: with an advanced forward or inside forwards. Between striker and false nine.

## False nine
Aliases: false 9, false-nine, 伪9, 伪九号, 伪9号, 假9号, 无锋
Needs: passing, skill, dribbling

- Attack: starts high between the centre-backs, `adv` line, so that they must look at him. When a midfielder has the ball and time, drops 10-18 to the space between their midfield and defence, on the ball's side, |lat| up to 0.25.
- Without the ball: alternate: if the centre-back follows, the hole behind him is for the wingers, who start their run the moment you drop; if he stays, you are free. After laying the ball off, go into the box late, to the penalty spot.
- With the ball: turn if nobody is within 3, run at the back line, pass into the run of a winger; otherwise lay it off.
- Passes: through balls into the channels first, switch second.
- Defence: first presser, blocks the pass to the holding midfielder.
- Transition: ball won - come short for the first pass, others run.
- Fits: only with two forwards or midfielders who run behind. Otherwise nobody attacks the goal.

## Pressing forward
Aliases: defensive forward, 压迫型前锋, 防守型前锋, 逼抢前锋, 第一道防线
Needs: stamina, speed, strength, offensive

- Defence: the job. Start 12-15 from their centre-backs; on a trigger sprint at the carrier in a curve that closes the pass to the other centre-back. Go on to the keeper if he gets the ball.
- Attack: `adv` line, runs into the channels, keeps defenders busy.
- With the ball: simple, quick lay-off; shoot when close.
- Transition: ball lost - presses first, always. Ball won high - straight at the goal.
- Fits: high press. Jog between presses to save `sprint_energy`.

## Second striker
Aliases: support striker, withdrawn striker, 二前锋, 副攻手, 第二前锋
Needs: skill, shooting, passing

- Attack: 6-12 behind or beside the first striker, `adv` line - 0.08, on the ball's side, |lat| up to 0.35.
- Without the ball: opposite movement: he goes short, you go behind; he goes behind, you come short. Second balls after his headers.
- With the ball: one-two with the striker, dribble at the centre-back, shot.
- Defence: drops on their holding midfielder, makes a fifth midfielder if needed.
- Transition: ball won - second runner on the other side of the striker.
- Fits: 4-4-2, 3-5-2, with a target man or advanced forward.

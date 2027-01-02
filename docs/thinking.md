# How a player thinks

The principle behind the built-in tactic (`src/tactic/base.py`), and the measure for every change to it.

**Stand in the shoes of each player.** He has a purpose, he reads the match, and he decides. He does not carry out a drawing on a tactics board. A rule that names a *place* ("behind the ball", "18 m from the middle") is wrong sooner or later: two full-backs once stood on their goal line with nobody near them, because a rule had sent them behind the ball. A rule that names a *purpose* ("who can hurt us, and who of us stops him?") finds the place by itself.

## Where a decision comes from

| Layer | Question | Example |
|---|---|---|
| Football by nature | What does anybody do here who knows the game? | Stay between the man and the goal. Do not guard empty grass. |
| Role | What is my job in this team? | A full-back answers for his side, a holding midfielder for the space in front of the back line. |
| Coach | What does he want from us, and from me? | Go forward with the attack. Press high. Stay with number 10. |
| Situation | What is going on now? | Two against one on my side, the man on the ball has his head up. |
| Ability | How much of this do I see, and how early? | An experienced man sees the runner before he starts. |

They work together: football by nature and the role say what matters, the coach shifts the weights, the situation decides, and ability limits how well all of it is done. Instructions are preferences in a choice, never coordinates. An instruction does not switch off common sense: a full-back who is told to attack still stays when nobody else is back.

## What he does, again and again

1. **Look.** Where is the ball, who has it, can he shoot, pass or run? Who is near me, who runs behind me? He sees late what happens behind his back.
2. **Understand.** What is the greatest danger, or the best chance, in the next two or three seconds? Not where they are, but where they will be.
3. **List what he can do.** Close down, delay, cover, mark, cut off a pass, drop, hold the line; or show for the ball, run behind, make room, stay as cover; or pass, carry, take him on, shoot, wait.
4. **Weigh.** What does each remove or gain *that nobody else already does*? What does it cost: the way there, the place he leaves, the risk if it fails? What would the coach say?
5. **Commit.** He does it for a moment, with the pace it needs and no more. A new situation, not a new tick, makes him think again.

In the code these are two functions. `think()` answers the first four questions afresh in every tick. `decide()` makes one run of the answers: he keeps to it until he is there, the ball is played, or something else has clearly been better for a while. And he pushes off as hard as the moment asks. Whoever goes for the ball, closes a man down, marks him closely, offers himself or starts a run does it with all he has. Whoever only shifts with the others takes a second for it, as people do: in tracking data of real matches a man far from the ball pushes harder than 3 m/s² for 1% of the time.

## Questions by situation

**Defending**
- The man with the ball is mine: is somebody behind me? With cover I go for the ball. Without it I delay, stay between him and the goal, and show him the side where he does least harm.
- One against two: I cannot win the ball. I drop, keep the pass in my shadow, and gain time until a team-mate is back. Near the goal I must go to the ball.
- A team-mate closes him down: I cover the space behind him, or take the pass he leaves open. Two do not do the same job.
- The ball is on the other side: I come inside. My winger matters only as much as the ball can reach him.
- My man runs: do I follow, or hand him over? As long as he can be played in, somebody has him.
- The line: no pressure on the ball, we drop. Pressure, or a pass back, we step up. Together.

**Attacking without the ball**
- Can he play me now? If not, how do I become free: towards him, away from him, between the lines?
- Where is the gap, and who opens it for whom? One comes, another goes.
- When do I start? When he has his head up, not earlier, and onside.
- If we lose it now, who is back? Somebody has to be.

**On the ball**
- Before it arrives: who is free, who comes at me, which way do I turn?
- Is there something better further forward? If not, what keeps the ball and moves them?
- Dribble or pass: one man and room behind him, I go. Two men, I play.

## Experience

Experience is not a bonus on the result. It is how far ahead a man looks, how many choices he sees, how well he judges them, how early he starts, and how calmly he waits. A young player watches the ball, thinks of one thing, dives in, and starts late.

## The pause test

Stop a match at any moment and point at any player. **One sentence must say why he is there: what he prevents, prepares, or waits for.** If nobody can say it, it is a defect, whatever the statistics look like. Then ask which question he should have asked himself, and change the way he decides. Do not add a rule for that one place.

Check a change in this order: does it make football sense to each of the 22; does it look right in motion; do real matches show the same; and only then, are the figures still in order.

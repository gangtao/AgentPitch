# Set pieces

Contents: Corners for / Corners against / Free kicks for / Free kicks against / Throw-ins / Goal kicks / Kick-off / Penalties

In Agent Pitch `game_state["restart_kicker"]` names the taker and the ball is dead until he arrives. Use that time to take your place. `game_state["restart"]` adds `type`, `team` and `spot`. The nearest player takes it unless a team-mate returns `Take()`: he then goes there and takes it.

## Corners for
Aliases: corner, corners, 角球

- In the box: the four best headers (height, `heading`, `jumping`) at the near post, centre, far post and penalty spot, starting 6-10 out and running in as the kick is taken. One in front of the keeper.
- Heading: `Move(..., touch=Shoot(angle, power, height=0.6))` aims at the corner away from the keeper; from a poor angle at the far post head it back across the goal with `touch=Pass(...)`. A low ball is cut back the same way, first time.
- One at the edge of the box for the second ball, one near the taker for a short corner.
- Two or three stay back, one more than their forwards.
- Let one good passer ask for all corners with `Take()`. He plays it lofted (28-34) to the header with most space; short if the box is full and nobody is free.

## Corners against
Aliases: defending corners, 防守角球

- One at the near post, two in the middle of the six-yard box, the others each take one opponent, goal-side, best header against best header.
- One at the edge of the box, one forward up as an outlet.
- Head it out to the side, then everybody moves up together.

## Free kicks for
Aliases: free kick, free kicks, 任意球

- Up to 24 from goal and central: shoot over the wall, `height` about 1.9, `curve` 0.4, at the corner away from the keeper. About 1 in 20 goes in.
- 24-45: loft (28-32) into the space between the defence and the keeper; tall players start level with the last defender.
- In your own half: play quickly to a free player.

## Free kicks against
Aliases: wall, 人墙

- Build a wall yourselves when the ball is within 34 of your goal: 3 to 5 players side by side, 0.65 apart, 9.4 from the ball, covering the near half of the goal. Everybody else: goal-side of an opponent, line at the height of the edge of the box, no deeper before the kick.
- One at the edge of the box for rebounds, one up front.

## Throw-ins
Aliases: throw-in, 界外球

- Offer three: along the line, short inside, back. The receiver moves towards the ball after a step away.
- Defending: close the three nearest, leave the back pass.
- No offside from a throw-in.

## Goal kicks
Aliases: goal kick, 球门球

- Short to a centre-back at |lat| 0.4 if he is free; long to the target man's side if they press.
- Move up as a block when the ball is long.

## Kick-off
Aliases: 开球

- Back to a midfielder, then as in the build-up. A long ball to the winger is a legal surprise.

## Penalties
Aliases: penalty, 点球

- The highest `penalty` rating takes it, unless somebody asks with `Take()`. The taker aims at a side (`Shoot` with an angle of about 13 or -13) or the middle (0); the keeper dives with a `Move` along his line or waits with `Hold`. The right side saves many, waiting only stops the middle. Vary it. Two attackers start at the edge of the box for the rebound, two players stay near their forwards.

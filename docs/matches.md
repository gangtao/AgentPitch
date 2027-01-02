# Matches

English | [简体中文](matches.zh-CN.md)

The **Matches** section is where you run individual matches, watch them, and review the results. Find it under **Play**.

---

## Match list

![Match list](imgs/match/match.png)

When no matches have been run yet the page shows a prompt to start your first one. After matches have completed they appear here as a history list, each showing the two shirts and the score (with penalties), the strategies or the round of the cup, league or series it belongs to, the simulated length and when it was played. A match that is still being played is at the top of the list. Click **+ Start a New Match** to configure and launch a new match.

---

## Starting a match

![Match config](imgs/match/match_config.png)

Clicking **+ Start a New Match** opens the match setup form. Fill in the following fields then click **Start Match**.

| Field | Description |
|-------|-------------|
| **Length and pitch** | The match config, that is the conditions: players per side, length, pitch and seed (see [Match configs](config.md#match-configs)). The line below shows them. |
| **Home / Away** | The two teams. Each brings its players and plays the strategy it has in [Design → Teams](config.md#teams). Only teams that start with as many players as the config says are in the lists. |
| **More options: Seed** | Optional. The same seed with the same teams, strategies and config gives the same match again. |
| **More options: Match ID** | Name of this match, filled in for you. Letters, digits, dashes and underscores. |

The form remembers your choices for the next match. The first time it suggests two teams, so that you can start at once; the button between them swaps home and away. If you change to a config with another number of players, it offers other teams, and brings yours back when they fit again.

### What a team plays

A team and its strategy belong together, so there is nothing else to choose. Below each chosen team stand the name of its strategy and, for a [described tactic](tactics.md), the formation and the first line of the description. **Change in Design** opens the team, where you can give it another strategy. This is the same in a series, a cup and a league.

A team without a strategy, or whose strategy has been deleted, cannot play. The form says why, and the link beside it leads to the team. Nothing else is played in its place.

**To try another tactic with a team,** click **Duplicate** in Design → Teams and give the copy that strategy. The original stays as it is, and the two can play each other.

---

## While the match is being played

![Waiting for result](imgs/match/match_waiting_results.png)

The match opens as soon as it has begun, after a second or two, and is marked **Live** under the clock. The engine is much faster than the clock of the replay: while you watch the first minutes, the timeline and the event feed grow until the whole match is there, and the mark goes away. If you go to the end of the timeline before that, playback waits there for more. Matches of a cup, a league or a series can be watched the same way while they are played.

You can leave the page in the meantime: the match goes on, and it is at the top of the list under **Matches**.

If the engine stops before the end, the page says so; the reason is in the window where the server runs. What was played until then is marked **Cut off** and can still be watched at its address, `#/matches/<match-id>`, but it is not in the list. A match in progress ends with the server.

---

## Live view

![Live view](imgs/match/match_liveview.png)

The live view plays a match, finished or in progress, on a top-down pitch or in 3D.

### The score and the bar at the bottom

The score hangs over the upper left of the picture, as on television: the clock with the part of the match, and for each team the colour of its shirt, its name, a red card for every player sent off, and its goals. If a half runs over, because a penalty still has to be taken or a goal is being celebrated, the minutes added stand beside it, e.g. **+1**. When a team scores, its row takes the colour of its shirt for five seconds. Under the clock, **Live** marks a match that is still being played, and **Cut off** one that never ended.

The bar at the very bottom has the rest: the name of the match, or its place in a cup, league or series (point at it for the ID), seed, pitch size and tick rate, who is on the ball, and the tick. On a phone the app leaves this bar out.

The buttons on the picture fade away while the match plays and the mouse rests. Move the mouse and they are back. 

On a phone held upright, play, the timeline and what to watch stand under the picture; the button **⋯** opens cameras, line-ups, statistics and full screen, where the browser has it. Held sideways, the picture has the whole screen: play and the timeline lie on it and fade while the match plays, a tap brings them back, and **☰** opens the list of events over it.

![On a phone held sideways](imgs/match/match_phone.png)

### Line-ups

![Line-ups](imgs/match/match_lineups.png)

A match opens with both teams on a pitch: numbers, names and formation. For a [described tactic](tactics.md) there are also the style of play and, if the description sets them, mentality, defensive line and where the press starts; the name of the strategy comes last. Below stands who is on the bench. For other strategies, and in recordings from before this was noted, the formation is taken from the roles in the squad.

**Play match** starts the replay. A click anywhere, the play button, the space bar or a jump along the timeline closes the line-ups too, and after a quarter of a minute they go by themselves. The **Line-ups** button or the `L` key brings them back.

### Pitch

Players are shown as numbered circles in their team's shirt color (see [Teams](config.md#teams)); goalkeepers wear their own. On a small screen only the player on the ball has his name above him. The pitch renders goals at each end, the centre circle, and penalty areas.

**Substitutions** are captioned in the lower left corner for five seconds: who comes on (▲) and who goes off (▼). If another caption is there, they wait for it. The one who goes off walks to the halfway line, where the other has come on. A player who is sent off walks as well. Most changes are made after about an hour of the match clock; a team without a bench makes none.

### 3D view

The **2D / 3D** switch at the top right of the pitch (or the `V` key) changes the view; a match opens in 3D, or in the view you chose last. The 3D view shows the ball's height and what the players do: their steps follow the distance they cover from a walk to a sprint, and they kick, jump for headers together with their opponent, tackle, slide, take throw-ins over the head, dive, catch, fall after a foul and celebrate. Name and number are on their shirts. A referee and two assistants are on the pitch as well: he follows play and shows the cards, they keep level with the last defenders and raise the flag for offside. They belong to the picture only; no recording contains them and no player can run into them. The crowd wears the colours of the home team, with the visitors in the corner at the far right; the fans of a team get up when it scores, and some of them when it comes close. It works the same way in bundled replays. The browser needs WebGL 2, which all current ones have. On a computer that is too slow for it the picture gets plainer by itself while the match plays: first with fewer points on fine screens, then with one shadow for each man and a crowd without faces, and only then less sharp. It gets better again when there is time for it.

The event feed on the right folds away with its **›** button or the `E` key, which gives the pitch the whole width. The strip that remains opens it again.

![3D view](imgs/match/match_3d_view.png)

| Control | Function |
|---------|----------|
| TV / TV, steady / Close / Behind goal / High | Camera presets. All but High follow the ball. TV looks from up in the stand, as broadcasts do: as near as the next pass allows, slowly nearer when play is close together or near a goal, and wider before a long ball comes down. TV, steady keeps its distance, and comes a little nearer only close to a goal and for corners and free kicks; your browser remembers which of the two you use. Close shows the movements of the players. |
| Drag | Turn the camera around the ball. |
| Mouse wheel | Zoom. |
| Map (or the `M` key) | The whole pitch from above in a small window: both teams, the ball, a ring around the man on the ball, and the part that the camera shows. Drag it where you like; the line in its corner, the button and the key fold it into a small tab, and a click on the tab opens it. Place and state are remembered. On a phone it starts folded. |

| Names (or the `N` key) | Over whom his name stands: **Names** (the man on the ball and up to three near it), **All names** or **No names**. The choice is remembered. The High view names everybody unless you choose none. |
| Replays (or the `R` key) | Turns the replays on or off; the choice is remembered. |

**Replays.** When a goal has been celebrated, playback rests and shows it once more in slow motion from another place: from behind the goal, or low from the side. The same happens after a save or a shot against the frame, but only if play stops, and not one after the other. Any key, a click on the picture, the play button or a jump along the timeline ends it at once. The clock stands still meanwhile. There are none at **4×**, in the 2D view, or in a match that is still being played.

![A goal once more](imgs/match/match_replay.png)

In the 2D view a small point shows which way each player faces. A ball in the air is drawn larger and lifted off its shadow. Matches recorded before 3D physics play in both views with the ball on the ground.

### Captions

Captions stand at the lower left, one at a time. A goal names the scorer with his number, the minute, who gave the last pass, and what else he has done in the match; an own goal shows the shirt of the man who scored it. When play stops, the caption says who did what, and the dark line under it what follows and for whom. With a card stands how many fouls he has made.

![Caption for a foul](imgs/match/match_stoppage.png)

| Caption | Followed by |
|--------|-------------|
| Foul, with both players and any card | Free kick or penalty |
| Offside, with the player | Free kick |
| Out of play, or over the bar | Throw-in, corner or goal kick |
| Injury, with the player | Dropped ball |

Playback holds for a moment on fouls, offsides and injuries, because free kicks are often taken quickly.

### Playback controls

The control bar at the bottom lets you scrub through the match timeline. `?` or the button with the question mark shows all keys:

| Key | |
|-----|---|
| Space | Play or pause |
| ← → | 5 seconds back or forward, with Shift 50 |
| , . | One tick back or forward |
| [ ] | To the key event before or after |
| − + | Slower or faster |
| 1 2 3 4 5 | Camera |
| V, F | Flat or 3D, full screen |
| S, L, E | Match report, line-ups, list of events |
| A | Show or hide what is to come |
| M, N, R | Small map, names, replays |

| Control | Description |
|---------|-------------|
| Play / Pause | Start or pause playback. |
| Scrubber | Drag to jump to any point in the recorded timeline. Goals (a ball) and cards of the home team are above the bar, those of the away team below it; a line marks half-time. Behind it, bars show who was on top: for every minute how long the ball was near the goal of the away team (upward) and of the home team (downward). The minute under the mouse stands above the bar. Point at a mark to see who and when, click it to watch the moment. |
| Speed buttons | **0.5×**, **1×**, **2×**, **4×** — playback speed multipliers. |

At half-time the replay rests for a few seconds and shows the score and the scorers with possession, shots, expected goals, corners and fouls so far, and where the shots were taken. It does the same at the end of the match, with buttons to the match report, to all goals once more, and to the start.

![Half-time](imgs/match/match_half_time.png)

### What to watch

The switch next to the timeline chooses how much of a match is played. It works in both views and in bundled replays, and can be changed at any time.

| Level | Plays |
|-------|-------|
| Full match | The whole match. |
| Highlights | Shots, saves, goals, fouls, cards, penalties, free kicks, corners, offsides, substitutions and injuries, each with the seconds around it. |
| Goals | Every goal with the 12 seconds that led to it, and the celebration. |

The timeline shows the parts that will be played, and the event feed lists only what belongs to the level. Point at a button to see how long it takes. Dragging the timeline or clicking an event still goes anywhere; the match then plays on from there and returns to the chosen parts at the next one. When the last part is over, the replay goes to the final whistle.

---

## Event feed

![Event feed](imgs/match/match_live_events_feeds.png)

The list next to the pitch has two settings. **Key events**, the usual one, holds goals with the score, shots, saves, cards, fouls, corners, offsides and substitutions; a shot that was saved or went in has one row. **Every touch** adds passes, tackles and everything else. The choice is remembered.

**Nothing is told in advance.** List, timeline and pressure show the match up to the farthest moment you have watched, and grow with it. The line at the end of the list, or the `A` key, shows what is to come; that is remembered too. **Highlights** and **Goals** can be chosen at any time, without a word about how many there are.

The list follows the playback, unless you point at it. Click an event to go there, or walk through the list with the up and down keys.

Each entry shows the minute (point at it for the tick), the player, the action taken, and any notable outcome. Players without a name appear as team and number. Example events:

| Example | Meaning |
|---------|---------|
| `Pass by Riverside #3 to Riverside #9` | A pass and the man who gets it, or for whom it was meant. |
| `Pass by Riverside #3, 24 m` | A pass that reached nobody, and how far it went. |
| `Interception by Hillcrest #4 from Riverside #3’s pass` | An opponent gets the pass. |
| `Tackle by Hillcrest #3 wins the ball` | A tackle. `(loose ball)`: nobody has it yet; nothing: it failed. |
| `Dribble by Hillcrest #1 stolen by Riverside #2` | A dribble attempt that was intercepted. |
| `Challenge by Riverside #2 wins the ball from Hillcrest #1` | A challenge to a man who is not running at the defender: he has just got the ball, shields it, or turns away. It counts as a tackle, not as a dribble. |
| `Parry by Hillcrest #1 from Riverside #2 (loose ball)` | Goalkeeper parried a shot; ball is loose. |
| `Header by Riverside #9 (8 m, xG 0.12)` | A headed shot. Passes and clearances can be headed too. |
| `Off the crossbar — shot by Riverside #9` | The ball hit the goal frame and stayed in play. |
| `Foul by Hillcrest #4 on Riverside #8 — free kick by Riverside #6` | A foul, with any card, and who takes the free kick. |
| `Foul by Hillcrest #4 on Riverside #9 → Penalty: Riverside #9 to take` | Everyone leaves the area, then `Penalty by Riverside #9` follows. |
| `Corner by Riverside #3 from bottom-right` | A corner kick awarded to Riverside. |
| `Hillcrest #1 held the ball for more than eight seconds — Corner (Riverside)` | A goalkeeper kept the ball in his hands for too long. |
| `Goal kick by Hillcrest #1` | Goal kick taken by Hillcrest's goalkeeper. |

The colour at the left says whose event it is; a foul belongs to the team that made it. The buttons **Both** and the names of the two teams show the events of one team only.

---

## Match report

![Match report](imgs/match/match_stats.png)

The **Statistics** button on the picture, the `S` key, or **Match report** after the final whistle open one page about the match, up to the minute on the screen, also while the match is still being played. Playback rests while you read and goes on when **Back to the match** is clicked. **The whole match** shows everything, for whoever wants to know. When you have seen the end, the page has the whole match at once.

| Part | What it shows |
|------|---------------|
| Result | The score and every goal with minute, scorer, assist and the score after it. Click a goal to watch it. **Goals again** plays all of them. |
| Who was on top | For every two minutes, how long the ball was in the last third before a goal while the defenders did not have it: upward for attacks of the home team, downward for the away team. Goals and red cards are marked. Click to watch from there. |
| Shots | Where every shot was taken; both teams shoot towards their own side of the drawing, whatever half it was. The larger the mark, the better the chance (expected goals). Goals have a ring, shots on target are filled, blocked ones dashed. Click a shot to watch it. |
| In figures | Possession, shots, expected goals, passes and how many arrived, corners, fouls, offsides, saves and cards. |
| Penalties | After a shoot-out: who won it, and every kick; point at one for the taker. The panel at full time has it too. |
| Player of the match | Who did most: goals count for the most, then assists, saves, shots on target, balls won, dribbles and good passes; fouls, cards and own goals count against him, and the winners have a small advantage. The page says what he did, not how many points that is. |

A pass has arrived when a team-mate has the ball next.

### All figures of both teams

Under this heading at the end of the page:

| Stat | Description |
|------|-------------|
| Possession | Percentage of ticks each team held the ball. |
| Goals | Goals scored. |
| Shots | Total shot attempts. |
| Shots on target | Shots that required a save or resulted in a goal. |
| Passes | Total pass actions executed. |
| Tackles | Total tackle attempts. |
| Tackles won | Tackles that successfully won possession. |
| Dribbles | Attempts to take on an opponent: running at him, or past him, towards the goal. Shielding the ball from him does not count. |
| Dribbles won | Successful dribbles past an opponent. |
| Saves held | Goalkeeper saves resulting in a clean catch. |
| Saves parried | Goalkeeper saves that deflected the ball loose. |
| Corners | Corner kicks awarded. |
| Throw-ins | Throw-ins awarded. |
| Goal kicks | Goal kicks awarded. |
| Errors in the strategy | Only shown when there are any: ticks where the `decide()` function failed and `Hold()` was substituted. The error itself is in the action's `details.error` in the recording. |

### Per-player breakdown

The page lists every player of both teams:

| Column | Description |
|--------|-------------|
| Player | Name and shirt number. ↑ marks a substitute who came on. |
| Role | GK / DEF / MID / FWD. |
| Min | Minutes played, for a match of 90. |
| G, A | Goals and assists. |
| Sh, SoT | Shots, and shots on target. |
| Pass | Passes. |
| Tkl, Drb | Tackles and dribbles: won / all. |
| Sav | Saves of a goalkeeper: held / all. |
| Fls, Cards | Fouls, yellow and red cards. |
| Dist | Distance run in metres of simulated time. |
| Err | Errors of the strategy for this player, only when there are any. |

Point at a heading to see what it means. Click a team to fold its players away.

---

## Match output files

Each match is saved under `data/matches/match_<match-id>/` and contains:

| File | Contents |
|------|----------|
| `meta.json` | Match metadata: strategies used, seed, team rosters, final score. Written last: without it the match is still being played, or was cut off. |
| `events.jsonl.gz` | The recording: a line of JSON for every tick, with the positions of players and ball and all actions and their outcomes. Statistics and replay come from it. About 1.5 MB for 18 minutes, 7 MB for 90. `zcat` shows it; [Recordings](design.md#recordings) explains it and how to read it in Python. Matches played before have a much larger `events.jsonl`, which still opens everywhere. |
| `perf.json` | How long the ticks took. |
| `strategy_team_a.<ext>`, `strategy_team_b.<ext>` | The strategies as they were played, archived for reproducibility. |

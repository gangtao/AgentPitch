# Matches

The **Matches** section is where you run individual matches, watch them, and review the results. Find it under **Play**.

---

## Match list

![Match list](imgs/match/match.png)

When no matches have been run yet the page shows a prompt to start your first one. After matches have completed they appear here as a history list, each showing the teams, the score (with penalties), the strategies or the round of the cup, league or arena series it belongs to, the seed, the simulated length and when it was played. Click **+ Start a New Match** to configure and launch a new match.

---

## Starting a match

![Match config](imgs/match/match_config.png)

Clicking **+ Start a New Match** opens the match setup form. Fill in the following fields then click **Start Match**.

| Field | Description |
|-------|-------------|
| **Home / Away** | The two teams. Each brings its own players and its own tactics. The second list shows the tactics of the team; choose another strategy there to try something else. A note appears if that strategy was written for another team, because roles are given to certain players. |
| **Match config** | Pitch, duration and seed (see [Match configs](config.md#match-configs)). Its two teams are filled in if you have not chosen any. |
| **Seed** | Optional. The same seed with the same teams, tactics and config gives the same match again. |
| **Match ID** | Name of this match, filled in for you. Letters, digits, dashes and underscores. |

The form remembers your choices for the next match.

---

## Waiting for the match to start

![Waiting for result](imgs/match/match_waiting_results.png)

After clicking **Start Match** the engine plays the whole match as a background process. The page shows **Waiting for match result** with a running timer, and the match loads by itself when it is finished.

A 5-minute 11v11 match usually takes well under a minute with Python strategies and somewhat longer with JavaScript.

---

## Live view

![Live view](imgs/match/match_liveview.png)

The live view plays the finished match on a top-down pitch or in 3D.

### Scoreboard header

| Element | Description |
|---------|-------------|
| Match ID / Seed | Identifies the match and the random seed used. |
| Score | Current score for the two teams, under their names. |
| Possession | Which team currently holds the ball. |
| Carrier | Player ID of the ball carrier (e.g. `#4`). |
| State | **LIVE** while the match is being simulated, **REPLAY** once it is finished. |
| Clock | Elapsed match time (top) and remaining time (bottom). |
| STATS button | Switch to the statistics view (see below). |

### Pitch

Players are shown as numbered circles in their team's shirt color (see [Teams](config.md#teams)); goalkeepers wear their own. The pitch renders goals at each end, the centre circle, and penalty areas.

### 3D view

The **2D / 3D** switch at the top right of the pitch (or the `V` key) changes the view. The 3D view shows the ball's height and what the players do: their steps follow the distance they cover, and they kick, jump for headers together with their opponent, tackle, slide, take throw-ins over the head, dive, catch, fall after a foul and celebrate. It works the same way in bundled replays.

The event feed on the right folds away with its **›** button or the `E` key, which gives the pitch the whole width. The strip that remains opens it again.

![3D view](imgs/match/match_3d_view.png)

| Control | Function |
|---------|----------|
| TV / CLOSE / BEHIND GOAL / HIGH | Camera presets. All but HIGH follow the ball. TV looks from high up in the stand, as broadcasts do; CLOSE shows the movements of the players. |
| Drag | Turn the camera around the ball. |
| Mouse wheel | Zoom. |
| MAP (or the `M` key) | The whole pitch from above in a small window: both teams, the ball, a ring around the man on the ball, and the part that the camera shows. Drag it where you like; the line in its corner, the button and the key fold it into a small tab, and a click on the tab opens it. Place and state are remembered. |

In the 2D view a small point shows which way each player faces. A ball in the air is drawn larger and lifted off its shadow. Matches recorded before 3D physics play in both views with the ball on the ground.

### Stoppage notices

When play stops, a notice on the pitch says what happened, then what follows. The lower part has the colour of the team that takes the restart.

![Notice for a foul](imgs/match/match_stoppage.png)

| Notice | Followed by |
|--------|-------------|
| Foul, with both players and any card | Free kick or penalty |
| Offside, with the player | Free kick |
| Out of play, or over the bar | Throw-in, corner or goal kick |
| Injury, with the player | Dropped ball |

Playback holds for a moment on fouls, offsides and injuries, because free kicks are often taken quickly.

### Playback controls

The control bar at the bottom lets you scrub through the match timeline.

| Control | Description |
|---------|-------------|
| Play / Pause | Start or pause playback. |
| Scrubber | Drag to jump to any point in the recorded timeline. Tick markers on the bar indicate notable events (goals, cards). |
| Tick counter | Shows the current tick and total ticks (e.g. `T0207 / 2999`). |
| Speed buttons | **0.5×**, **1×**, **2×**, **4×** — playback speed multipliers. |

### What to watch

The switch next to the timeline chooses how much of a match is played. It works in both views and in bundled replays, and can be changed at any time.

| Level | Plays |
|-------|-------|
| ALL | The whole match. |
| KEY MOMENTS | Shots, saves, goals, fouls, cards, penalties, free kicks, corners, offsides and injuries, each with the seconds around it. |
| GOALS | Every goal with the 12 seconds that led to it, and the celebration. |

The timeline shows the parts that will be played, and the event feed lists only what belongs to the level. Point at a button to see how long it takes. Dragging the timeline or clicking an event still goes anywhere; the match then plays on from there and returns to the chosen parts at the next one. When the last part is over, the replay goes to the final whistle.

---

## Event feed

![Event feed](imgs/match/match_live_events_feeds.png)

The event feed next to the pitch lists every event of the match in order, with its minute, and follows the playback.

Each entry shows the minute (point at it for the tick), the acting team and player, the action taken, and any notable outcome. Players without a name appear as team and number. Example events:

| Example | Meaning |
|---------|---------|
| `PASS by Riverside #3 → (63.7, 19.4)` | Player 3 of Riverside passed to that field coordinate. |
| `TACKLE by Hillcrest #3` | Player 3 of Hillcrest attempted a tackle. |
| `DRIBBLE by Hillcrest #1 stolen by Riverside #2` | A dribble attempt that was intercepted. |
| `CHALLENGE by Riverside #2 wins the ball from Hillcrest #1` | A challenge within half a second after a player got the ball. It counts as a tackle, not as a dribble. |
| `PARRY by Hillcrest #1 from Riverside #2 (loose ball)` | Goalkeeper parried a shot; ball is loose. |
| `HEADER by Riverside #9 (xG 0.12, 8 m)` | A headed shot. Passes and clearances can be headed too. |
| `OFF THE CROSSBAR — shot by Riverside #9` | The ball hit the goal frame and stayed in play. |
| `FOUL by Hillcrest #4 → PENALTY: Riverside #9 to take` | Everyone leaves the area, then `PENALTY by Riverside #9` follows. |
| `CORNER by Riverside #3 from bottom-right` | A corner kick awarded to Riverside. |
| `GOAL KICK by Hillcrest #1` | Goal kick taken by Hillcrest's goalkeeper. |

The filter buttons at the top of the feed (**ALL** and the names of the two teams) let you focus on events for one team only. The counter shows how many events are loaded out of the total (e.g. `1157 / 1157`).

---

## Match statistics

![Match stats](imgs/match/match_stats.png)

Click the **STATS** button in the header to switch from the live view to the statistics panel.

### Team summary

The left column shows aggregate statistics for each team side by side:

| Stat | Description |
|------|-------------|
| Possession | Percentage of ticks each team held the ball. |
| Goals | Goals scored. |
| Shots | Total shot attempts. |
| Shots on target | Shots that required a save or resulted in a goal. |
| Passes (attempted) | Total pass actions executed. |
| Tackles | Total tackle attempts. |
| Tackles won | Tackles that successfully won possession. |
| Dribbles | Dribble attempts (moves with the ball against a defender). |
| Dribbles won | Successful dribbles past an opponent. |
| GK saves (caught) | Goalkeeper saves resulting in a clean catch. |
| GK saves (parried) | Goalkeeper saves that deflected the ball loose. |
| Corners | Corner kicks awarded. |
| Throw-ins | Throw-ins awarded. |
| Goal kicks | Goal kicks awarded. |
| Callback failures | Ticks where the `decide()` function failed and `Hold()` was substituted. The error itself is in the action's `details.error` in `events.jsonl`. |

### Per-player breakdown

The right panel lists every player for each team with their individual stats:

| Column | Description |
|--------|-------------|
| # | Squad number. |
| Role | GK / DEF / MID / FWD. |
| G | Goals scored. |
| Sh | Shot attempts. |
| SoT | Shots on target. |
| Pass | Passes attempted. |
| Tkl B/A | Tackles blocked / attempted. |
| Drb B/A | Dribbles won / attempted. |
| GK Sv | Goalkeeper saves (caught / parried). |
| Dist | Total distance run in game units. |
| CK Fail | Callback failures for this player. |

---

## Match output files

Each match is saved under `data/logs/<match-id>/` and contains:

| File | Contents |
|------|----------|
| `meta.json` | Match metadata: config name, strategies used, seed, team rosters, final score. |
| `events.jsonl` | One JSON record per tick: player positions, ball state, all actions and their outcomes. Used to compute stats and replay the match. |
| `strategies/` | Snapshot of the strategy files used for each team, archived for reproducibility. |

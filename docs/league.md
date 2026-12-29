# League

The **League** is a round-robin tournament in which teams play each other on a series of matchdays. Every team meets every other team either once (single round-robin) or twice — home and away (double round-robin). Points accumulate in a standings table, and the team with the most points at the end of all matchdays wins the league.

Find it under **Play → League**.

---

## League list

![League list](imgs/league/league_new.png)

When no leagues have been run the page shows **No leagues yet — create your first league**. Completed and in-progress leagues appear here as a history list. Click **+ New league** to set one up.

---

## Creating a league

![League config](imgs/league/league_config.png)

Fill in the setup form and click **Create League**.

| Field | Description |
|-------|-------------|
| **League Name** | A display name for the league, e.g. `Models League 1`. Up to 64 characters. |
| **Config** | The [conditions](config.md#match-configs) of every match in the league: players per side, length, pitch. Only teams with that number of starting players are offered. |
| **Rounds** | **Single (+1)** — each pair plays once. **Double (+2)** — each pair plays home & away, doubling the total number of matches. |
| **Who plays** | 2 to 32. With an odd number, one team rests on every matchday. Each team brings its players and its strategy; the list shows [what it plays](matches.md#what-a-team-plays). A team without a strategy cannot be chosen, and the reason stands beside it. |

---

## Matchdays view

![League matchdays](imgs/league/league_match_day.png)

Once created, the league view lists all matchdays in order. Each matchday groups the fixtures scheduled for that round. The header shows the league name, format, and current progress (e.g. `Matchday 1 of 21`).

### Matchday status

| Status | Meaning |
|--------|---------|
| Being played | The matchday is currently being played. |
| Not played yet | The matchday is queued and has not started yet. |
| Played | All matches in the matchday have finished. |

The active matchday is expanded automatically to show its fixtures. Future matchdays appear collapsed as "Not played yet".

---

## Matchday details

![Matchday details](imgs/league/league_match_day_details.png)

Expanding a matchday reveals every fixture with its result or current status:

- The score stands between the two teams once the match is over; the winner is in bold.
- **Watch** — opens the match that is being simulated.
- **Replay** — appears on finished matches; click to open the full match view and statistics (see [Matches](matches.md)).
- **–** — shown for matches that have not yet run.

---

## Standings table

![Standings table](imgs/league/league_standing_table.png)

The standings table below the matchday list ranks all teams by points. The header shows the league name, status, format, and current matchday progress.

| Column | Description |
|--------|-------------|
| **#** | Current rank. |
| **Team** | Name of the team. In leagues from before, where a strategy could take part without a team, the name of the strategy. |
| **P** | Matches played. |
| **W** | Wins. |
| **D** | Draws. |
| **L** | Losses. |
| **GF** | Goals for (scored). |
| **GA** | Goals against (conceded). |
| **GD** | Goal difference (GF − GA). |
| **Pts** | Points (3 for a win, 1 for a draw, 0 for a loss). |

Teams are sorted by **Pts** descending. Clicking a team's points total opens the individual match history for that team.

---

## League output files

Each league is saved under `data/leagues/league_<league-id>/`:

| Path | Contents |
|------|----------|
| `league.json` | Tournament metadata: name, config, round format, status, created/completed timestamps, all matchdays with fixtures and results, and the final standings. |
| `matches/<match-id>/` | Standard match output directory for each individual match played (tick log, stats, strategy snapshots — same layout as a standalone match). |

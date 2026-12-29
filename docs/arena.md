# Arena

In the **Arena** two teams play a **series** of 3 or 5 matches. One football match depends a lot on luck; a series shows better which team, or which tactics, are stronger.

A series compares two **teams**: players and strategy together. It only plays. The strategies of both teams stay the same from the first match to the last, and no LLM is called. Find it under **Play → Arena**. Build the [teams](config.md#teams) and their [strategies](strategies.md) first.

---

## Series list

![Arena list](imgs/arena/arena_new.png)

Each entry shows the two teams, the score in matches, the number of matches, the config, the status (**Running**, **Finished** or **Failed**, with the reason) and the start time.

---

## Starting a series

![New series](imgs/arena/arena_config.png)

| Field | Description |
|-------|-------------|
| **Series length** | 3 or 5 matches. The team that wins more matches wins the series. |
| **Config** | Players per side, length and pitch of every match of the series. Only teams with that number of starting players are offered. |
| **Home / Away** | The two teams. Below each stands [what it plays](matches.md#what-a-team-plays). |
| **Seed** | Optional. Match 1 uses this seed, match 2 the next number, and so on. Without it, the seed of the config is used. |

**Two strategies, the same players.** Click **Duplicate** beside a team in Design → Teams, give the copy the other strategy, and let the two play a series. **Two squads, the same strategy.** Give both teams the same strategy in Design.

Every match has its own seed, so the matches of a series differ. The same teams, strategies, config and seed give exactly the same series again. To compare two teams more thoroughly, start several series with seeds that do not overlap, for example 100, 200 and 300.

---

## Watching a series

![Series running](imgs/arena/arena_1.png)

The page shows the score, the result of each match, and which match is being played, with a link to watch it live. A finished match opens as a replay with statistics (see [Matches](matches.md)).

![Series finished](imgs/arena/arena_complete.png)

At the end the page shows who won the series and the goals over all matches. The last line names the strategies that were played, because a team may get another one later. If both teams won equally many matches, the series is level.

---

## From the command line

```bash
agent-pitch run --config data/configs/11v11-18min.yaml --season-length 5 --team-a red --team-b blue
```

Each team plays its own strategy. `--strategy-a FILE` and `--strategy-b FILE` replace it for this run.
Add `--seed 100` to choose the seed of the first match.

---

## Files

A series is saved in `data/arena/series_<series-id>/`:

| File | Contents |
|------|----------|
| `series.json` | Teams, strategies, config, status, start and end, and the result and seed of every match |
| `events.jsonl` | Start and end of the matches, streamed to the page while the series runs |

The matches themselves are in `data/matches/match_<series-id>-m1/` and so on, with a copy of the strategies they played.

Until version 0.6, an LLM wrote the strategies of a series and changed them after every match. Those series can still be opened, and their matches still replay.

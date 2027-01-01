# Tactics packs

A **tactics pack** is one file with teams and the tactics written for them: a single club, a whole league, or any other collection. Import it, and its teams can be chosen in matches, cups, and leagues at once.

Agent Pitch itself comes with four invented teams only. Packs are how everything else gets in, and how you pass your own teams on.

---

## Import a pack

In the app, open **Design → Teams** and click **Import a pack**. On the command line:

```bash
agent-pitch pack install river-league-1.0.pitchpack --data-dir ./data
```

The list of teams then starts with the installed packs. Click one to [look at its teams and players](config.md#looking-at-teams), to compare them, and to change them.

- **Play.** Wherever you choose a team, the teams of a pack stand together under its name. A new league has **Choose all** for each pack, a new cup draws its places from one.
- **Update.** Import the newer version. Teams and tactics that the new version no longer has are removed.
- **Remove.** Click **Remove**, or run `agent-pitch pack remove <id>`. This is refused while one of your teams still plays a strategy from the pack.

### Your own files are safe

Nothing you have made or changed is overwritten or deleted unasked. If a team or strategy of the same name is yours, or you have changed one of the pack, the import stops and lists it:

| Choice | Command line | Result |
|---|---|---|
| Keep mine, import the rest | `--on-conflict keep` | Your version stays. |
| Replace them | `--on-conflict replace` | The version of the pack takes its place. |
| Cancel | | Nothing changes. |

The page of a pack marks the teams you have changed. **Back to the version of the pack**, on the page of such a team, gives its squad and its strategy back as the pack brought them. It is there for packs imported with this version or a later one; import an older one again first.

Removing a pack leaves what you have changed. A team that came with two packs stays until both are gone.

### Packs from strangers

A pack contains code: the strategies. They run in the same [sandbox](design.md) as all strategies, without access to your files or the network. An import only accepts the files listed below, limits their size, and checks teams and configs like the editor does. A pack with anything wrong in it is refused as a whole.

---

## Make a pack

```bash
agent-pitch pack build otters herons \
  --id river-league --name "River League" --version 1.0 --kind league \
  --data-dir ./data
```

This takes the teams `otters` and `herons` from the data folder, each with the strategy it plays, and writes `river-league-1.0.pitchpack`. The same content always gives the same file.

| Option | Meaning |
|---|---|
| `--id` | Identifies the pack for updates. Lower-case letters, digits, `_` and `-`. |
| `--name`, `--version` | What people see. |
| `--kind` | `club`, `league`, `tournament` or `collection` (default). |
| `--config` | Also include this match config. Seldom needed: the [built-in ones](config.md#match-configs) fit most teams. Can be repeated. |
| `--languages` | A folder with names and notes in [other languages](#other-languages): `zh.yaml`, … |
| `--season`, `--author`, `--description`, `--license` | Optional. |
| `--out` | File to write. |

---

## Format

A zip file with the ending `.pitchpack`:

```
pack.yaml
teams/<slug>.yaml           required, at least one
strategies/<name>.py        .py, .js, .rs, or .yaml for a described tactic
configs/<name>.yaml         optional: conditions of a match, not needed to play the teams
lang/<language>.yaml        optional: names and notes in another language
```

```yaml
# pack.yaml
format: 1
id: river-league
name: River League
version: '1.0'
kind: league
season: 2026-27             # this and the rest are optional
author: Jane
description: Two teams from the river.
license: CC-BY-4.0
```

- Teams and match configs are the files that the app saves in `data/configs/`. `team_id` equals the file name.
- Packs from before often bring a match config that names two of their teams. It is installed like the other files; if it only repeats a built-in config, it is [not in the lists](config.md#configs-from-older-versions-and-from-packs). An update without it removes it, unless you have changed it.
- A strategy that a team names has to be in the pack. A team without one cannot be chosen under Play until somebody gives it a strategy.
- `README.md` and `LICENSE` may be included and are ignored. Any other file makes the pack invalid.
- Limits: 1 MB for each file, 30 MB and 1000 files for the pack.

The data folder records what came from a pack in `data/packs/<id>.json`, and keeps its teams and strategies as they came in `data/packs/<id>.zip`.

### Other languages

A pack can bring its names and notes in more languages than one. The file is called like the language: `lang/zh.yaml` for Chinese, `lang/en.yaml` for a pack that is written in another language than English.

```yaml
# lang/zh.yaml
name: 河流联赛                    # the pack itself
description: 两支来自河边的球队。
season: 2026-27 赛季
names:                            # any other name: the author, a coach, a ground
  Jane Wade: 简·韦德
teams:
  otters:                         # like the file teams/otters.yaml
    name: 河獭队
    players:                      # by the name in the team file, substitutes as well
      Ola Reed: 奥拉·里德
strategies:
  otters:                         # like the file strategies/otters.yaml
    name: 急流
    description: 前场抢下球，马上向前打。
    notes:                        # by place or group, like `note` in the description
      ST: 回撤接应，给边锋让出空当。
```

- Everything is optional. What is missing is shown as it is in the pack, and a pack without `lang/` works as before.
- A team, player or strategy that the pack does not have is an error, so that a misspelt name does not go unnoticed.
- The team, strategy and config files stay as they are. The app only shows the other names: in lists and forms, on the scoreboard and the pitch, in the event feed, the statistics, cups and leagues. Matches that were recorded before the translation came show it too. A copy of a team from the pack ([Duplicate](config.md#creating--editing-a-team)) keeps the other names of its players, also when you rename the copy; the name of the copy itself is not translated. The same goes for a team of the pack that you rename. A name, description or note of a strategy that you rewrite is shown as you wrote it.
- [Exported replays](matches.md) carry the names of their two teams in every language the pack has.
- A version of Agent Pitch that does not know `lang/` yet refuses such a pack.

## HTTP

| Request | Does |
|---|---|
| `GET /api/packs` | Installed packs with their teams and what you have changed |
| `POST /api/packs` | Installs the pack in the body (`Content-Type: application/zip`). `409` lists conflicts; repeat with `?on_conflict=keep` or `replace`. |
| `DELETE /api/packs/<id>` | Removes a pack |
| `POST /api/packs/<id>/teams/<slug>/restore` | Gives a team and its strategy back as the pack brought them |
| `GET /api/browse` | All teams, strategies and packs at once, for the pages under Design → Teams |
| `GET /api/packs/names` | Language → the names that installed packs translate |

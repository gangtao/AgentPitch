# Club set, December 2026

Nine clubs with their current line-ups and playing styles: the Premier League's big six (Arsenal, Manchester City, Liverpool, Chelsea, Tottenham, Manchester United) plus Real Madrid, Barcelona and Atlético Madrid. The 14 opponents of their last matches are included too.

The set exists to compare the simulation with reality. Every fixture is replayed with the real starting eleven and the real substitutes, and the result is compared with what happened.

```bash
python tools/reality_check.py --seeds 2                  # all 22 fixtures
python tools/reality_check.py --only barcelona --seeds 8
python tools/season_check.py --rounds 1                  # round robins against the season averages
python clubs2026/build.py                                # after editing data/ or the template
```

To use a team in the app, copy `teams/<club>.yaml` to `data/configs/teams/` and `strategies/<club>.py` to `data/strategies/`.

## Files

| Path | Content |
|---|---|
| `data/real_matches.json` | The last three league and Champions League matches of each club (22 fixtures): score, goals, line-ups, substitutes and team statistics. Source: Sportradar, retrieved 24 December 2026. Domestic cups are left out because the line-ups were heavily rotated. |
| `data/players.txt` | Ratings of 330 players. **These are estimates**, not official data. |
| `data/shirt_numbers.yaml` | Real shirt numbers of 2026-27, with sources. Six players of the opponents could not be found and have a free number. |
| `data/season_averages.csv` | Averages per match of all 23 clubs in 2026-27 up to 24 December 2026, with sources |
| `data/season_details.csv` | Crosses, long balls, dribbles, tackles, clearances, blocked shots and shot location of the same season, where a source was found |
| `data/tactics.yaml` | Formation and tactical settings of each club |
| `strategies/club.py.tmpl` | The strategy all clubs share; the settings make them play differently |
| `teams/`, `strategies/*.py` | Built from the files above by `build.py` |

## How the nine clubs play

| Club | Coach | Shape | Style | Source |
|---|---|---|---|---|
| Arsenal | Mikel Arteta | 4-2-3-1 | High press triggered by square passes, a pivot drops between the centre-backs, overlapping full-backs, wingers tuck in | [Goal](https://www.goal.com/en-ug/news/-arsenal-manchester-city-tactics-board-mikel-arteta-tactical-enzo-maresca-/bltfac889eb29463998) |
| Manchester City | Enzo Maresca | 4-2-3-1 | 3-2-5 with the ball, 63% average possession, slow circulation until a winger is isolated | [Goal](https://www.goal.com/en-us/news/man-city-vs-chelsea-match-analysis/blt7d8449363c5d1587), [The Hard Tackle](https://thehardtackle.com/round-up/2026/12/11/manchester-city-vs-chelsea-preview-prediction-probable-lineups-tactics-team-news-key-stats/) |
| Liverpool | Andoni Iraola | 4-2-3-1 | Man-oriented press in a 4-4-2, direct attacks, early crosses, wingers one against one | [Coaches' Voice](https://learning.coachesvoice.com/cv/andoni-iraola-liverpool-tactics-style-of-play/) |
| Chelsea | Xabi Alonso | 4-2-3-1 | Controlled build-up, Palmer in the right half-space | [Man City](https://www.mancity.com/news/mens/chelsea-opta-analysis-december-2026-63932497) |
| Tottenham | Roberto De Zerbi | 4-2-3-1 | High line, midfielders run beyond the striker | [Coaches' Voice](https://learning.coachesvoice.com/cv/tottenham-arsenal-tactics-december-2026/) |
| Manchester United | Mauricio Pochettino | 4-2-3-1 | Mid-block, left winger stretches play, Fernandes drifts, wide areas poorly covered | [Goal](https://www.goal.com/en-sg/news/arsenal-manchester-united-the-tactics-board-mikel-arteta-mauricio-pochettino-bruno-fernandes-/blt3d113c94433e3097) |
| Real Madrid | José Mourinho | 4-2-3-1 | Attacks down the left, early balls behind the defence for Mbappé, Valverde at right-back | [Goal](https://www.goal.com/en-us/news/valencia-vs-real-madrid-the-tactics-board-arda-guler-passing-kylian-mbappe-runs-behind-break-down-aguirre-back-five-mourinho-men-draw-level-barcelona/bltf2fc6a4d3eefc843) |
| Barcelona | Hansi Flick | 4-2-3-1 | Extreme high line and press, Raphinha as a roaming striker, attacks down the left | [Goal](https://www.goal.com/en/news/barcelona-vs-manchester-city-the-tactics-board-flick-s-left-side-plan-and-raphinha-s-strike-sink-maresca/blt5038e2be7b353bdc) |
| Atlético Madrid | Diego Simeone | 4-4-2 | Compact block, trap when the pivot receives, second balls | [Goal](https://www.goal.com/en-us/news/atletico-madrid-barcelona-the-tactics-board-fermin-lopez-dismantle-simeone-block-/bltf0d1fda2682c8e64) |

The settings of the 14 opponents started as guesses based on their line-ups and were then fitted to their season averages.

## How the settings were found

`tools/calibrate_clubs.py play` simulates round robins in which the settings of all clubs are shifted at random. `fit` estimates from these matches what each setting does and suggests the settings that bring every club closest to its season. Settings known from the reports above may only move a little. A setting whose effect is not significant stays where it is.

```bash
python tools/calibrate_clubs.py play --rounds 2 --out /tmp/cal   # several hours of CPU time
python tools/calibrate_clubs.py fit --out /tmp/cal
```

Both can also run on GitHub's machines: push to a branch named `sim/...` or start the *Simulate* workflow by hand. 18 machines share the matches, so a season takes about five minutes. A file `.github/simulate.env` on the branch selects the tool and its arguments:

```
TOOL=calibrate_clubs
ARGS=--rounds 6 --first-seed 20001
```

These tools run the strategies of this repository without the sandbox (`tools/trusted_strategies.py`). That is about three times faster, and the matches are identical.

## Results

Simulated matches last 14 minutes, which gives about as many goals and shots as a real match. The seeds were not used while tuning.

### Against whole seasons

One round robin per league: each of the 20 Premier League and La Liga clubs plays every other club of its league in the set. The last block shows real / simulated averages per match.

```
91 simulated matches, 20 clubs

per club and match      real     sim  sim/real    spread r/s  correlation
possession             51.58   50.00      0.97    8.14/7.60          0.96
shots                  14.11   14.15      1.00    3.10/2.89          0.56
shots_against          13.32   14.15      1.06    2.52/4.47          0.84
on_target               4.83    4.75      0.98    1.27/1.58          0.65
on_target_against       4.55    4.75      1.04    0.96/1.88          0.71
corners                 5.25    2.87      0.55    1.22/0.90          0.46
fouls                  11.74   11.35      0.97    1.46/2.59          0.67
offsides                2.01    1.05      0.52    0.57/1.26          0.38
yellow                  2.10    2.16      1.03    0.39/0.61          0.18
xg                      1.60    1.65      1.03    0.53/0.53          0.67
xg_against              1.43    1.65      1.16    0.31/0.53          0.64
passes                403.81  135.07      0.33   98.94/22.34         0.88

real/sim              possession         shots       against       corners         fouls      offsides     goals sim
barcelona              68.9/64.6     20.5/16.5       7.4/8.2       6.3/2.9     10.4/10.2       2.2/3.6      2.9-0.8
atletico_madrid        57.2/56.1     15.9/18.8      11.3/9.5       5.6/3.4     11.8/10.9       2.2/0.0      1.9-1.1
real_madrid            55.2/51.7     18.1/19.6      11.7/7.9       7.1/4.6       8.6/5.2       2.5/4.5      2.5-0.4
real_sociedad          52.8/54.5     15.0/14.0     14.8/15.5       6.7/1.4     11.5/12.0       1.7/0.9      1.2-1.4
malaga                 48.2/43.4      11.2/9.9     16.3/21.5       4.9/2.2     11.7/10.2       2.1/0.4      0.9-3.4
celta                  48.1/48.5     10.8/12.1     14.3/15.1       3.5/1.4     12.7/14.6       3.1/0.5      0.5-1.5
deportivo              45.2/43.2     11.1/16.4     15.2/15.8       5.1/2.8      11.8/7.0       1.2/0.2      1.2-1.4
valencia               43.3/43.5      9.7/15.1     15.8/21.1       3.9/2.6     13.7/10.1       2.6/0.6      1.2-1.1
osasuna                43.2/44.4     11.3/10.9     14.5/18.6       3.4/2.0     14.5/14.8       2.0/0.0      0.9-2.2
man_city               62.4/61.9     15.5/16.5      10.0/6.4       6.2/4.3      11.2/8.3       1.4/0.1      3.3-0.5
tottenham              62.1/60.5     15.4/14.0     12.1/10.1       7.1/4.2     13.5/13.7       2.1/1.9      2.1-1.5
arsenal                58.3/55.7     13.4/14.3      12.3/9.0       5.0/3.6      10.2/9.0       3.1/3.2      1.9-1.1
man_united             54.7/56.5     19.1/16.1     12.4/12.5       6.0/2.5     11.2/11.4       1.8/0.1      1.6-0.9
liverpool              54.4/49.3     17.8/14.0     13.5/15.0       6.6/3.3     13.6/15.6       1.9/1.6      1.6-2.0
chelsea                53.1/50.6     14.4/13.5     12.2/14.7       5.8/2.0      9.4/10.3       1.4/0.7      1.6-2.0
bournemouth            50.8/49.5     15.6/14.5     10.7/12.0       5.6/3.4     13.1/13.1       1.4/0.7      1.2-1.1
aston_villa            49.9/47.6     13.8/12.5     14.9/16.2       4.7/2.8     11.9/11.9       1.1/1.0      1.0-2.5
leeds                  48.8/43.5     13.1/12.3     12.1/14.9       4.4/3.2     12.4/13.0       2.5/0.4      1.8-1.5
crystal_palace         43.6/40.9     10.1/15.3     18.6/18.4       2.9/3.1     10.8/11.8       2.2/0.4      0.7-2.1
hull                   31.4/33.9      10.3/6.8     16.1/20.6       4.2/1.7     10.8/13.7       1.4/0.1      0.4-2.0
```

The league averages are close to reality, and possession puts the clubs in the right order (correlation 0.96). Each club plays only 8 to 10 matches here, so a difference of two shots or one corner can be chance.

### Against the last three matches

22 fixtures, three seeds each:

```
22 fixtures, 66 simulated matches

                                   real      sim  sim/real
goals per match                    3.32     3.03      0.91
shots per match                   26.09    26.14      1.00
shots on target %                 39.02    34.03      0.87
shots blocked %                   25.96    28.41      1.09
goals per shot %                  12.72    11.59      0.91
goals per shot on target %        32.59    34.07      1.05
headed goals %                    17.81    19.50      1.10
penalty goals %                   10.96    11.00      1.00
corners per shot                   0.39     0.26      0.65
offsides per shot                  0.15     0.09      0.60
fouls per shot                     1.11     0.89      0.80
yellow cards per foul              0.16     0.20      1.30
throw-ins per shot                 1.13     0.25      0.22
goal kicks per shot                0.58     0.24      0.41
possession gap                    19.36    19.09      0.99
goal difference                    1.68     1.79      1.06
draws %                           27.27    19.70      0.72
wins by 3+ %                      27.27    30.30      1.11
home goal share %                 53.42    47.00      0.88

possession correlation                  0.82
possession error                        6.07
shot share correlation                  0.49
goal difference correlation             0.51
chance given to the real result %      42.42
Brier score (0.67 = guessing)           0.84
```

What still differs from reality:

- **Corners and offsides** are about half as frequent as in real matches.
- **Throw-ins, goal kicks and passes** are far fewer, because a match is packed into 14 minutes.
- **Clubs that shoot more or less than their possession suggests.** Crystal Palace, Valencia and Deportivo shoot too often, Liverpool and Hull too rarely.
- **The result of a single match** cannot be predicted. The Brier score is no better than guessing.

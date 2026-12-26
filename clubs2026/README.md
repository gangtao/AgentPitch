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
| `data/stars.csv` | Goals, assists, shots, dribbles and key passes of 53 influential players per 90 minutes, with sources |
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

### The 14 opponents

| Club | Coach | Shape | Style | Source |
|---|---|---|---|---|
| Bournemouth | Marco Rose | 4-2-3-1 | Quick vertical attacks after high regains, Truffert crosses from the left, Rayan and Tavernier shoot from wide roles around Evanilson | [Sports Mole, matchday 16](https://www.sportsmole.co.uk/football/bournemouth/preview/bournemouth-vs-coventry-prediction-team-news-lineups_611340.html), [Opta Analyst, 4 Nov](https://theanalyst.com/articles/bournemouth-marco-rose-blossoming-stats) |
| Crystal Palace | Thomas Frank | 3-4-2-1 | Compact 3-4-2-1 block, Wharton passes from deep, long balls to Mateta as hold-up striker, Pino and Osorio behind him | [FFScout, 18 Nov](https://www.fantasyfootballscout.co.uk/2026/11/18/what-can-fpl-managers-expect-from-thomas-frank-at-crystal-palace), [World Soccer Talk](https://worldsoccertalk.com/amp/news/crystal-palace-vs-manchester-united-lineups-for-the-2026-27-premier-league-match) |
| RB Leipzig | Martín Demichelis | 4-3-3 | 4-3-3, aggressive but leaky midfield press, very high full-backs, quick breaks through Nusa and Gruda, Nkunku drops between the lines | [Flashscore](https://www.flashscore.com/news/soccer-champions-league-why-defeat-at-the-bernabeu-could-lead-to-demichelis-dismissal-at-rb-leipzig/ARmEm8SI/), [ZDF, Dortmund match](https://zdfheute.de/sport/fussball-bundesliga/bundesliga-rb-leipzig-borussia-dortmund-demichelis-100.html) |
| Leeds United | Daniel Farke | 3-4-2-1 | Compact back three, long and early balls to target man Calvert-Lewin, many crosses, Ampadu's long throws, most dangerous from set pieces | [Opta Analyst, 20 Nov 2026](https://theanalyst.com/articles/leeds-united-daniel-farke-hardest-teams-to-beat-premier-league), [FourFourTwo, 18 Dec 2026](https://fourfourtwo.com/person/coaches-managers/leeds-united-nearly-sacked-daniel-farke-days-after-promotion-but-18-months-on-he-has-them-eyeing-europe) |
| FC Porto | Francesco Farioli | 4-3-3 | 4-3-3, full-backs move inside in build-up, Rosario drops for a compact back five, many runners in the box, Veiga's set pieces | [FCUpdate, 20 Oct 2026](https://www.fcupdate.nl/voetbalnieuws/2026/10/dit-moet-psv-weten-over-de-champions-league-tegenstander-fc-porto), [A Bola headline](https://www.abola.pt/noticias/fc-porto-um-dragao-bicefalo-sem-plano-alternativo-2026102114260630025) |
| Aston Villa | Unai Emery | 4-2-3-1 | 4-2-3-1, passes and presses as a unit, very few crosses, Manzambi and McGinn behind Jackson, short of ideas against low blocks | [Read Aston Villa, 21 Dec](https://readastonvilla.com/2026/12/21/aston-villa-predicted-line-up-chelsea/index.md), [Read Aston Villa, 26 Nov](https://readastonvilla.com/2026/11/26/unai-emery-aston-villa-tactical-problems/index.md) |
| Hull City | Sergej Jakirović | 5-4-1 | Five defenders in a deep block, least possession in the league, long balls to target man McBurnie, very efficient finishing, Tzolakis in goal | [Football Faithful, December](https://thefootballfaithful.com/hull-city-xi-vs-manchester-city/), [Reuters via Khaleej Times, December](https://www.khaleejtimes.com/sports/football/no-ball-no-problem-for-high-flying-hull-ahead-of-man-city-trip) |
| Deportivo | Antonio Hidalgo | 4-4-2 | 4-4-2 that adapts to the opponent, sits back, breaks with wingers Mella and Yeremay, Aubameyang and Nsongo up front | [Comuniate guide, autumn](https://www.comuniate.com/noticias/36960/guia-fantasy-del-real-club-deportivo-de-a-coruna-202627-plantilla-once-tipo-y-jugadores-recomendables-actualizado-1-paron-selecciones), [El Gol Digital, 12 Dec](https://www.elgoldigital.com/futbol/rc-deportivo-coruna/yeremay-depor-hidalgo-posicion-athletic-riazor/) |
| Osasuna | Jagoba Arrasate | 3-4-2-1 | Intense and direct, many accurate crosses to target man Budimir, dangerous set pieces, back five only against the strongest opponents | [Flashscore, December](https://www.flashscore.es/noticias/futbol-laliga-arrasate-previa-real-madrid-osasuna-jornada-16/SnYNBezH/), [Comuniate guide, autumn](https://www.comuniate.com/noticias/36921/guia-fantasy-de-ca-osasuna-202627-plantilla-once-tipo-y-jugadores-recomendables-actualizado-1o-paron-selecciones) |
| Real Sociedad | Pellegrino Matarazzo | 4-3-3 | 4-3-3 that presses zonally in a short 4-4-2, Sergio Gómez attacks from left-back, Kubo creates, Oyarzabal finishes | [Comuniate guide, autumn](https://www.comuniate.com/noticias/36936/guia-fantasy-de-la-real-sociedad-202627-plantilla-once-tipo-y-jugadores-recomendables-actualizado-1-paron), [El Gol Digital, 27 July 2026](https://www.elgoldigital.com/futbol/real-sociedad/real-sociedad-matarazzo-presion-menos-uno-pretemporada-2026/) |
| Málaga | Juanfran Funes | 4-4-2 | Wants the ball, built around two strikers Chupete and Niño, punished for cheap losses, fragile when defending deep | [Futbol Fantasy](https://www.futbolfantasy.com/laliga/noticias/155759-funes-analiza-la-reaccion-del-malaga-la-falta-de-confian), [autumn guide](https://www.comuniate.com/noticias/36926/guia-fantasy-del-malaga-202627-plantilla-once-tipo-y-jugadores-recomendables-actualizado-1o-paron) |
| Celta Vigo | Claudio Giráldez | 3-4-2-1 | 3-4-2-1 with wing-backs, short build-up from the back, immediate pressing after losses, constant rotation, weak at set pieces | [Il Foglio, 15 Oct 2026](https://www.ilfoglio.it/en/sport/2026/10/15/news/the-transformations-of-claudio-giraldez-the-manager-at-the-helm-of-celta-vigo--410538), [December headline](https://www.comuniate.com/noticias/39867/giraldez-resiste-en-el-celta-las-claves-de-una-confianza-que-no-se-rompe) |
| Valencia | Javier Aguirre | 4-4-2 | Sits deep, Guerra starts the counters, Danjuma runs into space, better away than at home, struggles when it must create | [El Gol Digital, 5 Nov](https://www.elgoldigital.com/futbol/valencia-cf/aguirre-defensa-cinco-valencia-real-madrid/), [autumn guide](https://www.comuniate.com/noticias/36972/guia-fantasy-del-valencia-cf-202627-plantilla-once-tipo-y-jugadores-recomendables-actualizado-1o-paron) |
| PSV | Peter Bosz | 4-3-3 | Wants the ball, Perišić and Van Bommel attack from the wings, Wanner between the lines, centre-backs often exposed | [World Soccer Talk, 24 Nov](https://worldsoccertalk.com/news/real-madrid-vs-psv-lineups-for-the-2026-27-uefa-champions-league-match/), [FCUpdate, October](https://www.fcupdate.nl/voetbalnieuws/2026/10/psv-peter-bosz-matige-seizoensstart-uitslagen-analyse) |

Osasuna normally play with a back four; their only line-up in the set is the back five of the match at Real Madrid. Where the reports say nothing about a setting, it was fitted to the season averages.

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

Simulated matches last 16 minutes, which gives about as many goals and shots as a real match. The seeds were not used while tuning.

### Against whole seasons

Two round robins per league: each of the 20 Premier League and La Liga clubs plays every other club of its league in the set twice. The last block shows real / simulated averages per match.

```
182 simulated matches, 20 clubs

per club and match      real     sim  sim/real    spread r/s  correlation
possession             51.58   50.00      0.97    8.14/5.23          0.95
shots                  14.11   13.83      0.98    3.10/2.85          0.81
shots_against          13.32   13.83      1.04    2.52/4.37          0.83
on_target               4.83    3.86      0.80    1.27/0.94          0.67
on_target_against       4.55    3.86      0.85    0.96/1.19          0.68
corners                 5.25    5.31      1.01    1.22/1.82          0.69
fouls                  11.74    9.45      0.81    1.46/1.71          0.83
offsides                2.01    1.98      0.99    0.57/0.83          0.81
yellow                  2.10    1.83      0.87    0.39/0.46          0.22
xg                      1.60    1.58      0.99    0.53/0.44          0.71
xg_against              1.43    1.58      1.10    0.31/0.49          0.49
passes                403.81  153.89      0.38   98.94/23.51         0.78
pass_completion        83.95   79.63      0.95    4.95/4.38          0.72
crosses                17.28   12.36      0.72    3.03/4.46          0.39
inside_box              9.42    9.64      1.02    1.64/2.08          0.81
blocked                 4.21    3.69      0.88    1.27/0.65          0.47
long_balls             48.95   22.91      0.47    7.69/7.41          0.64
dribbles               15.20   36.05      2.37    3.44/3.13         -0.42
tackles                16.58   53.01      3.20    1.80/5.94          0.20
clearances             23.32   11.52      0.49    4.39/3.91          0.68

real/sim              possession         shots       against       corners         fouls      offsides    completion        in box     goals sim
barcelona              68.9/58.3     20.5/21.4       7.4/6.0       6.3/9.6      10.4/9.6       2.2/1.9     91.0/83.0             -      2.6-0.3
atletico_madrid        57.2/57.1     15.9/14.6     11.3/11.6       5.6/8.6      11.8/8.2       2.2/2.1     88.1/82.8             -      1.2-0.9
real_madrid            55.2/53.4     18.1/13.4      11.7/8.4       7.1/4.9       8.6/6.2       2.5/2.9     89.5/79.8             -      2.2-0.8
real_sociedad          52.8/51.1     15.0/13.1     14.8/11.7       6.7/5.2     11.5/10.1       1.7/2.4     87.1/81.1             -      1.2-1.4
malaga                 48.2/49.6     11.2/12.9     16.3/16.5       4.9/4.9      11.7/7.6       2.1/2.2     85.3/81.4             -      0.9-1.9
celta                  48.1/46.6     10.8/10.9     14.3/14.6       3.5/2.6     12.7/11.6       3.1/3.2     86.2/78.3             -      0.4-1.6
deportivo              45.2/46.9     11.1/13.8     15.2/16.3       5.1/4.7     11.8/11.4       1.2/0.6     84.0/77.5             -      1.3-1.4
valencia               43.3/42.7      9.7/12.1     15.8/20.2       3.9/3.9     13.7/10.6       2.6/3.1     81.4/74.3             -      1.2-1.6
osasuna                43.2/44.4      11.3/9.7     14.5/16.6       3.4/2.9     14.5/11.8       2.0/2.0     81.1/76.9             -      0.4-1.7
man_city               62.4/53.4     15.5/12.9     10.0/10.8       6.2/7.2      11.2/8.7       1.4/1.9     88.2/81.4     11.8/10.4      2.1-0.8
tottenham              62.1/54.4     15.4/16.4     12.1/10.8       7.1/7.0     13.5/10.4       2.1/2.0     88.1/82.4      9.7/11.5      1.5-1.1
arsenal                58.3/55.9     13.4/13.9     12.3/10.8       5.0/5.5      10.2/7.2       3.1/3.5     85.6/82.7      9.6/11.2      1.8-1.1
man_united             54.7/53.9     19.1/19.6     12.4/13.2       6.0/5.5      11.2/9.3       1.8/1.3     83.6/86.7     11.2/12.4      1.4-1.1
liverpool              54.4/52.1     17.8/16.4     13.5/12.2       6.6/6.8     13.6/11.8       1.9/1.3     83.8/81.8     11.4/11.2      1.2-1.5
chelsea                53.1/52.0     14.4/13.5      12.2/9.2       5.8/5.8       9.4/6.7       1.4/1.3     85.5/80.6       9.3/9.9      1.4-0.8
bournemouth            50.8/50.5     15.6/13.7     10.7/12.7       5.6/5.3     13.1/10.2       1.4/1.4     80.0/82.5       9.8/9.4      0.9-1.3
aston_villa            49.9/49.4     13.8/13.7     14.9/14.5       4.7/5.5      11.9/9.1       1.1/1.4     83.7/78.0       9.1/9.3      1.4-1.6
leeds                  48.8/47.6     13.1/13.1     12.1/15.2       4.4/3.7     12.4/11.7       2.5/3.4     80.0/82.3       8.4/7.2      1.1-1.6
crystal_palace         43.6/44.2     10.1/12.9     18.6/21.4       2.9/4.0      10.8/8.6       2.2/0.9     79.0/73.2       6.9/8.7      1.8-2.3
hull                   31.4/36.6      10.3/8.8     16.1/24.1       4.2/2.5      10.8/8.4       1.4/1.1     67.7/66.3       6.4/4.8      0.6-2.0
```

Shots, corners, offsides, expected goals and shots from inside the box are within a few percent of reality, and possession, shots, fouls and offsides put the clubs in the right order. Still off: fouls and shots on target (a fifth too few), crosses (a quarter too few), Barcelona and Manchester City do not dominate the ball enough. Dribbles and tackles are counted per duel here and cannot be compared one to one.

### Against the last three matches

22 fixtures, three seeds each:

```
22 fixtures, 66 simulated matches

                                   real      sim  sim/real
goals per match                    3.32     2.58      0.78
shots per match                   26.09    25.36      0.97
shots on target %                 39.02    29.63      0.76
shots blocked %                   25.96    25.15      0.97
goals per shot %                  12.72    10.16      0.80
goals per shot on target %        32.59    34.27      1.05
headed goals %                    17.81    22.94      1.29
penalty goals %                   10.96     9.41      0.86
corners per shot                   0.39     0.39      0.99
offsides per shot                  0.15     0.14      0.95
fouls per shot                     1.11     0.68      0.61
yellow cards per foul              0.16     0.19      1.23
throw-ins per shot                 1.13     0.37      0.33
goal kicks per shot                0.58     0.34      0.60
possession gap                    19.36    16.02      0.83
goal difference                    1.68     1.39      0.83
draws %                           27.27    22.73      0.83
wins by 3+ %                      27.27    15.15      0.56
home goal share %                 53.42    45.88      0.86

possession correlation                  0.71
possession error                        7.66
shot share correlation                  0.56
goal difference correlation             0.65
chance given to the real result %      43.94
Brier score (0.67 = guessing)           0.81
```

What still differs from reality:

- **Shots on target and fouls** are too rare, **crosses** too.
- **Throw-ins, goal kicks and passes** are far fewer, because a match is packed into 16 minutes.
- **The result of a single match** cannot be predicted.

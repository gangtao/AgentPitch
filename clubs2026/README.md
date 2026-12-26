# Club set, December 2026

Nine clubs with their current line-ups and playing styles: the Premier League's big six (Arsenal, Manchester City, Liverpool, Chelsea, Tottenham, Manchester United) plus Real Madrid, Barcelona and Atlético Madrid. The 14 opponents of their last matches are included too.

The set exists to compare the simulation with reality. Every fixture is replayed with the real starting eleven and the real substitutes, and the result is compared with what happened.

```bash
python tools/reality_check.py --seeds 2                  # all 22 fixtures
python tools/reality_check.py --only barcelona --seeds 8
python tools/season_check.py --rounds 1                  # round robins against the season averages
python clubs2026/build.py                                # after editing data/ or the template
```

To use a team in the app, copy `teams/<club>.yaml` to `data/configs/teams/` and `strategies/<club>.py` to `data/strategies/`. The team names its strategy, so choosing the team in a match is enough.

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
| `teams/`, `strategies/*.py` | Built from the files above by `build.py`. A squad lists each line from left to right. |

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

## How they pass and move

The clubs share one template, `strategies/club.py.tmpl`; `tactics.yaml` sets its values for each club.

- **Passes** go to team-mates and into the space next to them. Every option gets a score: chance to arrive, value of the place, opponents taken out of the game, cost of losing the ball. Centre-backs avoid risk, attacking midfielders look for the last pass, wingers and strikers may lose the ball more often.
- **Own box:** with opponents in it, a safe pass out or a clearance, hardly ever a pass across the goal.
- **Support:** the three nearest players offer themselves to the man who gets the ball next, each at another angle. Forwards run into the widest gap in the defence and check back if the pass does not come.
- **Mistakes:** every score carries an error, larger for players with low decisions, or low composure under pressure. Defenders lose their man now and then, and players with flair sometimes try what nobody expects.

## Players

`data/players.txt` rates speed, technique, strength, dribbling, stamina, passing and shooting, and for 144 players also the mental attributes: vision, decisions, composure, anticipation, movement off the ball, positioning and flair. The others get values that are usual for their position. All ratings are estimates.

## Longer matches

A match that lasts longer than 18 simulated minutes would bring more of everything. The strategies then alternate attacking phases with calm possession, so that the totals stay close to those of a real match (per club and match, simulated / real):

| Length | Shots | On target | Goals | Corners | Fouls | Offsides |
|---|---|---|---|---|---|---|
| 18 minutes, 273 matches | 0.93 | 0.85 | 1.04 | 0.90 | 0.87 | 0.93 |
| 45 minutes, 182 matches | 0.97 | 0.87 | 1.08 | 1.00 | 0.88 | 0.76 |
| 45 minutes, before | 2.34 | 2.14 | 2.34 | 2.20 | 1.95 | 2.37 |

Forty-five minutes come closest to real football, because players then also have time to walk and to pass:

| | Real | 18 minutes | 45 minutes |
|---|---|---|---|
| Metres per minute and player | 115 | 162 | 110 |
| Standing or walking | 65% | 49% | 73% |
| Faster than 5.5 m/s | 2.6% | 9.8% | 4.3% |
| Passes per club | 404 | 236 | 362 |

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

Simulated matches last 18 minutes, which gives about as many goals and shots as a real match. The seeds were not used while tuning.

### Against whole seasons

Three round robins per league: each of the 20 Premier League and La Liga clubs plays every other club of its league in the set three times. Below the statistics follow the way goals come about, how players run, real / simulated averages per club and match, and influential players per 90 minutes.

```
273 simulated matches, 20 clubs

per club and match      real     sim  sim/real    spread r/s  correlation
possession             51.58   50.00      0.97    8.14/7.03          0.97
shots                  14.11   13.19      0.93    3.10/3.70          0.91
shots_against          13.32   13.19      0.99    2.52/4.04          0.81
on_target               4.83    4.11      0.85    1.27/1.46          0.84
on_target_against       4.55    4.11      0.90    0.96/1.47          0.74
corners                 5.25    4.75      0.90    1.22/1.64          0.71
fouls                  11.74   10.19      0.87    1.46/1.61          0.57
offsides                2.01    1.87      0.93    0.57/0.61          0.89
yellow                  2.10    2.14      1.02    0.39/0.40          0.47
xg                      1.60    1.43      0.90    0.53/0.47          0.80
xg_against              1.43    1.43      1.00    0.31/0.49          0.72
passes                403.81  236.44      0.59   98.94/42.44         0.85
pass_completion        83.95   85.11      1.01    4.95/5.01          0.77
crosses                17.28   14.11      0.82    3.03/3.94          0.22
inside_box              9.42    8.46      0.90    1.64/2.29          0.77
blocked                 4.21    3.46      0.82    1.27/0.74          0.74
long_balls             48.95   23.60      0.48    7.69/7.28          0.54
dribbles               15.20   30.78      2.02    3.44/2.59         -0.12
tackles                16.58   45.46      2.74    1.80/8.01          0.38
clearances             23.32   13.82      0.59    4.39/6.21          0.60

goals per club and match                  1.48
headed goals %                    17.8    14.6
goals after corners %             16.0    15.9
goals per 100 corners              3.5     4.9
goals per 100 shots on target     32.6    36.1
metres per minute                115.0   161.5
standing or walking %             65.0    48.9
faster than 5.5 m/s %              2.6     9.8
last defender to goal line        37.0    28.5

real/sim              possession         shots       against       corners         fouls      offsides    completion        in box     goals sim
barcelona              68.9/63.4     20.5/19.0       7.4/7.6       6.3/6.4      10.4/9.0       2.2/2.5     91.0/88.7             -      2.2-0.6
atletico_madrid        57.2/58.9     15.9/16.0      11.3/9.5       5.6/7.5      11.8/9.8       2.2/1.6     88.1/87.0             -      1.9-0.9
real_madrid            55.2/54.7     18.1/21.7      11.7/6.4       7.1/7.8       8.6/7.3       2.5/2.2     89.5/86.3             -      3.0-0.5
real_sociedad          52.8/52.3     15.0/14.2     14.8/11.5       6.7/4.6     11.5/10.1       1.7/1.3     87.1/88.4             -      1.4-1.3
malaga                 48.2/46.2      11.2/8.5     16.3/19.5       4.9/3.7     11.7/12.2       2.1/2.5     85.3/83.4             -      0.7-2.6
celta                  48.1/48.1      10.8/9.0     14.3/13.6       3.5/2.1     12.7/11.5       3.1/2.6     86.2/85.5             -      0.6-2.0
deportivo              45.2/43.2      11.1/9.0     15.2/16.1       5.1/3.5     11.8/11.8       1.2/1.1     84.0/81.4             -      1.4-1.7
valencia               43.3/43.1      9.7/10.9     15.8/16.8       3.9/3.5     13.7/13.4       2.6/2.1     81.4/74.8             -      1.5-2.0
osasuna                43.2/40.2      11.3/9.1     14.5/16.4       3.4/2.2     14.5/12.4       2.0/2.1     81.1/82.3             -      0.9-1.9
man_city               62.4/57.1     15.5/15.5      10.0/9.2       6.2/5.9      11.2/8.3       1.4/0.9     88.2/90.2     11.8/11.4      1.9-1.0
tottenham              62.1/56.5     15.4/12.9     12.1/10.2       7.1/4.3      13.5/9.1       2.1/2.2     88.1/90.8       9.7/6.9      1.6-1.1
arsenal                58.3/57.6     13.4/14.4      12.3/9.5       5.0/5.7      10.2/7.3       3.1/3.1     85.6/89.3      9.6/11.6      2.0-1.1
man_united             54.7/53.6     19.1/15.8     12.4/13.4       6.0/4.8     11.2/11.1       1.8/1.9     83.6/89.1      11.2/8.0      1.2-1.5
liverpool              54.4/52.9     17.8/16.9     13.5/10.7       6.6/5.5      13.6/9.0       1.9/1.6     83.8/88.6     11.4/10.4      2.1-1.0
chelsea                53.1/50.1     14.4/12.6     12.2/11.4       5.8/5.5       9.4/9.4       1.4/1.3     85.5/87.2       9.3/8.2      1.6-1.3
bournemouth            50.8/50.8     15.6/15.7     10.7/13.2       5.6/6.3     13.1/11.1       1.4/1.4     80.0/86.8       9.8/9.9      1.6-1.4
aston_villa            49.9/48.2     13.8/13.7     14.9/13.5       4.7/6.2      11.9/9.5       1.1/1.0     83.7/84.1       9.1/9.8      1.5-1.4
leeds                  48.8/47.5     13.1/12.1     12.1/14.1       4.4/4.0     12.4/10.3       2.5/2.3     80.0/85.4       8.4/7.4      1.0-1.4
crystal_palace         43.6/40.6      10.1/8.6     18.6/19.4       2.9/2.8     10.8/11.1       2.2/2.3     79.0/82.9       6.9/4.7      1.0-2.4
hull                   31.4/35.0      10.3/8.3     16.1/21.7       4.2/2.7     10.8/10.4       1.4/1.1     67.7/70.1       6.4/4.8      0.7-2.7

influential players                        shots      dribbles    key_passes    goal_share
real                                        3.05          1.17          1.66         22.29
simulated                                   3.95          3.02          2.01         26.26
correlation                                 0.59          0.28          0.32          0.62

arsenal         Ødegaard                1.66/2.3      0.55/2.3      2.28/2.7     17.9/16.4
arsenal         Havertz                    -/4.7      0.24/2.6      0.55/1.0     21.4/41.0
arsenal         Rice                       -/1.4         -/2.5         -/1.0       0.0/8.2
man_united      Bruno Fernandes         3.73/2.5      0.47/2.0      3.27/3.0     33.3/16.7
man_united      Mbeumo                  3.10/3.9      0.51/3.5      1.95/2.0     23.8/19.4
liverpool       Isak                    3.06/6.4      0.80/3.0      0.87/1.4     30.4/62.9
liverpool       Wirtz                   2.64/2.0      1.29/2.9      3.51/2.8     13.0/12.9
liverpool       Szoboszlai              2.86/0.1      0.49/1.6      2.86/0.9      13.0/0.0
liverpool       Gakpo                   2.99/4.2      1.61/3.0      2.19/2.3     13.0/11.3
chelsea         Rogers                  2.59/2.7      1.71/3.2      1.90/1.4     20.0/22.9
chelsea         Neto                    1.85/2.1      1.85/3.2      2.00/1.4      10.0/4.2
tottenham       Maddison                   -/1.9      0.31/2.1      1.11/2.6     23.5/16.7
man_city        Haaland                 3.72/7.0      0.56/2.6      0.56/1.6     46.9/63.8
man_city        Cherki                     -/1.6      1.56/2.8      3.26/2.2      15.6/5.2
real_madrid     Mbappé                  5.30/8.8      2.60/3.8      2.07/2.0     36.2/39.7
real_madrid     Bellingham                 -/3.2      2.46/3.1      2.40/3.7     12.8/16.4
real_madrid     Güler                      -/2.6      2.25/3.1      5.00/3.4      10.6/5.5
barcelona       Raphinha                4.09/6.8      1.50/3.0      2.35/2.1     33.8/44.2
barcelona       Fermín López            3.21/5.3      1.60/2.1      2.26/3.0     14.1/21.2
barcelona       Gordon                  3.20/2.5      2.14/3.0      1.89/2.4      4.2/13.5
atletico_madrid Grimaldo                   -/0.4      1.23/0.8      1.23/0.6      20.5/8.9
bournemouth     Evanilson               2.51/5.1      0.75/2.9      1.36/1.7     27.3/48.9
bournemouth     Tavernier               2.31/2.1      1.12/3.1      2.18/2.6      27.3/4.3
crystal_palace  Mateta                     -/3.2      0.73/4.1      0.37/2.9     22.7/65.5
crystal_palace  Pino                       -/2.6      0.91/3.3      1.66/1.9     13.6/20.7
leeds           Calvert-Lewin           2.46/5.5      0.52/3.0      0.78/1.4     45.5/51.7
aston_villa     Jackson                 3.02/5.0      2.03/4.3      1.36/1.3     31.0/66.7
aston_villa     Manzambi                3.57/2.0      1.63/3.5      1.63/2.3      10.3/8.9
aston_villa     Alysson                    -/3.3      1.60/4.2      1.20/2.0      27.6/6.7
hull            Belloumi                3.17/2.5      2.34/3.0      1.25/1.3     18.2/35.0
deportivo       Aubameyang                 -/3.2      0.43/4.6      1.10/2.5     35.0/42.4
deportivo       Nsongo                     -/2.8      1.51/4.8      0.52/1.7     15.0/45.5
osasuna         Budimir                    -/2.7      0.75/3.5      0.40/2.2     58.8/57.1
osasuna         Oroz                       -/1.4      1.15/2.9      1.63/2.2      11.8/9.5
real_sociedad   Oyarzabal                  -/4.9      0.57/2.5      1.56/2.1     14.3/60.6
real_sociedad   Sučić                      -/0.4      0.82/1.4      1.44/1.5      21.4/0.0
malaga          Adrián Niño                -/1.8      1.01/3.2      0.71/1.8     60.0/50.0
malaga          Pablo Martínez             -/0.9      0.62/2.1      2.90/1.4       6.7/0.0
celta           Durán                      -/2.2      0.53/2.7      0.63/1.7     21.4/28.6
celta           Moriba                     -/0.3      0.43/2.7      0.57/0.5      14.3/0.0
valencia        Danjuma                    -/1.2      1.55/2.1      0.82/0.5      20.0/5.6
valencia        Sadiq                      -/2.9      1.36/6.2      0.41/4.5     20.0/44.4
```

`tools/reality_check.py` replays the 22 fixtures of `real_matches.json` with their real line-ups in the same way.

What still differs from reality:

- **Shots, shots on target and expected goals** are 7 to 15% too low, **crosses** a fifth. Barcelona and Manchester City have a little less of the ball than in reality.
- **Strikers** take too many of the shots, defenders and holding midfielders too few. Dribblers do not stand out enough.
- **Fast running** takes four times its real share in 18-minute matches, less than twice in 45-minute ones. The last line stands about 9 m deeper.
- **Throw-ins, goal kicks and passes** are fewer, because a match is packed into 18 minutes. Dribbles and tackles are counted per duel and cannot be compared one to one.
- **The result of a single match** cannot be predicted.

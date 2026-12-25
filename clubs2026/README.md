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

Simulated matches last 14 minutes, which gives about as many goals and shots as a real match. The seeds were not used while tuning.

### Against whole seasons

Four round robins per league: each of the 20 Premier League and La Liga clubs plays every other club of its league in the set four times. The last block shows real / simulated averages per match.

```
364 simulated matches, 20 clubs

per club and match      real     sim  sim/real    spread r/s  correlation
possession             51.58   50.00      0.97    8.14/6.08          0.94
shots                  14.11   12.42      0.88    3.10/3.11          0.63
shots_against          13.32   12.42      0.93    2.52/3.63          0.77
on_target               4.83    4.02      0.83    1.27/1.58          0.71
on_target_against       4.55    4.02      0.88    0.96/1.46          0.72
corners                 5.25    3.44      0.66    1.22/1.15          0.87
fouls                  11.74   10.63      0.91    1.46/2.03          0.83
offsides                2.01    0.87      0.43    0.57/0.55          0.46
yellow                  2.10    2.03      0.97    0.39/0.36          0.41
xg                      1.60    1.44      0.90    0.53/0.41          0.69
xg_against              1.43    1.44      1.01    0.31/0.36          0.63
passes                403.81  130.03      0.32   98.94/18.85         0.78

real/sim              possession         shots       against       corners         fouls      offsides     goals sim
barcelona              68.9/60.1     20.5/19.5       7.4/9.5       6.3/5.0      10.4/8.0       2.2/1.7      2.6-1.1
atletico_madrid        57.2/59.4     15.9/14.2     11.3/11.7       5.6/3.6      11.8/8.1       2.2/0.7      1.5-1.2
real_madrid            55.2/52.1     18.1/19.6      11.7/6.4       7.1/5.8       8.6/6.2       2.5/2.3      2.9-0.7
real_sociedad          52.8/54.1     15.0/11.6     14.8/14.9       6.7/4.3     11.5/10.8       1.7/0.8      1.4-1.7
malaga                 48.2/45.6      11.2/9.6     16.3/20.7       4.9/2.9      11.7/9.4       2.1/0.5      1.0-2.6
celta                  48.1/46.8     10.8/13.2     14.3/13.9       3.5/2.1     12.7/13.0       3.1/0.9      0.7-1.6
deportivo              45.2/42.3     11.1/12.8     15.2/16.5       5.1/2.6     11.8/12.3       1.2/0.4      1.3-1.9
valencia               43.3/44.1      9.7/12.8     15.8/16.9       3.9/2.3     13.7/11.0       2.6/0.5      2.3-2.2
osasuna                43.2/45.5     11.3/11.1     14.5/13.8       3.4/2.5     14.5/14.3       2.0/0.1      0.8-1.5
man_city               62.4/57.1     15.5/13.4      10.0/8.4       6.2/4.5     11.2/10.0       1.4/0.3      2.9-1.1
tottenham              62.1/57.0     15.4/13.2      12.1/8.9       7.1/4.9     13.5/13.2       2.1/1.1      1.9-1.4
arsenal                58.3/54.4     13.4/11.3      12.3/9.1       5.0/4.0      10.2/7.9       3.1/1.8      1.6-1.3
man_united             54.7/52.8     19.1/11.9     12.4/10.5       6.0/3.8     11.2/10.4       1.8/0.6      1.2-1.6
liverpool              54.4/50.0     17.8/15.0     13.5/11.8       6.6/4.6     13.6/12.2       1.9/1.3      2.0-1.6
chelsea                53.1/49.3     14.4/11.7     12.2/10.1       5.8/4.0       9.4/9.2       1.4/1.0      1.8-1.6
bournemouth            50.8/50.0     15.6/11.0      10.7/9.2       5.6/3.1     13.1/12.7       1.4/0.8      1.4-1.2
aston_villa            49.9/49.4     13.8/11.7     14.9/12.6       4.7/2.6     11.9/10.4       1.1/0.8      1.3-1.9
leeds                  48.8/51.5      13.1/7.2     12.1/10.7       4.4/2.1     12.4/11.8       2.5/1.2      1.3-1.4
crystal_palace         43.6/42.4     10.1/11.6     18.6/14.3       2.9/2.5     10.8/10.6       2.2/0.5      1.8-2.3
hull                   31.4/36.0      10.3/6.3     16.1/18.5       4.2/1.5     10.8/11.3       1.4/0.2      0.5-2.3
```

Possession, corners and fouls put the clubs in the right order. Expected goals match the real season. Still missing: about a third of the corners, half of the offsides, some shots, and the ball stays less with the strongest clubs than in reality (Barcelona 60% instead of 69%).

### Against the last three matches

22 fixtures, three seeds each:

```
22 fixtures, 66 simulated matches

                                   real      sim  sim/real
goals per match                    3.32     3.47      1.05
shots per match                   26.09    24.88      0.95
shots on target %                 39.02    33.74      0.86
shots blocked %                   25.96    27.83      1.07
goals per shot %                  12.72    13.95      1.10
goals per shot on target %        32.59    41.34      1.27
headed goals %                    17.81    13.97      0.78
penalty goals %                   10.96     7.42      0.68
corners per shot                   0.39     0.31      0.79
offsides per shot                  0.15     0.08      0.55
fouls per shot                     1.11     0.85      0.77
yellow cards per foul              0.16     0.21      1.36
throw-ins per shot                 1.13     0.25      0.22
goal kicks per shot                0.58     0.23      0.40
possession gap                    19.36    15.85      0.82
goal difference                    1.68     1.80      1.07
draws %                           27.27    13.64      0.50
wins by 3+ %                      27.27    22.73      0.83
home goal share %                 53.42    55.90      1.05

possession correlation                  0.77
possession error                        6.63
shot share correlation                  0.39
goal difference correlation             0.45
chance given to the real result %      45.45
Brier score (0.67 = guessing)           0.82
```

What still differs from reality:

- **Corners and offsides** are about half as frequent as in real matches.
- **Throw-ins, goal kicks and passes** are far fewer, because a match is packed into 14 minutes.
- **Clubs that shoot more or less than their possession suggests.** Crystal Palace, Valencia and Deportivo shoot too often, Liverpool and Hull too rarely.
- **The result of a single match** cannot be predicted. The Brier score is no better than guessing.

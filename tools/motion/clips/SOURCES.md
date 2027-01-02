# Where the clips come from

## Gameplay Football (public domain)

All `.anim` files here are movements of **Gameplay Football** by Bastiaan Konings Schuiling, dedicated to the public domain (Unlicense, see `LICENSE` in this folder). The game's credits name the author as the maker of the player animations.

- Fetched on 2027-01-01 from `https://github.com/google-research/football`, folder `third_party/gfootball_engine/data/media/animations/`. Path and name of every file are the same as there; the contents are unchanged.
- `LICENSE` is `third_party/gfootball_engine/LICENSE` of that repository.
- Original game: `https://github.com/BazkieBumpercar/GameplayFootball`.
- Made by hand with few keys; not motion capture.
- Left out: `movement/walk/000_accel.anim` (a foot is twisted in it).

`src/api/http_server/static/clips3d.js` is written from these files by `../build.py`. The steady strides in it are from 100STYLE, see below.

## 100STYLE (CC BY 4.0)

`../cycles.npz`, and the steady strides in `clips3d.js`, are made from **100STYLE** by Ian Mason, Sebastian Starke and Taku Komura ("Real-Time Style Modelling of Human Locomotion via Feature-Wise Transformations and Local Motion Phases", 2022).

- Source: https://zenodo.org/record/8127870, project page https://ianxmason.github.io/100style
- Licence: Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/
- Takes used: `Neutral_FW`, `Neutral_FR`, `Neutral_BW`, `Neutral_BR`, `Neutral_SW`, `Neutral_SR`, `Rushed_FW`, `Rushed_FR`, `Rushed_BR`, `Rushed_SR`.
- **Changed**: single strides cut out and averaged, closed to loops, moved to our figure, some made alike left and right, strides lengthened for other speeds, the trunk put more upright, trunk and arms of hurried strides mixed with calm ones.
- The BVH files themselves are not in the repository.

`shot/` is also from Gameplay Football, same folder, same licence. Left out: the clips of dribbling, diving headers, overhead kicks and turns to shoot, and `shot/sprint/020_left.anim`. Their leg is swung back further than in the clip when a shot is hard.

`ballcontrol/`, `pass/`, `trap/` and `interfere/` are from Gameplay Football as well, same folder, same licence. Left out, because what `motion3d.js` works out itself looks better: slides, headers, balls taken with thigh or chest. Left out too: throw-ins and `pass/sprint/lastditch/090_slide.anim`.

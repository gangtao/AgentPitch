# Where the clips come from

## Gameplay Football (public domain)

All `.anim` files here are movements of **Gameplay Football** by Bastiaan Konings Schuiling, dedicated to the public domain (Unlicense, see `LICENSE` in this folder). The game's credits name the author as the maker of the player animations.

- Fetched on 2027-01-01 from `https://github.com/google-research/football`, folder `third_party/gfootball_engine/data/media/animations/`. Path and name of every file are the same as there; the contents are unchanged.
- `LICENSE` is `third_party/gfootball_engine/LICENSE` of that repository.
- Original game: `https://github.com/BazkieBumpercar/GameplayFootball`.
- Made by hand with few keys; not motion capture.
- Left out: `movement/walk/000_accel.anim` (a foot is twisted in it).

`src/api/http_server/static/clips3d.js` is written from these files by `../build.py`. The steady strides in it are from 100STYLE and CMU, see below.

## 100STYLE (CC BY 4.0)

`../cycles.npz`, and in `clips3d.js` the steady strides of walking and of going sideways or backwards, are made from **100STYLE** by Ian Mason, Sebastian Starke and Taku Komura ("Real-Time Style Modelling of Human Locomotion via Feature-Wise Transformations and Local Motion Phases", 2022).

- Source: https://zenodo.org/record/8127870, project page https://ianxmason.github.io/100style
- Licence: Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/
- Takes used: `Neutral_FW`, `Neutral_BW`, `Neutral_BR`, `Neutral_SW`, `Neutral_SR`, `Rushed_FW`, `Rushed_BR`, `Rushed_SR`.
- **Changed**: single strides cut out and averaged, closed to loops, moved to our figure, some made alike left and right, strides lengthened for other speeds, the trunk put more upright, trunk and arms of hurried strides mixed with calm ones.
- The BVH files themselves are not in the repository.

`shot/` is also from Gameplay Football, same folder, same licence. Left out: the clips of dribbling, diving headers, overhead kicks and turns to shoot, and `shot/sprint/020_left.anim`. Their leg is swung back further than in the clip when a shot is hard.

`ballcontrol/`, `pass/`, `trap/` and `interfere/` are from Gameplay Football as well, same folder, same licence. Left out, because what `motion3d.js` works out itself looks better: slides, headers, balls taken with thigh or chest. Left out too: throw-ins and `pass/sprint/lastditch/090_slide.anim`.

## CMU Graphics Lab Motion Capture Database

`../cmu.npz`, and in `clips3d.js` the clips named `cmu/...` and the strides ahead from 2.3 m/s, are made from the **CMU Graphics Lab Motion Capture Database**: "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."

- Fetched on 2027-01-01 from the public copy `https://github.com/una-dinosauria/cmu-mocap` (BVH conversion by Bruce Hahne, 2010).
- Terms, from `READMEFIRST.txt` of that copy: "CMU places no restrictions on the use of the original dataset", and none are added for the conversion; CMU's own page is quoted there with "This data is free for use in research and commercial projects worldwide."
- Takes used: 10_01, 10_02, 10_03, 10_05, 10_06 and 11_01, all "soccer - kick ball": six kicks out of a short run-up, with the instep. For the strides 02_03, 09_07, 09_09, 09_11, 16_35, 16_36, 35_17, 35_20, 35_21, 35_23, 35_24 and 78_12, all running straight on.
- **Changed**: half a second before and 0.7 s after the contact cut out, turned so that the ball goes straight ahead, moved to our figure, mirrored for the left foot, slower or quicker by up to a few tenths. The ball was not recorded; its place follows from the boot where that is fastest. For high balls a lean backwards is added.
- **Changed** in the strides: even strides cut out and averaged over the takes of about the same speed (2.3, 2.9, 3.6 and 5.0 m/s), made alike left and right, closed to loops, moved to our figure, the trunk put more upright. Faster running is the stride of 5.0 m/s made longer and quicker, with heel and knee higher: nobody in the database runs faster.
- The BVH files themselves are not in the repository. `python tools/motion/cmu.py FOLDER` makes `cmu.npz` from them.

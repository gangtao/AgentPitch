# Where the body comes from

`src/api/http_server/static/body3d.js`, the figure of the players in the 3D view, is written by `build.py` from data of **MakeHuman**.

- Source: https://github.com/makehumancommunity/makehuman, folder `makehuman/data`, commit `a8bc2d54ff0ac92e78ff71431b1023eda42bf482`, fetched on 2027-01-01.
- Files used: `3dobjs/base.obj` (the base mesh with its eyes), shapes in `targets/` (`macrodetails`, `head`, `chin`, `cheek`, `nose`, `mouth`, `forehead`), `rigs/default.mhskel` and `rigs/default_weights.mhw` (joints, and which bone carries what).
- Authors: the MakeHuman team; the files name Data Collection AB, Joel Palmius, Jonas Hauquier and, for the shapes, Manuel Bastioni.
- Licence: **CC0 1.0 Universal** (given to everybody), https://creativecommons.org/publicdomain/zero/1.0/. Every file says so in its head, and `LICENSE.md` of that repository, part C, for all assets. Only the program code of MakeHuman is AGPL; none of it is used or copied here.
- **Changed**: one slender, one usual and one powerful build mixed from the shapes; mouth and posture of the head a little different; fingers bent. Shirt, shorts and socks are the body smoothed, hung out and cut off, boots are wrapped round the foot, collar, cuffs and hems are new. Fewer triangles in three steps. Bound to the 18 bones of `motion3d.js` and nine joints between them.
- The face is an average of MakeHuman's shapes, with two ways in which heads differ. It is nobody's portrait. No clubs, no makers, no crests.

The data of MakeHuman is not in this repository. To write the file again see the top of `build.py`.

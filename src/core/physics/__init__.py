"""Physics engine for the 3D simulation (issue #129).

Pure Python, no engine state, no randomness. Everything in this package works
in SI units: metres (one pitch unit is one metre), seconds, metres per second.
The rest of the engine measures velocity in units per tick; callers convert.
"""

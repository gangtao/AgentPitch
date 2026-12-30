"""The way the ball really takes from one man to the next, for the recording.

In the match state a ball that somebody controls is where he is, from one tick to the next. A real ball is stopped
where it meets his foot, chest or hands, and comes to him from there; one that is poked away rolls to the other man.
The rules do not need those tenths of a second, whoever watches does.
"""

from __future__ import annotations

import math

COMES = 0.5             # share of the way to the man that is left after each tick
FALL = 0.0981           # metres per tick and tick
CUSHION = 0.3           # share of the speed downwards that is left when he takes the ball out of the air
FAR = 5.0               # metres: more than that is another ball


class BallTrace:
    """Follows the ball of the match state and keeps it from jumping."""

    def __init__(self) -> None:
        self._last: tuple[float, float, float] | None = None       # where it was recorded
        self._speed = (0.0, 0.0, 0.0)                              # metres per tick, as recorded
        self._gap = [0.0, 0.0, 0.0]                                # recorded place less the one in the match state
        self._sinks = 0.0
        self._holder: str | None = None

    def reset(self) -> None:
        self._last, self._speed, self._gap, self._sinks, self._holder = None, (0.0, 0.0, 0.0), [0.0, 0.0, 0.0], 0.0, None

    def follow(self, position: tuple[float, float], height: float, holder: str | None) -> tuple[tuple[float, float], float]:
        """Where the ball is recorded in this tick. `holder`: the man who has it in the match state."""
        x, y = position
        if self._last is not None and holder is not None and holder != self._holder:
            met = self._meets(x, y)
            self._gap = [met[0] - x, met[1] - y, met[2] - height]
            self._sinks = max(0.0, -CUSHION * self._speed[2])
            if math.hypot(self._gap[0], self._gap[1]) > FAR:
                self._gap = [0.0, 0.0, 0.0]
        elif any(self._gap):
            self._gap[0] *= COMES
            self._gap[1] *= COMES
            self._sinks += FALL
            self._gap[2] = max(0.0, self._gap[2] - self._sinks)
            if math.hypot(self._gap[0], self._gap[1]) < 0.03:
                self._gap[0] = self._gap[1] = 0.0
        self._holder = holder
        now = (x + self._gap[0], y + self._gap[1], max(0.0, height + self._gap[2]))
        if self._last is not None:
            self._speed = tuple(a - b for a, b in zip(now, self._last))
        self._last = now
        return (now[0], now[1]), now[2]

    def _meets(self, x: float, y: float) -> tuple[float, float, float]:
        """The place on its way during this tick that is nearest to the man."""
        (px, py, pz), (vx, vy, vz) = self._last, self._speed
        length = vx * vx + vy * vy
        part = max(0.0, min(1.0, ((x - px) * vx + (y - py) * vy) / length)) if length > 1e-9 else 0.0
        return px + part * vx, py + part * vy, max(0.0, pz + part * (vz - 0.5 * FALL * part))

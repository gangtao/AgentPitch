"""Shirt colours for the match viewers (issue #41).

Teams may define a home `color` and an `away_color`. For each match this picks
one per side so the two never look alike, plus a goalkeeper colour that differs
from both teams.
"""

from __future__ import annotations

from itertools import product

DEFAULT_COLORS = {"team_a": "#f2a44b", "team_b": "#b08cff"}
PITCH_COLOR = "#1f3a2a"
# Perceptual distance below which two shirts are too easy to confuse.
MIN_DISTANCE = 200.0
KEEPER_PALETTE = ("#ffd60a", "#ff5fa2", "#22d3ee", "#ff7a1a", "#c6f432", "#111111")


def color_distance(a: str, b: str) -> float:
    """"Redmean" distance: cheap, and close to perceived difference (0-765)."""
    r1, g1, b1 = (int(a[i:i + 2], 16) for i in (1, 3, 5))
    r2, g2, b2 = (int(b[i:i + 2], 16) for i in (1, 3, 5))
    mean = (r1 + r2) / 2.0
    dr, dg, db = r1 - r2, g1 - g2, b1 - b2
    return ((2 + mean / 256) * dr * dr + 4 * dg * dg + (2 + (255 - mean) / 256) * db * db) ** 0.5


def match_colors(team_a: tuple[str | None, str | None],
                 team_b: tuple[str | None, str | None]) -> dict[str, dict[str, str]] | None:
    """Resolve both sides' colours from (home, away) pairs.

    Returns None when neither team defines a colour, so viewers keep their
    default look. The home side keeps its first shirt whenever it can: on a
    clash the away side changes first (Law 4).
    """
    if not any(team_a) and not any(team_b):
        return None
    options = {
        "team_a": [c for c in team_a if c] or [DEFAULT_COLORS["team_a"]],
        "team_b": [c for c in team_b if c] or [DEFAULT_COLORS["team_b"]],
    }
    pairs = list(product(options["team_a"], options["team_b"]))
    chosen = next((p for p in pairs if color_distance(*p) >= MIN_DISTANCE), None)
    if chosen is None:
        # Both kits clash: change the away side to whichever default stands out.
        home = options["team_a"][0]
        chosen = (home, max(DEFAULT_COLORS.values(), key=lambda c: color_distance(home, c)))

    taken = [*chosen, PITCH_COLOR]
    result = {}
    for team, shirt in zip(("team_a", "team_b"), chosen):
        keeper = max(KEEPER_PALETTE, key=lambda c: min(color_distance(c, t) for t in taken))
        taken.append(keeper)
        result[team] = {"color": shirt, "gk_color": keeper}
    return result

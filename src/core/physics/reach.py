"""Which part of his body gets to a ball, and how far beside him? Worked out from a man's height and his joints.

Lengths are the shares of body height that biomechanics uses (Drillis and Contini, 1966). A distance is measured from the
middle of his body on the ground to the middle of the ball, so it holds the ball's radius and the thickness of the body.
Whether he is there in time is not asked here: this is what his body can do at one moment. Pure functions, metres.
"""
from __future__ import annotations

import math

BALL = 0.11                 # radius of the ball

# Shares of body height.
HIP = 0.53                  # height of the hip, which is the length of the leg as well
KNEE = 0.285
SHOULDER = 0.818
FOREHEAD = 0.94
THIGH = HIP - KNEE
FOOT_AHEAD = 0.11           # from the ankle to the ball of the foot
ARM = 0.40                  # from the shoulder to the palm
SHOULDER_ASIDE = 0.129

# What joints and balance allow while he plays the ball and stays on his feet.
LUNGE = 0.78                # a long step: his hip comes down to this share of its height
LEAN = math.radians(30.0)   # of the trunk with both feet on the ground
LEAN_IN_THE_AIR = math.radians(18.0)    # off the ground there is nothing to push against
LEAN_CHEST = math.radians(12.0)
CHEST_DEPTH = 0.12          # metres from the middle of the trunk to the breastbone
BROW_DEPTH = 0.10           # ... and from the neck line to the forehead
AT_REST = 0.32              # metres from the middle of a keeper to his gloves while he waits
ARMS_TAKE = 0.15            # seconds until they are stretched out
DIVE = 1.0                  # a step and the push-off carry him as far as he is tall
BROW_TOP, BROW_LOW = 0.12, 0.10     # how much higher or lower than his forehead the middle of a ball may be that he heads


def foot(height: float, z: float) -> float:
    """With his foot or shin, the other leg on the ground. `height` of the man and `z`, the middle of the ball, in metres."""
    leg, hip = HIP * height, HIP * height
    if z <= 0.35:
        # A long step or a stretched leg: the hip comes down, the leg goes out.
        low = LUNGE * hip
        return math.sqrt(max(0.0, leg * leg - (low - min(z, 0.1)) ** 2)) + FOOT_AHEAD * height + BALL
    # Off the ground he stands on one leg and lifts the other. From sixty degrees on his body has to lean the other way.
    if z >= hip:
        return 0.0
    up = math.acos((hip - z) / leg)
    return leg * math.sin(up) * (0.9 - 0.25 * max(0.0, min(1.0, (math.degrees(up) - 60.0) / 30.0))) + BALL


def thigh(height: float, z: float) -> float:
    """With the raised thigh: between the knee and a little above the hip."""
    if not KNEE * height < z < (HIP + 0.1) * height:
        return 0.0
    return THIGH * height * 0.9 + BALL


def chest(height: float, z: float, jump: float = 0.0) -> float:
    """With the chest or stomach. It is in front of him, and he can turn to the ball, but not stretch for it."""
    low, high = 0.58 * height, 0.80 * height + 0.5 * jump
    if not low <= z <= high + BALL:
        return 0.0
    return (0.68 - HIP) * height * math.sin(LEAN_CHEST) + CHEST_DEPTH + BALL


def head(height: float, z: float, jump: float) -> float:
    """With the forehead: he leans to the ball and jumps as far as it takes, and the higher he jumps the straighter he is."""
    trunk = (FOREHEAD - HIP) * height
    for degrees in range(round(math.degrees(LEAN)), -1, -1):
        lean = math.radians(degrees)
        rest = z - HIP * height - trunk * math.cos(lean)       # what a jump and the place on his forehead have to add
        off = max(0.0, rest - BROW_TOP)
        most = LEAN + (LEAN_IN_THE_AIR - LEAN) * min(1.0, off / 0.15)
        if rest >= -BROW_LOW and off <= jump and lean <= most + 1e-9:
            return trunk * math.sin(lean) + BROW_DEPTH + BALL
    return 0.0


def hands(height: float, z: float, jump: float) -> float:
    """A keeper's hands without a dive: arms stretched from the shoulder, up, forward or to the side, knees bent for a low ball."""
    arm = ARM * height
    low, high = (SHOULDER - 0.45) * height, SHOULDER * height + jump
    up = z - max(low, min(high, z))         # what bending his knees or jumping leaves over
    return math.sqrt(arm * arm - up * up) + SHOULDER_ASIDE * height + BALL if abs(up) <= arm else 0.0


def save(height: float, z: float, jump: float, seconds: float, whole_dive: float, arms_out: float = 0.0) -> float:
    """A keeper's hands `seconds` after he has started to move: first his arms go out, then he pushes himself off.

    `whole_dive`: the seconds until he is stretched out in the air. `arms_out`: how far his arms and legs are out already, 0 to 1.
    """
    standing = max(hands(height, z, jump), foot(height, z) if z <= 0.35 else 0.0)
    if standing <= 0.0:
        return 0.0
    arms = min(standing, AT_REST + BALL)
    arms += (standing - arms) * min(1.0, arms_out + max(0.0, seconds) / ARMS_TAKE)
    # He is slow at first, and part of the push goes upwards if the ball is high.
    push = min(1.0, max(0.0, seconds) / whole_dive) ** 1.4 * (1.0 - 0.3 * max(0.0, min(1.0, z - 1.5)))
    return arms + DIVE * height * push


def body(height: float, z: float, jump: float) -> float:
    """How far beside him a man may be from a ball at this height to play it with any part but his hands; 0 if he cannot."""
    return max(foot(height, z), thigh(height, z), chest(height, z, jump), head(height, z, jump))


def part(height: float, z: float, jump: float, distance: float) -> str | None:
    """The part of him that meets a ball this far beside him, or None. If several could, the one that players use there."""
    parts = {"foot": foot(height, z), "thigh": thigh(height, z), "chest": chest(height, z, jump), "head": head(height, z, jump)}
    first = ("foot", "thigh", "chest", "head") if z < 0.45 * height else ("head", "chest", "foot") if z > 0.85 * height else ("thigh", "chest", "head", "foot")
    return next((name for name in first if distance <= parts[name]), None)

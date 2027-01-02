"""
Player Action Classes for Agent Pitch soccer simulation.

This module defines the Action class hierarchy returned by player decide()
callbacks. Each action is an immutable frozen dataclass that the Action
Resolution Engine dispatches via isinstance() checks.

Key components:
- Action: Marker base class for isinstance discrimination
- Move: Move in direction (dx, dy) at speed ratio [0.0, 1.0]
- Pass: Kick ball toward target position with power [1, 20]
- Shoot: Shoot ball at goal with angle and power
- Tackle: Attempt to tackle target player by player_id
- Clear: Hoof the ball upfield, away from danger
- Hold: Stay in current position (universal fallback)
- Take: Go to a dead ball and take the restart
- Substitute: Come off for a man from the bench

TR-ASCI-001, TR-ASCI-004, TR-ASCI-005
"""

from __future__ import annotations
from dataclasses import dataclass


def _optional_float(value) -> float | None:
    return None if value is None else float(value)


class Action:
    """Marker base class for all player actions returned from decide().

    Subclasses are immutable frozen dataclasses. The Action Resolution Engine
    dispatches on subclass via isinstance(); no virtual methods are required.
    """
    __slots__ = ()

    @classmethod
    def from_tagged(cls, payload: dict) -> "Action":
        """Construct an Action from a tagged dict like {"type": "Move", "dx": 1.0, ...}.

        Used by non-Python sandboxes (QuickJS, WASM) to normalize callback
        return values into the Action hierarchy. Returns Hold() for any
        unrecognized or malformed payload.
        """
        action_type = payload.get("type")
        try:
            if action_type == "Move":
                touch = payload.get("touch")
                touch = cls.from_tagged(touch) if isinstance(touch, dict) and touch.get("type") != "Move" else None
                return Move(dx=float(payload["dx"]), dy=float(payload["dy"]), speed=float(payload["speed"]), touch=touch)
            if action_type == "Pass":
                tp = payload["target_pos"]
                return Pass(target_pos=(float(tp[0]), float(tp[1])), power=int(payload["power"]),
                            loft=_optional_float(payload.get("loft")), curve=float(payload.get("curve") or 0.0))
            if action_type == "Shoot":
                return Shoot(angle=float(payload["angle"]), power=int(payload["power"]),
                             height=_optional_float(payload.get("height")),
                             curve=float(payload.get("curve") or 0.0))
            if action_type == "Clear":
                return Clear(angle=float(payload.get("angle", 0.0)), power=int(payload.get("power", 20)))
            if action_type == "Tackle":
                return Tackle(target_player_id=str(payload["target_player_id"]),
                              force=1.0 if payload.get("force") is None else float(payload["force"]))
            if action_type == "Hold":
                return Hold()
            if action_type == "Take":
                return Take()
            if action_type == "Substitute":
                on = payload.get("on")
                return Substitute(on=None if on is None else str(on))
        except (KeyError, TypeError, IndexError, ValueError):
            return Hold()
        return Hold()


@dataclass(frozen=True)
class Move(Action):
    """Move the player in direction (dx, dy) at the given speed ratio.

    Args:
        dx: x-component of direction vector. Magnitude ignored; only direction used.
        dy: y-component of direction vector.
        speed: Speed ratio in [0.0, 1.0]. Clamped at resolution time.
                ARE computes move_dist = clamp(speed, 0, 1) * player.speed.
        touch: What to do if a loose ball reaches him on the way (issue #288),
                without controlling it first: Shoot heads or hits it at goal,
                Pass heads or plays it to a place, Clear knocks it away. Harder
                to place than after control. None leaves it to his instinct: a
                low ball he controls.
    """
    dx: float
    dy: float
    speed: float
    touch: Action | None = None


@dataclass(frozen=True)
class Pass(Action):
    """Ball carrier kicks toward target_pos with the given power.

    Args:
        target_pos: (x, y) field coordinate of pass target.
        power: Pass power in [1, 20]. Capped by player's strength attribute
                at resolution (effective_power = min(power, player.strength)).
        loft: Launch angle in degrees, 0 (along the grass) to 60 (chip).
                None lets the engine choose: ground passes, lofted when the
                pass is long or an opponent stands in the lane.
        curve: Side spin of a ball in the air, from -1 to 1, as for a shot. It
                still comes down at target_pos. The inside of the right foot
                turns it to the kicker's left (negative), that of the left foot
                to his right; the other way he can give it only a third.
    """
    target_pos: tuple[float, float]
    power: int
    loft: float | None = None
    curve: float = 0.0


@dataclass(frozen=True)
class Shoot(Action):
    """Ball carrier shoots at goal.

    Args:
        angle: Degrees relative to attack direction (0 = straight at goal).
        power: Shot power in [1, 20]. Capped by player's strength at resolution.
        height: Height in metres to aim at on the goal line (the bar is at
                2.44). None aims about waist-high.
        curve: Side spin from -1 to 1. Positive turns the flight from
                +x toward +y; the ball still arrives at the aim point.
    """
    angle: float
    power: int
    height: float | None = None
    curve: float = 0.0


@dataclass(frozen=True)
class Clear(Action):
    """Ball carrier kicks the ball long and upfield to relieve pressure.

    Unlike Shoot it is not aimed at the goal and is not counted as a shot
    (issue #30: Shoot used to double as a clearance).

    Args:
        angle: Degrees relative to straight upfield (0 = parallel to the
                touchline). Positive and negative steer toward either flank.
        power: Kick power in [1, 20]. Capped by player's strength at resolution.
    """
    angle: float = 0.0
    power: int = 20


@dataclass(frozen=True)
class Tackle(Action):
    """Attempt to tackle the specified opponent.

    Args:
        target_player_id: Opponent player_id (str, format "{team_id}_{index}",
                            per ADR-0004). NEVER int. Out-of-range or invalid IDs
                            substituted with Hold() at resolution.
        force: How hard he goes in, from 0.2 (careful) to 1.5 (everything).
                More force wins more balls and gives away many more fouls and cards.
    """
    target_player_id: str
    force: float = 1.0


@dataclass(frozen=True)
class Hold(Action):
    """Stay in current position.

    With ball: braces against tackles (defender must win strength contest).
    Without ball: no-op. Also the universal fallback action (ADR-0012).
    """
    pass


@dataclass(frozen=True)
class Take(Action):
    """Go to the dead ball and take the restart (issue #288).

    Only counts while a restart of the player's own team waits for its taker.
    He then runs to the ball instead of the man the engine chose. If several
    team-mates ask, the nearest goes. At any other time it is a Hold.
    """


@dataclass(frozen=True)
class Substitute(Action):
    """Come off for a man from the bench (issue #288).

    Only counts while play is stopped and the team can still change somebody,
    which is when `game_state["substitutions"]` is not None. At any other time
    it is a Hold.

    Args:
        on: Roster id of the man who shall come on, from the `bench` of
                `game_state["substitutions"]`. None sends the most suitable one.
    """
    on: str | None = None

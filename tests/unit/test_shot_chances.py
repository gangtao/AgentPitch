"""What makes a shot go wide or get blocked."""
from src.foundation.action_resolution_engine import engine


def _spread(far: float, monkeypatch) -> float:
    """How far a shot from `far` metres strays, in a short match."""
    class Physics:
        def kick_error(self, *_):
            return 1.0

        def harried(self, *_):
            return 0.0

    class Gsm:
        seed = 1

    are = object.__new__(engine.ActionResolutionEngine)
    are.physics, are.gsm = Physics(), Gsm()
    monkeypatch.setattr(are, "_finishing", lambda: 30.0, raising=False)
    monkeypatch.setattr(are, "_shot_max_angle", lambda: 0.25, raising=False)
    man = {"player_id": "team_a_9", "team": "team_a", "position": (105.0 - far, 34.0), "shooting": 13, "skill": 13}
    snap = {"field": {"team_a_goal_x": 0.0, "team_b_goal_x": 105.0, "goal_top": 37.66, "goal_bottom": 30.34}, "players": {}}
    monkeypatch.setattr(are, "_shooting_skill", lambda *_: 13.0, raising=False)
    return are._aim_shot(man, snap, engine.Shoot(angle=0.0, power=17), 1.0, 5)["spread"]


def test_the_help_of_a_short_match_goes_to_the_good_chances(monkeypatch):
    near, edge, far = (_spread(m, monkeypatch) for m in (10.0, 18.0, 28.0))
    assert near < edge < far
    assert far > 0.75           # from far out nearly as in a match of ninety minutes

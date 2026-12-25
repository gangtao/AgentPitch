"""Issue #156 — nobody sprints for a whole match."""
import pytest

from src.core.physics import players as body
from src.foundation.action import Hold, Move
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


def _run(build, effort, ticks, stamina=10, **sim):
    """Speeds (m/s) and the energy left after running up and down the pitch."""
    gsm, are, sandbox = build(**sim)
    _place(gsm, team_a_4=(2.0, 8.0))              # well away from the ball
    gsm.state.players["team_a_4"].update(speed=16, stamina=stamina)
    speeds, direction = [], 1.0
    for tick in range(1, ticks + 1):
        x = gsm.state.players["team_a_4"]["position"][0]
        direction = -1.0 if x > 97.0 else 1.0 if x < 3.0 else direction
        sandbox.actions["team_a_4"] = Move(dx=direction, dy=0.0, speed=effort)
        are.resolve_tick(tick, [])
        speeds.append(are.physics.speed_of("team_a_4"))
    return speeds, gsm.build_player_state("team_a_4")["sprint_energy"], gsm, are, sandbox


def test_a_sprint_ends_after_about_ten_seconds(build):
    speeds, energy, *_ = _run(build, 1.0, 125)
    assert max(speeds[20:60]) == pytest.approx(8.0, abs=0.1)
    assert speeds[-1] < 0.82 * 8.0
    assert energy < 20


def test_stamina_lets_him_sprint_longer(build):
    assert _run(build, 1.0, 60, stamina=20)[1] > _run(build, 1.0, 60, stamina=5)[1] + 10


def test_jogging_costs_nothing_and_rest_restores(build):
    assert _run(build, 0.5, 100)[1] == 100.0
    _, tired, gsm, are, sandbox = _run(build, 1.0, 120)
    sandbox.actions["team_a_4"] = Hold()
    for tick in range(121, 271):
        are.resolve_tick(tick, [])
    assert gsm.build_player_state("team_a_4")["sprint_energy"] > tired + 50


def test_it_can_be_switched_off(build):
    speeds, energy, *_ = _run(build, 1.0, 80, sprint_seconds=0.0)
    assert energy == 100.0 and speeds[-1] > 7.5


def test_half_time_restores_the_energy(build):
    _, tired, gsm, *_ = _run(build, 1.0, 120)
    assert tired < 40
    gsm.restore_all_health()
    assert gsm.build_player_state("team_a_4")["sprint_energy"] == 100.0


def test_speed_falls_smoothly():
    shares = [body.sprint_speed_share(e) for e in range(0, 101, 5)]
    assert shares == sorted(shares) and shares[0] == 0.7 and shares[-1] == 1.0

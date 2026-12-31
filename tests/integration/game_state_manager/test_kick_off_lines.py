"""Issue #214 — nobody stands on a team-mate at the kick-off."""
import math

import pytest

from src.core.game_state_manager import GameStateManager
from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, TeamConfig
from src.foundation.formation_and_role_system import compute_anchors


@pytest.mark.parametrize("shape", [(4, 2, 4), (4, 3, 3), (4, 4, 2), (3, 6, 1), (2, 1, 1)])
def test_defence_midfield_and_attack_line_up_behind_each_other(tmp_path, shape):
    roles = ["GK", *["DEF"] * shape[0], *["MID"] * shape[1], *["FWD"] * shape[2]]
    teams = {slot: TeamConfig(team_id=slot, name=slot, color="#112233", players=[
        PlayerConfig(player_id=f"{slot}_{i}", role=r, speed=12, skill=12, strength=12, save=14 if r == "GK" else 0,
                     discipline=10, dribbling=10) for i, r in enumerate(roles)]) for slot in ("team_a", "team_b")}
    config = MatchConfig(match=MatchParams(seed=1, tick_rate=10, duration_minutes=5, field_width=100.0,
                                           field_height=60.0, match_id="m"),
                         output=OutputConfig(log_dir=str(tmp_path)), **teams)
    gsm = GameStateManager(config, compute_anchors(config))
    gsm.start_match()
    for team in ("team_a", "team_b"):
        players = [p for pid, p in gsm.state.players.items()
                   if p["team"] == team and pid != gsm.state.ball["carrier_id"]]
        spots = [p["position"] for p in players]
        assert min(math.dist(a, b) for i, a in enumerate(spots) for b in spots[i + 1:]) > 3.5
        goal = gsm.state.field[f"{team}_goal_x"]
        depth = {role: [abs(p["position"][0] - goal) for p in players if p["role"] == role] for role in ("DEF", "MID", "FWD")}
        lines = [d for d in depth.values() if d]          # the kicker may be the only one of his line
        # The full-backs of the side that kicks off stand further up, and a lone forward stands at the edge of the circle.
        assert all(sorted(behind)[(len(behind) - 1) // 2] < max(ahead) + 3.0 for behind, ahead in zip(lines, lines[1:]))
        assert max(max(d) for d in lines) < 50.0
        backs = sorted(p["position"][1] for p in players if p["role"] == "DEF")
        if team != gsm.state.players[gsm.state.ball["carrier_id"]]["team"] and len(backs) == 4:
            assert max(b - a for a, b in zip(backs, backs[1:])) < 9.5, "who waits for the kick-off stands together"

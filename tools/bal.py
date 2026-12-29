"""Ordinary teams against each other, both with the same tactic: how lively is the match?"""
import logging, math, statistics as st, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
import tactic_check as C
from src.tactic import compile_tactic

R = {"LCB": {"role": "ball_playing_centre_back"}, "LB": {"role": "attacking_full_back"}, "DM": {"role": "deep_lying_playmaker"}, "LCM": {"role": "box_to_box"},
     "RCM": {"role": "mezzala"}, "LW": {"role": "inside_forward"}, "RW": {"role": "winger"}, "ST": {"role": "advanced_forward"}}
R2 = {**{k: R[k] for k in ("LCB", "LB", "LW", "RW", "ST")}, "LDM": {"role": "ball_winner"}, "RDM": {"role": "deep_lying_playmaker"}, "AM": {"role": "number_10"}}
def look(r): return {k: ({**v, "look_for": ["ST", "LW", "RW"]} if k in ("LCM", "RCM", "DM", "AM", "LDM", "RDM") else v) for k, v in r.items()}
F = {"formation": "4-3-3"}; F2 = {"formation": "4-2-3-1"}
V = [(f"{x} {k}", {"formation": f}, []) for x in ("new", "old") for k, f in enumerate(["4-3-3", "4-4-2", "4-3-1-2", "4-2-3-1", "4-2-4"] * 2)]

def play(job):
    logging.disable(logging.WARNING)
    n, seed = job; _, data, edits = V[n]
    from trusted_strategies import trusted
    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig
    from src.match_recording import read_ticks
    from src.orchestration.tick_engine import TickEngine
    code = compile_tactic(yaml.safe_dump(data))
    for a, b in edits:
        assert code.count(a) == 1, a
        code = code.replace(a, b)
    from src.tactic.presets import FORMATIONS
    line = {"FB": "DEF", "CB": "DEF", "WB": "DEF", "WG": "FWD", "ST": "FWD"}
    base = C.squad()
    squad = [base[0]] + [{**base[1], "role": line.get(kind, "MID"), "name": p} for p, (kind, _) in FORMATIONS[data["formation"]].items()]
    bench = [squad[i] for i in (0, 2, 3, 5, 6, 8, 10)]
    teams = {s: TeamConfig(team_id=k, name=k, players=[PlayerConfig(**p, player_id=f"{s}_{i}") for i, p in enumerate(squad)],
             bench=[PlayerConfig(**{**p, "name": f"{p['name']} 2"}, player_id=f"{s}_{11+i}") for i, p in enumerate(bench)]) for s, k in (("team_a", "red_lions"), ("team_b", "blue_sharks"))}
    if V[n][0].startswith("old"):
        import src.foundation.action_resolution_engine.engine as E; from src.foundation.action_resolution_engine import physics3d as P
        E.FINISHING = 11.5
        class Old(float): pass
        P.OLD = True
    with tempfile.TemporaryDirectory() as folder:
        config = MatchConfig(match=MatchParams(seed=seed, tick_rate=10, duration_minutes=18, field_width=C.W, field_height=C.H, match_id="check"), simulation=SimulationConfig(), output=OutputConfig(log_dir=folder), **teams)
        with trusted():
            TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
        ticks = list(read_ticks(Path(folder) / "match_check"))
    dist = []
    for i, t in enumerate(ticks):
        for a in t["actions"]:
            if a["action"] == "Shoot" and a["result"] == "ok":
                b = t["ball_position"]; x = min(b[0], C.W - b[0]); inbox = x < 16.5 and abs(b[1] - C.H / 2) < 20.2
                goal = any(e["details"].get("goal_scored") for u in ticks[i:i + 25] for e in u["actions"])
                pen = abs(x - 11) < 0.3 and abs(b[1] - C.H / 2) < 0.3
                if not pen: dist.append((math.hypot(x, b[1] - C.H / 2), goal, inbox))
    return dist
    shots = xg = spells = fouls = corners = 0; own = None
    for t in ticks:
        b = t["ball_possession"]
        if b and b != own: own = b; spells += 1
        for a in t["actions"]:
            if a["action"] == "Shoot" and a["result"] == "ok": shots += 1; xg += a["details"].get("xg") or 0.0
            r = a["details"].get("restart_type"); fouls += r == "free_kick_foul"; corners += r == "corner_kick"
    return sum(ticks[-1]["score"].values()), shots, xg, spells, fouls, corners

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--part") + 1].split("/")[0]) - 1
    with ProcessPoolExecutor() as pool:
        R_ = list(pool.map(play, [(n, 700 + i) for i in range(int(sys.argv[-1]) if sys.argv[-1].isdigit() else 40)]))
    D = [d for r in R_ for d in r]; g = sum(d[1] for d in D)
    print(f"BAL {V[n][0]:8s} n {len(D)} goals {g} outside {sum(d[1] for d in D if not d[2])} |" + " ".join(f"{lo}-{hi}:{sum(lo <= d[0] < hi for d in D)}/{sum(d[1] for d in D if lo <= d[0] < hi)}" for lo, hi in ((0, 8), (8, 12), (12, 16), (16, 20), (20, 25), (25, 60))), flush=True)

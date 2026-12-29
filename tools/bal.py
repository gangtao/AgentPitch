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
K = {"goalkeeper": 0}
def full(r, form, back="4-4-2", **team): return {"formation": form, **({"formation_without_ball": back} if back else {}), "players": look(r), **({"team": team} if team else {})}
R3 = {"LCB": R["LCB"], "LB": R["LB"], "LCM": {"role": "deep_lying_playmaker"}, "RCM": {"role": "box_to_box"}, "LM": {"role": "wide_playmaker"}, "RM": {"role": "winger"}, "LS": {"role": "deep_lying_forward"}, "RS": {"role": "advanced_forward"}}
def look(r): return {k: ({**v, "look_for": [x for x in ("ST", "LS", "RS", "LW", "RW") if x in r]} if k in ("LCM", "RCM", "DM", "AM", "LDM", "RDM") else v) for k, v in r.items()}
A = full(R, "4-3-3"); KEEP = lambda x: ("'keep': 0.9,", f"'keep': {x},"); LOST = lambda x: ("'lost': 0,", f"'lost': {x},"); PRESS = lambda x: ("'press': 0.4,", f"'press': {x},")
V = [("a 442", A, []), ("a 451", full(R, "4-3-3", "4-5-1"), []), ("a 4141", full(R, "4-3-3", "4-1-4-1"), []), ("4231 442", full(R2, "4-2-3-1"), []), ("4231", full(R2, "4-2-3-1", None), []), ("442", full(R3, "4-4-2", None), [])]
for k, d in (("a", A), ("4231", full(R2, "4-2-3-1")), ("442", full(R3, "4-4-2", None))):
    V += [(k + " lost15", d, [LOST(15)]), (k + " lost15 keep75", d, [LOST(15), KEEP(0.75)]), (k + " lost15 press5", d, [LOST(15), PRESS(0.5)]), (k + " lost15 keep75 press5", d, [LOST(15), KEEP(0.75), PRESS(0.5)])]
V += [("plain 433 lost15 keep75 press5", F, [LOST(15), KEEP(0.75), PRESS(0.5)]), ("plain 433 lost15 keep6 press5", F, [LOST(15), KEEP(0.6), PRESS(0.5)])]

def play(job):
    logging.disable(logging.WARNING)
    n, seed = job; _, data, edits = V[n]
    from trusted_strategies import trusted
    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig
    from src.match_recording import read_ticks
    from src.orchestration.tick_engine import TickEngine
    code = compile_tactic(yaml.safe_dump(data))
    for a, b in edits:
        assert code.count(a) >= 1, a
        code = code.replace(a, b)
    from src.tactic.presets import FORMATIONS
    line = {"FB": "DEF", "CB": "DEF", "WB": "DEF", "WG": "FWD", "ST": "FWD"}
    base = C.squad()
    squad = [base[0]] + [{**base[1], "role": line.get(kind, "MID"), "name": p} for p, (kind, _) in FORMATIONS[data["formation"]].items()]
    bench = [squad[i] for i in (0, 2, 3, 5, 6, 8, 10)]
    teams = {s: TeamConfig(team_id=k, name=k, players=[PlayerConfig(**p, player_id=f"{s}_{i}") for i, p in enumerate(squad)],
             bench=[PlayerConfig(**{**p, "name": f"{p['name']} 2"}, player_id=f"{s}_{11+i}") for i, p in enumerate(bench)]) for s, k in (("team_a", "red_lions"), ("team_b", "blue_sharks"))}
    with tempfile.TemporaryDirectory() as folder:
        config = MatchConfig(match=MatchParams(seed=seed, tick_rate=10, duration_minutes=18, field_width=C.W, field_height=C.H, match_id="check"), simulation=SimulationConfig(), output=OutputConfig(log_dir=folder), **teams)
        with trusted():
            TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
        ticks = list(read_ticks(Path(folder) / "match_check"))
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
    m = [st.mean(r[k] for r in R_) for k in range(6)]
    print(f"BAL {V[n][0]:32s} goals {m[0]:.2f} shots {m[1]:.1f}±{st.stdev(r[1] for r in R_)/math.sqrt(len(R_)):.1f} xg {m[2]:.2f} spells {m[3]:.0f} fouls {m[4]:.1f} corners {m[5]:.1f}", flush=True)

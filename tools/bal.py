"""Is one option simply better than the others? Every option against the team that says nothing."""
import logging, math, os, statistics as st, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
import tactic_check as C
from src.tactic import compile_tactic
from src.tactic.settings import TEAM

def play(job):
    logging.disable(logging.WARNING)
    text, seed, minutes = job
    from trusted_strategies import trusted
    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig
    from src.match_recording import read_ticks
    from src.orchestration.tick_engine import TickEngine
    side = seed % 2
    plain = yaml.safe_dump({"formation": "4-3-3"})
    codes = [text, plain][::-1 if side else 1]
    bench = [C.squad()[i] for i in (0, 2, 3, 5, 6, 8, 10)]
    teams = {s: TeamConfig(team_id=n, name=n, players=[PlayerConfig(**p, player_id=f"{s}_{i}") for i, p in enumerate(C.squad())],
             bench=[PlayerConfig(**{**p, "name": f"{p['name']} 2"}, player_id=f"{s}_{11+i}") for i, p in enumerate(bench)]) for s, n in (("team_a", "red_lions"), ("team_b", "blue_sharks"))}
    with tempfile.TemporaryDirectory() as folder:
        config = MatchConfig(match=MatchParams(seed=seed, tick_rate=10, duration_minutes=minutes, field_width=C.W, field_height=C.H, match_id="check"), simulation=SimulationConfig(), output=OutputConfig(log_dir=folder), **teams)
        with trusted():
            TickEngine().run_match(config, team_codes={"team_a": compile_tactic(codes[0]), "team_b": compile_tactic(codes[1])})
        ticks = list(read_ticks(Path(folder) / "match_check"))
    me, you = ("team_b", "team_a") if side else ("team_a", "team_b")
    shots = {me: 0, you: 0}; xg = {me: 0.0, you: 0.0}; held = {me: 0, you: 0}
    for t in ticks:
        if t["ball_possession"] in held: held[t["ball_possession"]] += 1
        for a in t["actions"]:
            if a["action"] == "Shoot" and a["result"] == "ok":
                shots[a["player_id"][:6]] += 1; xg[a["player_id"][:6]] += a["details"].get("xg") or 0.0
    s = ticks[-1]["score"]
    return s[me], s[you], shots[me], shots[you], xg[me], xg[you], held[me] / max(1, held[me] + held[you])

if __name__ == "__main__":
    part, of = map(int, sys.argv[sys.argv.index("--part") + 1].split("/")); n = int(os.environ.get("BAL_N", "24"))
    options = [(s.id, o) for s in (TEAM.values() if isinstance(TEAM, dict) else TEAM) for o, v in s.options.items() if v][part - 1::of]
    with ProcessPoolExecutor() as pool:
        for key, option in options:
            R = list(pool.map(play, [(yaml.safe_dump({"formation": "4-3-3", "team": {key: option}}), 500 + i, 18) for i in range(n)]))
            m = [st.mean(r[k] for r in R) for k in range(7)]
            d = st.stdev(r[4] - r[5] for r in R) / math.sqrt(n)
            print(f"BAL {key + ' ' + option:40s} goals {m[0]:.2f}-{m[1]:.2f} shots {m[2]:.1f}-{m[3]:.1f} xg {m[4]:.2f}-{m[5]:.2f} diff {m[4]-m[5]:+.2f} se {d:.2f} ball {100*m[6]:.0f}%", flush=True)

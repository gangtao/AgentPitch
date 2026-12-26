#!/usr/bin/env python3
"""Build the team files, strategies and match configs of the club set.

    python clubs2026/build.py            # rewrite teams/ and strategies/
    python clubs2026/build.py --check    # fail when they are out of date

Inputs: data/players.txt, data/tactics.yaml, data/real_matches.json and
strategies/club.py.tmpl. tools/reality_check.py uses squad() and strategy()
to replay the real fixtures with the real line-ups.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent

# Slots in roster order: (line, tactical side; + is left). Slot 0 is the keeper.
_BACK4 = [("FB", -0.37), ("CB", -0.12), ("CB", 0.12), ("FB", 0.37)]
FORMATIONS = {
    "4-2-3-1": _BACK4 + [("DM", -0.1), ("DM", 0.1), ("WG", -0.38), ("AM", 0.0), ("WG", 0.38), ("ST", 0.0)],
    "4-3-3": _BACK4 + [("CM", -0.16), ("DM", 0.0), ("CM", 0.16), ("WG", -0.38), ("ST", 0.0), ("WG", 0.38)],
    "4-4-2": _BACK4 + [("WM", -0.36), ("DM", -0.1), ("CM", 0.1), ("WM", 0.36), ("ST", -0.12), ("ST", 0.1)],
    "3-4-2-1": [("CB", -0.2), ("CB", 0.0), ("CB", 0.2), ("WB", -0.42), ("DM", -0.1), ("CM", 0.1), ("WB", 0.42),
                ("AM", -0.2), ("AM", 0.2), ("ST", 0.0)],
    "5-4-1": [("WB", -0.4), ("CB", -0.18), ("CB", 0.0), ("CB", 0.18), ("WB", 0.4), ("WM", -0.33), ("DM", -0.1),
              ("CM", 0.1), ("WM", 0.33), ("ST", 0.0)],
}
ROLE = {"FB": "DEF", "CB": "DEF", "WB": "DEF", "DM": "MID", "CM": "MID", "AM": "MID", "WM": "MID", "WG": "FWD", "ST": "FWD"}
# Real line-ups are listed in data-feed order; these need another order to match the slots above.
REORDER = {
    ("barcelona", "Joan García,Koundé,Cubarsí,Eric García,Gerard Martín,Fermín López,Rodri,Olmo,Adeyemi,Raphinha,Gordon"):
        "Joan García,Koundé,Cubarsí,Eric García,Gerard Martín,Rodri,Olmo,Adeyemi,Fermín López,Gordon,Raphinha",
    ("atletico_madrid", "Oblak,Marcos Llorente,Pubill,Le Normand,Grimaldo,Giuliano Simeone,Koke,Cardoso,Barrios,Baena,Julián Álvarez"):
        "Oblak,Marcos Llorente,Pubill,Le Normand,Grimaldo,Giuliano Simeone,Koke,Cardoso,Baena,Barrios,Julián Álvarez",
    ("hull", "Tzolakis,Coyle,Ajayi,Egan,Mendy,Giles,Crooks,Gourna-Douath,Slater,McBurnie,Thomas"):
        "Tzolakis,Coyle,Ajayi,Egan,Mendy,Giles,Thomas,Gourna-Douath,Slater,Crooks,McBurnie",
    ("hull", "Tzolakis,Coyle,Ajayi,Egan,Mendy,Norton-Cuffy,Crooks,Gourna-Douath,Slater,Belloumi,Thomas"):
        "Tzolakis,Norton-Cuffy,Ajayi,Egan,Mendy,Coyle,Thomas,Gourna-Douath,Slater,Belloumi,Crooks",
    ("porto", "Diogo Costa,Alberto Costa,Bednarek,Kiwior,Zaidu,Gabri Veiga,Rosario,Froholdt,William Gomes,Samu,Pepê"):
        "Diogo Costa,Alberto Costa,Bednarek,Kiwior,Zaidu,Froholdt,Rosario,Gabri Veiga,Pepê,Samu,William Gomes",
    ("rb_leipzig", "Vandevoordt,Baku,Lukeba,Orbán,Raum,El Aynaoui,Banzuzi,Gruda,Baumgartner,Nusa,Rômulo"):
        "Vandevoordt,Baku,Lukeba,Orbán,Raum,Banzuzi,El Aynaoui,Baumgartner,Gruda,Rômulo,Nusa",
    ("real_sociedad", "Remiro,Fort,Jon Martín,Sarr,Sergio Gómez,Sučić,Turrientes,Gorrotxategi,Guedes,Kubo,Oyarzabal"):
        "Remiro,Fort,Jon Martín,Sarr,Sergio Gómez,Turrientes,Gorrotxategi,Sučić,Kubo,Oyarzabal,Guedes",
}
MENTAL = ("vision", "decisions", "composure", "anticipation", "off_ball", "positioning", "flair")
SHORT = {"Nobel Mendy": "Mendy"}


def _mental(p: dict, given: list[str]) -> dict[str, int]:
    """The seven mental attributes: as given, otherwise what is usual for his position."""
    skill, passing, dribbling, shooting = p["skill"], p["passing"], p["dribbling"], p["shooting"]
    usual = {
        "GK": (passing - 2, p["save"] - 1, p["save"] - 1, p["save"] - 2, 3, p["save"] - 1, 4),
        "DEF": (passing - 2, skill, skill, skill + 1, skill - 4, skill + 1, dribbling - 4),
        "MID": (passing, skill, skill, skill, skill, skill - 2, dribbling - 1),
        "FWD": (passing, skill - 1, (skill + shooting) // 2, skill, max(skill, shooting), 6, dribbling - 1),
    }[p["role"]]
    return {key: max(1, min(20, by_rule if value == "-" else int(value)))
            for key, by_rule, value in zip(MENTAL, usual, given, strict=True)}


@lru_cache
def pool() -> dict[str, dict[str, dict]]:
    """club -> player name -> attributes."""
    out: dict[str, dict[str, dict]] = {}
    for raw in (HERE / "data/players.txt").read_text(encoding="utf-8").splitlines():
        if raw.startswith("=="):
            club = out.setdefault(raw[2:].strip(), {})
        elif raw.strip() and not raw.startswith("#"):
            name, role, nums, body, *mental = raw.split("|")
            v = [int(x) for x in nums.split()]
            h = [int(x) for x in body.split()]
            if role == "GK":
                p = dict(role=role, speed=10, skill=14, strength=14, save=v[0], dribbling=6, stamina=14, passing=v[1],
                         shooting=4, height_cm=h[0], heading=8, jumping=14, discipline=16, offensive=4, penalty=5)
            else:
                spd, skl, stg, drb, sta, pas, sho = v
                p = dict(role=role, speed=spd, skill=skl, strength=stg, save=0, dribbling=drb, stamina=sta, passing=pas,
                         shooting=sho, height_cm=h[0], heading=h[1], jumping=min(20, (h[1] + stg) // 2 + 1),
                         discipline={"DEF": 14, "MID": 13, "FWD": 10}[role],
                         offensive={"DEF": 12, "MID": 11, "FWD": 8}[role], penalty=max(3, sho - 1))
            p.update(_mental(p, mental[0].split() if mental else ["-"] * 7))
            club[SHORT.get(name, name)] = p
    return out


@lru_cache
def shirt_numbers() -> dict[str, dict[str, int]]:
    return yaml.safe_load((HERE / "data/shirt_numbers.yaml").read_text(encoding="utf-8"))


@lru_cache
def tactics() -> dict[str, dict]:
    return yaml.safe_load((HERE / "data/tactics.yaml").read_text(encoding="utf-8"))


@lru_cache
def real_matches() -> list[dict]:
    return json.loads((HERE / "data/real_matches.json").read_text(encoding="utf-8"))["matches"]


def _left_to_right(formation: list[tuple[str, float]]) -> list[int]:
    """Places of the keeper and the formation in squad order: line by line, each from
    left to right. The line-ups above start at the right-back, the engine expects the left."""
    slots = [("GK", 0.0)] + formation
    line = ["GK", "DEF", "MID", "FWD"]
    return sorted(range(len(slots)), key=lambda i: (line.index(ROLE.get(slots[i][0], "GK")), -slots[i][1]))


def slots_of(club: str) -> list[tuple[str, float]]:
    """Slot of each starting player: line, and side of the pitch (+ = left)."""
    formation = FORMATIONS[tactics()[club]["formation"]]
    return [([("GK", 0.0)] + formation)[i] for i in _left_to_right(formation)]


def squad(club: str, lineup: list[str] | None = None, bench: list[str] | None = None) -> dict:
    """Team dict with the starting eleven in slot order. Default: the club's latest real line-up."""
    t, players = tactics()[club], pool()[club]
    if lineup is None:
        latest = max((m for m in real_matches() if club in (m["home"], m["away"])), key=lambda m: m["date"])
        side = "home" if latest["home"] == club else "away"
        lineup = latest["lineups"][side]
    order = REORDER.get((club, ",".join(lineup)))
    names = order.split(",") if order else lineup
    slots = slots_of(club)
    names = [names[i] for i in _left_to_right(FORMATIONS[t["formation"]])]
    # Hard-tackling clubs foul more: the rating drives both.
    players = {n: {"number": shirt_numbers()[club][n], **p, "offensive": max(1, min(20, round(p["offensive"] * t.get("aggression", 1.0))))}
               for n, p in players.items()}
    eleven = [{"name": n, **players[n], "role": ROLE.get(s[0], "GK")} for n, s in zip(names, slots, strict=True)]
    rest = [n for n in (bench if bench is not None else players) if n in players and n not in names]
    subs = [{"name": n, **players[n]} for n in rest][:12]
    team = {"team_id": club, "name": t["name"], "color": t["color"], "away_color": t["away_color"],
            "strategy": club, "players": eleven}
    if subs:
        team["bench"] = subs
    return team


def strategy(club: str, **override) -> str:
    """Source of the club's strategy."""
    t = {**tactics()[club], **override}
    keys = ("press", "line", "keep", "direct", "width", "overlap", "cross", "commit", "behind", "mark", "left", "shoot", "long")
    title = f"{t['name']}, {t['formation']}." + (f" {t['style']}" if t.get("style") else "")
    slots = slots_of(club)
    return ((HERE / "strategies/club.py.tmpl").read_text(encoding="utf-8")
            .replace("@@TITLE@@", title)
            .replace("@@PARAMS@@", repr({k: t[k] for k in keys}))
            .replace("@@SLOTS@@", repr(slots)))


def outputs() -> dict[Path, str]:
    out = {}
    for club, t in tactics().items():
        team = yaml.safe_dump(squad(club), allow_unicode=True, sort_keys=False)
        out[HERE / f"teams/{club}.yaml"] = f"# {t['name']}, {t['formation']}. Built by clubs2026/build.py.\n{team}"
        out[HERE / f"strategies/{club}.py"] = strategy(club)
    return out


def main() -> int:
    stale = [p for p, text in outputs().items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    if "--check" in sys.argv:
        print("\n".join(f"out of date: {p}" for p in stale) or "up to date")
        return bool(stale)
    for p in stale:
        p.parent.mkdir(exist_ok=True)
        p.write_text(outputs()[p], encoding="utf-8")
    print(f"{len(stale)} files written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

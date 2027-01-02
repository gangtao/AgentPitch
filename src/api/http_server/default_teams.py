"""The teams that are there from the start: Red Lions and Blue Sharks, with eleven men and with five.

Everybody has what a professional in his place usually has (USUAL), and his own strengths and weaknesses on top. Without
ratings of their own the men of a line were all the same, and slow to decide.
"""
from __future__ import annotations

_KEYS = ("speed", "stamina", "strength", "jumping", "heading", "skill", "passing", "shooting", "dribbling",
         "vision", "decisions", "composure", "anticipation", "off_ball", "positioning", "flair", "teamwork", "discipline")
#        spe sta str jum hea ski pas sho dri vis dec com ant off pos fla tea dis
USUAL = {
    "GK": (11, 13, 14, 16, 8, 13, 13, 5, 6, 11, 14, 14, 14, 5, 15, 6, 13, 15),
    "FB": (16, 17, 12, 13, 11, 13, 13, 9, 14, 13, 14, 13, 14, 13, 13, 11, 15, 13),
    "CB": (14, 14, 17, 16, 16, 12, 13, 7, 9, 12, 14, 14, 15, 8, 16, 7, 14, 14),
    "DM": (13, 16, 15, 13, 13, 14, 15, 11, 12, 14, 15, 14, 15, 11, 15, 10, 16, 14),
    "CM": (14, 17, 13, 12, 11, 15, 15, 12, 14, 15, 15, 14, 14, 14, 12, 13, 15, 13),
    "WM": (17, 16, 11, 12, 9, 15, 14, 13, 16, 14, 14, 13, 13, 15, 10, 16, 13, 12),
    "ST": (16, 15, 15, 15, 15, 14, 12, 17, 14, 12, 14, 16, 15, 17, 8, 13, 12, 12),
}

# name, place, height, what he does better and worse than usual. The Lions are strong and press, the Sharks are quick on the ball.
_RED = [
    ("Leo", "GK", 191, {"save": 2, "jumping": 1, "passing": -2}),
    ("Roar", "FB", 180, {"stamina": 2, "strength": 2, "dribbling": -2}),
    ("Mane", "CB", 190, {"heading": 3, "strength": 1, "speed": -1, "passing": -2}),
    ("Pride", "CB", 186, {"positioning": 2, "composure": 2, "decisions": 1, "speed": -1}),
    ("Cub", "FB", 177, {"speed": 2, "dribbling": 1, "positioning": -2, "decisions": -1}),
    ("Tawny", "WM", 178, {"speed": 1, "stamina": 1, "flair": -2, "teamwork": 2}),
    ("Felix", "DM", 185, {"strength": 2, "anticipation": 2, "shooting": -2, "flair": -2}),
    ("Simba", "CM", 181, {"passing": 2, "vision": 2, "speed": -1}),
    ("Aslan", "WM", 176, {"dribbling": 2, "flair": 2, "heading": -2, "discipline": -2}),
    ("Rex", "ST", 188, {"heading": 3, "strength": 3, "speed": -2, "dribbling": -2}),
    ("King", "ST", 180, {"shooting": 2, "composure": 1, "off_ball": 1, "strength": -2, "teamwork": -2}),
]
_RED_BENCH = [
    ("Paw", "GK", 188, {"save": -2}), ("Claw", "CB", 189, {"strength": 1, "passing": -2, "decisions": -1}), ("Fang", "FB", 179, {"speed": 1, "composure": -2}),
    ("Sable", "CM", 180, {"stamina": 1, "vision": -2, "passing": -1}), ("Amber", "WM", 175, {"speed": 2, "decisions": -2, "composure": -1}),
    ("Nova", "ST", 183, {"speed": 2, "shooting": -2, "composure": -2}), ("Duke", "ST", 191, {"heading": 2, "speed": -3, "dribbling": -3}),
]
_BLUE = [
    ("Finn", "GK", 189, {"passing": 3, "composure": 1, "strength": -2}),
    ("Tide", "FB", 178, {"passing": 2, "skill": 2, "strength": -2}),
    ("Reef", "CB", 187, {"strength": 1, "anticipation": 1, "skill": -2}),
    ("Wave", "CB", 185, {"passing": 3, "skill": 2, "vision": 2, "strength": -2, "heading": -2}),
    ("Storm", "FB", 181, {"speed": 2, "stamina": 1, "passing": -2}),
    ("Coral", "WM", 174, {"dribbling": 3, "flair": 2, "strength": -3, "heading": -2}),
    ("Marlin", "DM", 183, {"passing": 2, "composure": 2, "strength": -2, "jumping": -1}),
    ("Ray", "CM", 177, {"skill": 2, "vision": 2, "flair": 1, "strength": -2}),
    ("Bay", "WM", 180, {"shooting": 2, "off_ball": 2, "vision": -2}),
    ("Splash", "ST", 182, {"speed": 2, "dribbling": 2, "heading": -4, "strength": -2}),
    ("Hook", "ST", 184, {"shooting": 1, "passing": 2, "vision": 2, "speed": -2}),
]
_BLUE_BENCH = [
    ("Buoy", "GK", 192, {"save": -2, "jumping": 1}), ("Kelp", "CB", 188, {"heading": 1, "speed": -2, "composure": -1}), ("Shoal", "FB", 176, {"stamina": 1, "heading": -2, "positioning": -1}),
    ("Current", "CM", 182, {"stamina": 2, "skill": -2, "vision": -1}), ("Lagoon", "WM", 173, {"skill": 2, "speed": -2, "stamina": -2}),
    ("Squall", "ST", 179, {"speed": 3, "composure": -3, "shooting": -1}), ("Breaker", "ST", 190, {"heading": 3, "strength": 2, "speed": -3, "skill": -2}),
]
_ROLE = {"GK": "GK", "FB": "DEF", "CB": "DEF", "DM": "MID", "CM": "MID", "WM": "MID", "ST": "FWD"}


def _player(name: str, place: str, height: int, own: dict[str, int]) -> dict:
    usual = {**dict(zip(_KEYS, USUAL[place])), **({"save": 15} if place == "GK" else {})}
    return {"name": name, "role": _ROLE[place], "height_cm": height, **{key: max(3, min(19, value + own.get(key, 0))) for key, value in usual.items()}}


def _team(slug: str, name: str, color: str, away: str, men: list, bench: list = ()) -> dict:
    squad = {"team_id": slug, "name": name, "color": color, "away_color": away, "strategy": "baseline", "players": [_player(*man) for man in men]}
    return {**squad, "bench": [_player(*man) for man in bench]} if bench else squad


def _five(men: list) -> list:
    """Keeper, two defenders, a midfielder and a forward."""
    return [men[i] for i in (0, 1, 2, 5, 9)]


DEFAULT_TEAMS = {
    "red": _team("red", "Red Lions", "#d62839", "#ffffff", _RED, _RED_BENCH),
    "blue": _team("blue", "Blue Sharks", "#2f6fed", "#f4d35e", _BLUE, _BLUE_BENCH),
    "red5": _team("red5", "Red Lions (5)", "#d62839", "#ffffff", _five(_RED)),
    "blue5": _team("blue5", "Blue Sharks (5)", "#2f6fed", "#f4d35e", _five(_BLUE)),
}


def untouched(slug: str, team: object) -> bool:
    """True for a default team as an older version wrote it, without ratings, if nobody has changed it since."""
    now = DEFAULT_TEAMS.get(slug, {})
    bare = {key: [{"name": p["name"], "role": p["role"]} for p in value] if key in ("players", "bench") else value for key, value in now.items()}
    return isinstance(team, dict) and bool(bare) and "players" in team and all(key in bare and bare[key] == value for key, value in team.items())

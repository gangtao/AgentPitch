"""Formations, roles and styles of a described tactic: bundles of settings with a name."""
from __future__ import annotations

_BACK4 = {"LB": ("FB", 0.37), "LCB": ("CB", 0.12), "RCB": ("CB", -0.12), "RB": ("FB", -0.37)}
_BACK3 = {"LCB": ("CB", 0.2), "CB": ("CB", 0.0), "RCB": ("CB", -0.2)}
_BACK5 = {"LWB": ("WB", 0.42), **_BACK3, "RWB": ("WB", -0.42)}
_WINGS3 = {"LW": ("WG", 0.38), "ST": ("ST", 0.0), "RW": ("WG", -0.38)}
_TWO_UP = {"LS": ("ST", 0.11), "RS": ("ST", -0.11)}
_WIDE4 = {"LM": ("WM", 0.36), "LCM": ("CM", 0.1), "RCM": ("DM", -0.1), "RM": ("WM", -0.36)}

# Place on the pitch → what the base tactic knows: line and side (+ = left, share of the width).
# In the order of a squad: goalkeeper, then defence, midfield and attack, each from left to right.
# Wing-backs are listed with the defence.
FORMATIONS: dict[str, dict[str, tuple[str, float]]] = {
    "4-3-3": {**_BACK4, "LCM": ("CM", 0.16), "DM": ("DM", 0.0), "RCM": ("CM", -0.16), **_WINGS3},
    "4-2-3-1": {**_BACK4, "LDM": ("DM", 0.1), "AM": ("AM", 0.0), "RDM": ("DM", -0.1), **_WINGS3},
    "4-4-2": {**_BACK4, **_WIDE4, **_TWO_UP},
    "4-1-4-1": {**_BACK4, "LM": ("WM", 0.38), "LCM": ("CM", 0.14), "DM": ("DM", 0.0), "RCM": ("CM", -0.14), "RM": ("WM", -0.38), "ST": ("ST", 0.0)},
    "4-5-1": {**_BACK4, "LM": ("WM", 0.36), "LCM": ("CM", 0.17), "DM": ("DM", 0.0), "RCM": ("CM", -0.17), "RM": ("WM", -0.36), "ST": ("ST", 0.0)},
    "4-3-1-2": {**_BACK4, "LCM": ("CM", 0.2), "AM": ("AM", 0.0), "DM": ("DM", 0.0), "RCM": ("CM", -0.2), **_TWO_UP},
    "4-2-4": {**_BACK4, "LCM": ("CM", 0.1), "RCM": ("DM", -0.1), "LW": ("WG", 0.38), **_TWO_UP, "RW": ("WG", -0.38)},
    "3-4-3": {**_BACK5, "LCM": ("CM", 0.1), "RCM": ("DM", -0.1), **_WINGS3},
    "3-4-2-1": {**_BACK5, "LAM": ("AM", 0.2), "LCM": ("CM", 0.1), "RCM": ("DM", -0.1), "RAM": ("AM", -0.2), "ST": ("ST", 0.0)},
    "3-5-2": {**_BACK5, "LCM": ("CM", 0.16), "DM": ("DM", 0.0), "RCM": ("CM", -0.16), **_TWO_UP},
    "5-3-2": {**_BACK5, "LCM": ("CM", 0.17), "DM": ("DM", 0.0), "RCM": ("CM", -0.17), **_TWO_UP},
    "5-4-1": {**_BACK5, "LM": ("WM", 0.33), "LCM": ("CM", 0.1), "RCM": ("DM", -0.1), "RM": ("WM", -0.33), "ST": ("ST", 0.0)},
}
# Shapes for `formation_with_ball`: who defends in a back four stands somewhere else in attack.
FORMATIONS |= {
    "3-2-5": {**_BACK3, "LDM": ("DM", 0.1), "RDM": ("DM", -0.1), "LW": ("WG", 0.4), "LAM": ("AM", 0.17), "ST": ("ST", 0.0),
              "RAM": ("AM", -0.17), "RW": ("WG", -0.4)},
    "2-3-5": {"LCB": ("CB", 0.12), "RCB": ("CB", -0.12), "LDM": ("DM", 0.2), "DM": ("DM", 0.0), "RDM": ("DM", -0.2), "LW": ("WG", 0.4),
              "LAM": ("AM", 0.17), "ST": ("ST", 0.0), "RAM": ("AM", -0.17), "RW": ("WG", -0.4)},
}

# The places in words.
PLACES = {"GK": "goalkeeper", "LB": "left back", "LCB": "left centre-back", "CB": "centre-back", "RCB": "right centre-back", "RB": "right back",
          "LWB": "left wing-back", "RWB": "right wing-back", "LDM": "left holding midfielder", "DM": "holding midfielder",
          "RDM": "right holding midfielder", "LCM": "left central midfielder", "RCM": "right central midfielder", "LM": "left midfielder",
          "RM": "right midfielder", "LAM": "left attacking midfielder", "AM": "attacking midfielder", "RAM": "right attacking midfielder",
          "LW": "left winger", "RW": "right winger", "ST": "striker", "LS": "left striker", "RS": "right striker"}

# Everybody at once: `players: {defenders: {...}}`
GROUPS = {"goalkeeper": ("GK",), "defenders": ("FB", "CB", "WB"), "centre_backs": ("CB",), "full_backs": ("FB", "WB"),
          "midfielders": ("DM", "CM", "AM", "WM"), "wingers": ("WG", "WM"), "forwards": ("WG", "ST"), "strikers": ("ST",)}

_FB, _CB, _MID, _ATT, _WIDE = ("FB", "WB"), ("CB",), ("DM", "CM", "AM"), ("AM", "WG", "ST"), ("WG", "WM", "AM", "WB")


def _role(lines: tuple[str, ...], **settings: str) -> dict:
    return {"lines": lines, "settings": settings}


# Roles of the soccer-tactics skill as player settings; `lines` is where they make sense.
ROLES: dict[str, dict] = {
    "goalkeeper": _role(("GK",)),
    "sweeper_keeper": _role(("GK",), sweeping="sweep", distribution="short"),
    "line_keeper": _role(("GK",), sweeping="stay_on_line", distribution="long"),
    # defence
    "centre_back": _role(_CB),
    "stopper": _role(_CB, marking="tight", pressing="more", passing="shorter"),
    "covering_centre_back": _role(_CB, pressing="less", forward_runs="hold_position", tackling="stay_on_feet"),
    "man_marker": _role(_CB + _FB + ("DM", "CM"), marking="tight", forward_runs="hold_position", risk="safe"),
    "ball_playing_centre_back": _role(_CB, risk="risky", passing="more_direct", dribbling="more"),
    "libero": _role(_CB, forward_runs="get_forward", risk="risky", pressing="less", dribbling="more"),
    "wide_centre_back": _role(_CB, forward_runs="get_forward", width="wide"),
    "full_back": _role(_FB),
    "defensive_full_back": _role(_FB, forward_runs="hold_position", crossing="less", dribbling="less"),
    "attacking_full_back": _role(_FB, forward_runs="get_forward", width="wide", crossing="more"),
    "underlapping_full_back": _role(_FB, forward_runs="get_forward", support_run="underlap"),
    "inverted_full_back": _role(_FB, width="narrow", crossing="less", direction="inside"),
    "wing_back": _role(_FB, forward_runs="get_forward", width="wide", crossing="more", run_with_ball="outside"),
    # midfield
    "anchor": _role(_MID, forward_runs="hold_position", position="stay", risk="safe", shooting="less"),
    "ball_winner": _role(_MID, pressing="more", tackling="hard", passing="shorter", risk="safe"),
    "deep_lying_playmaker": _role(_MID, forward_runs="hold_position", risk="risky", on_the_ball="hold_it_up", pressing="less"),
    "half_back": _role(_MID, forward_runs="hold_position", position="stay", risk="safe", pressing="less", build_up="drop_between"),
    "segundo_volante": _role(_MID, forward_runs="get_forward", runs_in_behind="often", shooting="more"),
    "box_to_box": _role(_MID, forward_runs="get_forward", position="roam", pressing="more"),
    "mezzala": _role(_MID, forward_runs="get_forward", width="wide", risk="risky", dribbling="more"),
    "carrilero": _role(_MID, width="wide", risk="safe", forward_runs="hold_position"),
    "number_10": _role(_ATT, position="roam", risk="risky", pressing="less"),
    "enganche": _role(_ATT, position="stay", on_the_ball="hold_it_up", risk="risky", pressing="less"),
    "trequartista": _role(_ATT, position="roam", dribbling="more", risk="risky", pressing="less"),
    "shadow_striker": _role(_ATT, forward_runs="get_forward", runs_in_behind="often", shooting="more"),
    # wide
    "winger": _role(_WIDE, width="wide", run_with_ball="outside", dribbling="more", crossing="more"),
    "inside_forward": _role(_WIDE, run_with_ball="inside", dribbling="more", shooting="more", runs_in_behind="often", crossing="less"),
    "raumdeuter": _role(_WIDE, position="roam", runs_in_behind="often", shooting="more", dribbling="less", pressing="less"),
    "wide_midfielder": _role(_WIDE, crossing="more", pressing="more"),
    "defensive_winger": _role(_WIDE, forward_runs="hold_position", pressing="more", marking="tight"),
    "wide_playmaker": _role(_WIDE, width="narrow", risk="risky", on_the_ball="hold_it_up", crossing="less"),
    # attack
    "advanced_forward": _role(_ATT, runs_in_behind="often", dribbling="more", shooting="more"),
    "poacher": _role(_ATT, runs_in_behind="often", position="stay", dribbling="less", shooting="more", on_the_ball="play_quickly"),
    "target_man": _role(_ATT, on_the_ball="hold_it_up", runs_in_behind="never", dribbling="less", position="stay"),
    "deep_lying_forward": _role(_ATT, forward_runs="hold_position", risk="risky", on_the_ball="hold_it_up"),
    "false_nine": _role(_ATT, forward_runs="hold_position", position="roam", dribbling="more", risk="risky"),
    "pressing_forward": _role(_ATT, pressing="more", tackling="hard", runs_in_behind="often"),
    "second_striker": _role(_ATT, position="roam", runs_in_behind="often", shooting="more"),
}

# Styles of play as team settings.
# What a man plays when nobody says so: by his place in a formation, or by his line without one. Eleven men with the
# same instructions do not make a team: nobody runs in behind, nobody links the lines, and matches are dull.
USUAL_ROLES = {
    "LB": "attacking_full_back", "RB": "full_back", "LCB": "ball_playing_centre_back", "LWB": "wing_back", "RWB": "wing_back",
    "LDM": "ball_winner", "DM": "deep_lying_playmaker", "RDM": "deep_lying_playmaker", "LCM": "box_to_box", "RCM": "mezzala",
    "LM": "wide_playmaker", "RM": "winger", "LAM": "number_10", "AM": "number_10", "RAM": "shadow_striker",
    "LW": "inside_forward", "RW": "winger", "ST": "advanced_forward", "LS": "deep_lying_forward", "RS": "advanced_forward",
    # lines
    "WB": "wing_back", "CM": "box_to_box", "WM": "winger", "WG": "inside_forward",
}
# How a team defends that says nothing about it: two forwards stay up, the others stand in two lines.
USUAL_WITHOUT_BALL = {"4-3-3": "4-4-2"}


def usual_role(place: str, line: str) -> str | None:
    """The role of a man whose role is not described."""
    role = "deep_lying_playmaker" if place == "RCM" and line == "DM" else USUAL_ROLES.get(place)
    return role if role and line in ROLES[role]["lines"] else None


STYLES: dict[str, dict[str, str]] = {
    "balanced": {},
    "positional_possession": {"passing": "shorter", "possession": "keep_it", "tempo": "slow", "width": "wide", "defensive_line": "higher",
                              "pressing": "their_half", "after_losing_the_ball": "counter_press", "after_winning_the_ball": "keep_it",
                              "shooting": "work_it_in", "long_shots": "rarely"},
    "high_press": {"tempo": "fast", "passing": "more_direct", "defensive_line": "higher", "pressing": "everywhere", "pressers": "three",
                   "after_losing_the_ball": "counter_press", "after_winning_the_ball": "counter", "runs_in_behind": "often",
                   "between_the_lines": "close"},
    "mid_block": {"after_losing_the_ball": "regroup", "block_width": "narrow", "between_the_lines": "close"},
    "low_block_counter": {"mentality": "defensive", "defensive_line": "deeper", "pressing": "own_half", "block_width": "narrow",
                          "after_losing_the_ball": "regroup", "after_winning_the_ball": "counter", "runs_in_behind": "often", "passing": "more_direct"},
    "direct_play": {"passing": "much_more_direct", "tempo": "fast", "crossing": "early", "possession": "take_risks", "men_forward": "many"},
    "wing_play": {"width": "wide", "attack_down": "wings", "crossing": "often", "full_backs": "overlap", "corners": "far_post"},
    "catenaccio": {"mentality": "very_defensive", "defensive_line": "much_deeper", "pressing": "own_box", "marking": "man_to_man", "tightness": "tight",
                   "tackling": "hard", "after_losing_the_ball": "regroup", "after_winning_the_ball": "counter"},
    "relational_play": {"width": "narrow", "attack_down": "middle", "passing": "shorter", "tempo": "fast", "dribbling": "more", "through_balls": "often"},
}

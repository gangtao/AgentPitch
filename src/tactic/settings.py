"""The settings a tactic is described with (issue #293).

The one place that knows them: the compiler checks and applies them, the form in
Design shows them, the documentation and the prompt for LLMs are written from them.

A setting has options in words. Every option changes numbers of the base tactic
(`NUMBERS`): `{"press": 0.7}` sets one, `{"press+": 0.2}` adds to what the levels
above have set, `{"fear*": 0.7}` multiplies it. Options are listed from little to
much; the one with no effect is what a description means when it says nothing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Numbers of the base tactic: default, smallest, largest, what it does.
NUMBERS: dict[str, tuple[Any, float, float, str]] = {
    "press": (0.4, 0.0, 1.0, "how far up the pitch the team attacks the ball"),
    "line": (0.55, 0.0, 1.0, "height of the back line"),
    "keep": (0.9, 0.0, 1.8, "what having the ball is worth: high, and nobody risks it"),
    "direct": (0.5, 0.0, 1.4, "what playing forward early is worth"),
    "width": (1.0, 0.7, 1.25, "spread in possession"),
    "overlap": (0.55, 0.0, 1.0, "how high the full-backs go, and how often they overlap"),
    "cross": (0.5, 0.0, 1.2, "how readily wide players cross"),
    "serve": (1.0, 0.0, 4.0, "what a cross is worth against other passes"),
    "flank": (0, -1, 1, "1: the attack goes outside and into the box for the cross, -1: wide men turn inside"),
    "commit": (0.8, 0.0, 1.0, "how many men join the attack"),
    "behind": (0.55, 0.0, 1.0, "how often forwards run in behind"),
    "mark": (0.55, 0.0, 1.0, "how far from his place a defender picks up a man"),
    "left": (0.0, -4.0, 4.0, "side of the attack: + left, - right"),
    "shoot": (0.014, 0.004, 0.06, "how good a chance must be before he shoots"),
    "long": (0.8, 0.0, 1.6, "how readily he shoots from outside the box"),
    "look": (26.0, 4.0, 70.0, "ticks a man with room takes before he plays the ball"),
    "fear": (1.0, 0.3, 2.5, "how much a lost ball weighs when he passes"),
    "through": (0.0, -0.05, 0.12, "extra worth of a pass behind the last defender"),
    "split": (0, -1, 1, "1: looks for the pass behind their last defender and for the man who starts there, -1: leaves it"),
    "toward": (0.0, -5.0, 5.0, "passes to the wing (+) or inside (-)"),
    "dribble": (1.0, 0.2, 4.0, "how readily he takes on a defender"),
    "inside": (0, -1, 1, "wide men with the ball: 1 cut inside, -1 go outside"),
    "early": (0, 0, 1, "1: crosses early instead of going to the goal line"),
    "forward": (0.0, -0.25, 0.25, "stands further forward (+) or back (-) in attack"),
    "wider": (1.0, 0.4, 1.4, "stands wider or narrower than his place in attack"),
    "roam": (1.0, 0.4, 2.5, "how far from his place he looks for the ball"),
    "free": (0, -1, 1, "1: goes where the ball is, on either side, -1: keeps his place"),
    "runner": (None, 0.0, 0.3, "from how far behind their last line he runs in behind; 0: never"),
    "lost": (15, -80, 80, "ticks after losing the ball: + everybody hunts it, - everybody back first"),
    "won": (0, -80, 80, "ticks after winning the ball: + quickly forward, - keep it first"),
    "hunters": (2, 1, 4, "how many go to the man on the ball"),
    "tackle": (1.0, 0.5, 1.5, "from how far he tackles"),
    "force": (1.0, 0.2, 1.5, "how hard he goes in: more balls won, more fouls"),
    "man": (0.0, 0.0, 1.0, "0 zonal marking, 1 man to man"),
    "gap": (1.6, 0.8, 4.0, "metres between a marker and his man"),
    "compact": (1.0, 0.75, 1.3, "width of the team without the ball"),
    "circulate": (0.0, 0.0, 1.5, "how long the ball goes from side to side against a team that stands ready, until a gap opens"),
    "between": (1.0, 0.75, 1.3, "distance between the three lines: smaller is more compact"),
    "fresh": (0.0, -0.3, 1.0, "how much earlier (-) or later (+) tired players are replaced, as a share of the match; 1: only when somebody is hurt"),
    "sweep": (1.0, 0.4, 1.6, "keeper: how far off his line he stands and how early he comes for a ball behind the defence"),
    "launch": (0, -1, 1, "keeper: 1 kicks it long, -1 plays it short even under pressure"),
    "drop": (0, 0, 1, "1: drops between the two centre-backs while the attack is built, if they are pressed by two or more"),
    "lure": (0, -1, 1, "1: many men on the left until the others have come over, then across to the right; -1 the other way round"),
    "under": (0, 0, 1, "full-back: 1 runs past the winger on the inside, not along the line"),
    "hurl": (0, 0, 1, "throw-ins near their goal: 1 long into the box, with the tall ones in it"),
    "corner_zonal": (0.5, 0.0, 1.0, "corners against us: 0 everybody a man, 1 everybody a zone"),
}


@dataclass(frozen=True)
class Setting:
    id: str
    group: str
    label: str
    help: str
    options: dict[str, dict[str, Any]]

    @property
    def usual(self) -> str:
        """The option that means the same as saying nothing."""
        return next(name for name, effect in self.options.items() if not effect)


def _all(*settings: Setting) -> dict[str, Setting]:
    return {s.id: s for s in settings}


TEAM = _all(
    # ---- general
    Setting("mentality", "General", "Mentality", "How much the team risks to score. It moves many of the other settings a little; what you set yourself still counts.", {
        "very_defensive": {"commit+": -0.45, "line+": -0.2, "press+": -0.2, "fear*": 1.35, "behind+": -0.1, "overlap+": -0.25},
        "defensive": {"commit+": -0.25, "line+": -0.1, "press+": -0.1, "fear*": 1.15, "overlap+": -0.12},
        "balanced": {},
        "attacking": {"commit+": 0.15, "line+": 0.1, "press+": 0.1, "fear*": 0.85, "overlap+": 0.12},
        "very_attacking": {"commit+": 0.2, "line+": 0.2, "press+": 0.25, "fear*": 0.7, "behind+": 0.15, "overlap+": 0.25, "forward+": 0.04}}),
    Setting("tempo", "General", "Tempo", "How long a player with room keeps the ball before he plays it.", {
        "slow": {"look": 42.0, "circulate+": 0.6}, "normal": {}, "fast": {"look": 12.0}}),
    Setting("width", "General", "Width", "How far the team spreads with the ball.", {
        "narrow": {"width": 0.8}, "normal": {}, "wide": {"width": 1.12}}),
    Setting("men_forward", "General", "Men forward", "How many join the attack; the others stay behind the ball.", {
        "few": {"commit": 0.2}, "normal": {}, "many": {"commit": 1.0}}),
    # ---- passing
    Setting("passing", "Passing", "Passing", "Short and safe to feet, or early and far forward.", {
        "much_shorter": {"direct": 0.0, "keep+": 0.35, "circulate+": 1.0}, "shorter": {"direct": 0.25, "keep+": 0.15, "circulate+": 0.5}, "mixed": {},
        "more_direct": {"direct": 0.85, "keep+": -0.15}, "much_more_direct": {"direct": 1.25, "keep+": -0.45}}),
    Setting("possession", "Passing", "Keeping the ball", "What the ball is worth to the team when nothing is on.", {
        "take_risks": {"keep": 0.35}, "normal": {}, "keep_it": {"keep": 1.5}}),
    Setting("through_balls", "Passing", "Through balls", "Passes behind their last defender.", {
        "rarely": {"through": -0.05, "split": -1}, "normal": {}, "often": {"through": 0.06, "split": 1}}),
    Setting("attack_down", "Passing", "Side of the attack", "Where the attacks go.", {
        "left": {"left": 1.6}, "both_sides": {}, "right": {"left": -1.6}, "wings": {"toward": 3.0}, "middle": {"toward": -3.0}}),
    Setting("overload", "Passing", "Draw them to one side", "Short passes with many men on one side until the others have come over, then the long ball to the man who waits alone on the far wing.", {
        "left": {"lure": 1}, "none": {}, "right": {"lure": -1}}),
    # ---- final third
    Setting("runs_in_behind", "Final third", "Runs in behind", "How often the forwards start behind the last line.", {
        "rarely": {"behind": 0.15}, "normal": {}, "often": {"behind": 0.95}}),
    Setting("crossing", "Final third", "Crossing", "Crosses from the wings; early ones come before the goal line is reached.", {
        "rarely": {"cross": 0.0, "serve": 0.25, "flank": -1}, "normal": {}, "often": {"cross": 1.0, "serve": 2.0, "flank": 1}, "early": {"cross": 1.0, "serve": 1.6, "early": 1, "flank": 1}}),
    Setting("dribbling", "Final third", "Dribbling", "How readily players take on an opponent.", {
        "less": {"dribble": 0.5}, "normal": {}, "more": {"dribble": 2.2}}),
    Setting("shooting", "Final third", "Patience in front of goal", "Work the ball into the box, or shoot at the first chance.", {
        "work_it_in": {"shoot": 0.034}, "normal": {}, "shoot_early": {"shoot": 0.008}}),
    Setting("long_shots", "Final third", "Shots from distance", "Shots from outside the box.", {
        "rarely": {"long": 0.2}, "normal": {}, "often": {"long": 1.6}}),
    Setting("full_backs", "Final third", "Full-backs", "Whether they stay, follow or overlap.", {
        "stay_back": {"overlap": 0.1}, "normal": {}, "overlap": {"overlap": 0.95}}),
    # ---- without the ball
    Setting("defensive_line", "Without the ball", "Defensive line", "How far from its own goal the back line stands.", {
        "much_deeper": {"line": 0.05}, "deeper": {"line": 0.3}, "normal": {}, "higher": {"line": 0.75}, "much_higher": {"line": 0.95}}),
    Setting("pressing", "Without the ball", "Where the press starts", "How far up the pitch the ball is attacked.", {
        "own_box": {"press": 0.0}, "own_half": {"press": 0.2}, "midfield": {}, "their_half": {"press": 0.7}, "everywhere": {"press": 1.0}}),
    Setting("pressers", "Without the ball", "Pressing intensity", "How many go to the man on the ball.", {
        "one": {"hunters": 1}, "two": {}, "three": {"hunters": 3}}),
    Setting("marking", "Without the ball", "Marking", "Zonal: everybody guards his place and takes who comes into it. Man to man: everybody follows his opponent.", {
        "zonal": {}, "mixed": {"man": 0.35}, "man_to_man": {"man": 1.0}}),
    Setting("tightness", "Without the ball", "How tight", "Distance between a marker and his man, and from how far he picks him up.", {
        "loose": {"mark": 0.25, "gap": 3.4}, "normal": {}, "tight": {"mark": 0.95, "gap": 0.9}}),
    Setting("tackling", "Without the ball", "Tackling", "Stay on your feet, or go in hard: more balls won, more fouls.", {
        "stay_on_feet": {"tackle": 0.65, "force": 0.8}, "normal": {}, "hard": {"tackle": 1.35, "force": 1.2}}),
    Setting("block_width", "Without the ball", "Width of the block", "Narrow closes the middle, wide closes the wings.", {
        "narrow": {"compact": 0.82}, "normal": {}, "wide": {"compact": 1.18}}),
    Setting("between_the_lines", "Without the ball", "Distance between the lines", "How close back line, midfield and forwards stay together. Close leaves no room between them, apart keeps forwards up for the counter.", {
        "close": {"between": 0.82}, "normal": {}, "apart": {"between": 1.2}}),
    # ---- transitions
    Setting("after_losing_the_ball", "Transitions", "After losing the ball", "Hunt it at once, or get back into the block first.", {
        "regroup": {"lost": -40}, "normal": {}, "counter_press": {"lost": 40}}),
    Setting("after_winning_the_ball", "Transitions", "After winning the ball", "Go forward while they are out of place, or keep the ball and build.", {
        "keep_it": {"won": -50}, "normal": {}, "counter": {"won": 50}}),
    # ---- the bench
    Setting("substitutions", "Bench", "Substitutions", "When fresh men come on: two after an hour, two more after 70 minutes, one near the end, and whoever is worn out. All of it 15 minutes earlier or later, or only for injured men.", {
        "early": {"fresh": -0.17}, "normal": {}, "late": {"fresh": 0.12}, "only_when_hurt": {"fresh": 1.0}}),
    # ---- set pieces
    Setting("corners", "Set pieces", "Corners", "Where corners go.", {
        "mixed": {}, "near_post": {"corner": "near"}, "middle": {"corner": "middle"}, "far_post": {"corner": "far"},
        "penalty_spot": {"corner": "edge"}, "short": {"corner": "short"}}),
    Setting("corner_defence", "Set pieces", "Defending corners", "Three men guard the goal area and the others take a man each; or nearly everybody a man; or everybody a zone.", {
        "mixed": {}, "man_to_man": {"corner_zonal": 0.0}, "zonal": {"corner_zonal": 1.0}}),
    Setting("throw_ins", "Set pieces", "Throw-ins near their goal", "To a free man, or long into the box like a corner, with the tall ones in front of the goal.", {
        "normal": {}, "long": {"hurl": 1}}),
)

# One player: more or less than what the team does.
PLAYER = _all(
    Setting("forward_runs", "Movement", "Forward runs", "Join the attack, or hold the position behind it.", {
        "hold_position": {"forward": -0.12, "runner": 0.0}, "normal": {}, "get_forward": {"forward": 0.09}}),
    Setting("runs_in_behind", "Movement", "Runs in behind", "Start behind the last defender. Midfielders and full-backs do it only when told to.", {
        "never": {"runner": 0.0}, "normal": {}, "often": {"behind": 0.95, "runner": 0.16}}),
    Setting("position", "Movement", "Freedom", "Stay where the formation puts him, or roam to find the ball.", {
        "stay": {"roam": 0.5, "free": -1}, "normal": {}, "roam": {"roam": 1.8, "free": 1}}),
    Setting("width", "Movement", "Width", "Stand further inside or on the touchline.", {
        "narrow": {"wider": 0.55}, "normal": {}, "wide": {"wider": 1.2}}),
    Setting("build_up", "Movement", "In the build-up", "A midfielder who drops between the two centre-backs when two or more press them: the centre-backs move apart and the full-backs go up.", {
        "normal": {}, "drop_between": {"drop": 1}}),
    Setting("support_run", "Movement", "Past the winger", "A full-back runs past the man on the ball outside, along the line, or inside him into the gap next to their centre-back.", {
        "overlap": {}, "underlap": {"under": 1}}),
    Setting("dribbling", "With the ball", "Dribbling", "Take opponents on, or pass.", {
        "less": {"dribble*": 0.45}, "normal": {}, "more": {"dribble*": 2.5}}),
    Setting("run_with_ball", "With the ball", "Where he runs with it", "A wide player cuts inside or goes outside.", {
        "outside": {"inside": -1}, "normal": {}, "inside": {"inside": 1}}),
    Setting("on_the_ball", "With the ball", "Time on the ball", "Play it at once, or hold it up until others arrive.", {
        "play_quickly": {"look*": 0.4}, "normal": {}, "hold_it_up": {"look*": 1.9}}),
    Setting("shooting", "With the ball", "Shooting", "How good a chance he needs.", {
        "less": {"shoot*": 1.8, "long+": -0.35}, "normal": {}, "more": {"shoot*": 0.55, "long+": 0.35}}),
    Setting("passing", "Passing", "Passing", "Shorter or more direct than the team.", {
        "shorter": {"direct+": -0.5}, "normal": {}, "more_direct": {"direct+": 0.7}}),
    Setting("risk", "Passing", "Risk", "Only safe passes, or the difficult one that opens the defence.", {
        "safe": {"fear*": 2.4, "keep*": 1.35, "through+": -0.02}, "normal": {}, "risky": {"fear*": 0.35, "keep*": 0.4, "through+": 0.03}}),
    Setting("direction", "Passing", "Direction", "Where he looks first.", {
        "inside": {"toward": -4.5}, "left": {"left": 2.6}, "normal": {}, "right": {"left": -2.6}, "outside": {"toward": 4.5}}),
    Setting("crossing", "Passing", "Crossing", "Crosses when he is out wide.", {
        "less": {"cross+": -0.5, "serve*": 0.3}, "normal": {}, "more": {"cross+": 0.5, "serve*": 2.2}, "early": {"cross+": 0.5, "serve*": 1.7, "early": 1}}),
    Setting("pressing", "Without the ball", "Pressing", "Go to the ball earlier or later than the team.", {
        "less": {"press+": -0.3}, "normal": {}, "more": {"press+": 0.35}}),
    Setting("marking", "Without the ball", "Marking", "Guard the zone, or stay close to a man.", {
        "zonal": {"man": 0.0}, "normal": {}, "tight": {"man": 0.6, "gap": 1.0, "mark": 0.9}}),
    Setting("tackling", "Without the ball", "Tackling", "Stay on his feet, or go in hard.", {
        "stay_on_feet": {"tackle": 0.65, "force": 0.8}, "normal": {}, "hard": {"tackle": 1.35, "force": 1.2}}),
    Setting("sweeping", "Goalkeeper", "Off his line", "Stay on the line, or stand high and sweep up balls behind the defence. Only for the goalkeeper.", {
        "stay_on_line": {"sweep": 0.55}, "normal": {}, "sweep": {"sweep": 1.4}}),
    Setting("distribution", "Goalkeeper", "Distribution", "Short to a defender, or long to the forwards (to those he looks for, if you name some). Only for the goalkeeper.", {
        "short": {"launch": -1}, "normal": {}, "long": {"launch": 1}}),
)
OPPONENTS = {"playmaker": "their midfielder who passes best", "striker": "their forward who shoots best",
             "dribbler": "their best dribbler"}

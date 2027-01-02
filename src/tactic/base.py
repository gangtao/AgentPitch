# The base tactic (issue #293): one complete way to play that every described tactic inherits.
#
# This is a strategy like any other: it only sees what decide() is given and runs in the sandbox. The compiler
# (compiler.py) puts the numbers of a description between the two marks below. Nobody edits the result; what a
# description cannot say goes into the hooks of its `code` part.
#
# T holds the numbers of one player: the settings of his team, his role and his own, already combined. settings.py
# explains what each of them does. A number at its default changes nothing.
# --- description ---
SLOTS = None      # line and side (+ = left) of each player in roster order; None: from the roles in the squad
SLOTS_WITH = None      # the same with the ball, when it is another shape
SLOTS_BACK = None      # the same without the ball
PLANS = [{"when": None, "players": [{'press': 0.4, 'line': 0.55, 'keep': 0.9, 'direct': 0.5, 'width': 1.0, 'overlap': 0.55, 'cross': 0.5, 'serve': 1.0, 'commit': 0.8, 'behind': 0.55, 'mark': 0.55, 'left': 0.0, 'shoot': 0.014, 'long': 0.8, 'look': 26.0, 'fear': 1.0, 'through': 0.0, 'toward': 0.0, 'dribble': 1.0, 'inside': 0, 'early': 0, 'forward': 0.0, 'wider': 1.0, 'roam': 1.0, 'runner': None, 'lost': 15, 'won': 0, 'hunters': 2, 'tackle': 1.0, 'force': 1.0, 'man': 0.0, 'gap': 1.6, 'compact': 1.0, 'between': 1.0, 'circulate': 0.0, 'fresh': 0.0, 'sweep': 1.0, 'launch': 0, 'drop': 0, 'under': 0, 'hurl': 0, 'corner_zonal': 0.5, 'hub': {}, 'to': {}, 'target': None, 'corner': None}]}]
TAKERS = {}      # who takes corners, free kicks near their goal and penalties: places in the squad, the first choice first
# --- end of description ---
KEEPER = {True: (2.9, 5.2, 10.1, 14.8, 19.7, 22.3, 22.3), False: (1.6, 2.3, 4.5, 8.0, 13.0, 17.0, 17.0)}      # metres off his line, by where the ball is
HOOKS = {}      # the team's own code: name of the moment → function
NOTES = {}      # what that code wants to remember
# we attack, my run ends, my next run starts, its y, where I offer myself, when I look again, my form of the moment, until when, whom I help,
# who has the ball, who had it before, how often it went to and fro, since when, since when I slow down for a kick, last tick of that,
# was I offside when the ball was played, when the ball changed sides, whom I mark, which plan, when I look at the plan again,
# until when I make this move with the ball, where it goes, since when we have the ball,
# until when I run on after a pass, since when I hold a throw-in, until when I stay near the line after one,
# what I have decided to do without the ball in attack, until when I do not think again, where, what that place moves with
MEM = [None, 0, 0, 0, None, 0, 0.5, 0, None, None, None, 0, 0, -9, -9, False, -9999, None, 0, 0, 0, None, 0, 0, None, 0, None, 0, None, 0, 0, "home", None]
CALM = [0.0, 0.0, -99, 0.0]      # the ball as the block follows it: not every touch, but where the game goes
SWAP = {"since": None, "shape": None}      # who takes whose place on the way home, from the moment the ball was lost
PLACE = [0.0, 0.0, -99]      # his place in the block as it was a moment ago: how high, how far aside, when
ASIDE = [0.0, 0.0, None]      # how far he stands from his place in the block, and for whom
FRONT = {"due": -9, "who": {}, "next": None}      # who keeps which of them busy when the ball is ours: when we look again, {id: post}, and who takes the middle if it is left
SHARE = {"due": -9, "cid": None, "who": {}, "first": None}      # who takes whom without the ball: when we look again, who had the ball then, {id: opponent, "cover" or None}, who goes to the ball
TAKER = {"seen": -99, "since": 0}      # how long he has been standing over a dead ball
DROPS = [None, None]      # the midfielder who drops between our centre-backs now, and when that was looked at last
THROWN = [-99]      # last tick of a throw-in, ours or theirs
THROW = {"seen": -99}      # our throw-in: last tick of it, where, who stands at which of the four places, since when they run, what they run, who had it thrown to him
DEAD = [-99, 0]      # the ball is dead: last tick of it, since when
WATCHES = [False]      # he is about where he should be: he stands and watches
CORNER = {"seen": -99}      # the corner that is being taken: last tick of it, since when, who does what, when that was worked out
AUTO = []      # SLOTS, or the line-up found in the squad
AIR = [0, 0.0, None]     # the last tick somebody had the ball; how he judges this one; where he means to meet it
MEET = [-9, 0.0, (0.0, 0.0), 0.0, 1.0]     # the loose ball he goes for: last tick of that, when and where he meets it, how high it is then, how hard he runs
COURSE = {"seen": -9}      # the run he is on: last tick of it, how he runs (m/s), until when he does not change his mind, since when he would like to, who had the ball
HUNT = {"since": -99, "until": -99, "from": (0.0, 0.0), "over": -99, "waits": -99}      # the whole group hunts the ball: since when, until when, where it began (how high, how far aside), when they were played through, when they last waited for the moment
UP = [-99]      # when they last played the ball back: then the line steps up
NEXT = [-9, None, None]      # their pass is on its way: when he last looked where it will be taken, where, and by whom
PLAYED = [-99]      # when he last passed the ball
ROUND = [None, None]      # the wall pass he goes for: where he wants it back, and the man he runs past
PUSH = [0.0]      # how hard he starts, stops and turns at least, in metres a second every second: 0 he has time, ALL he has when it is his turn
GOAL = [None, 0.0, 0.0]      # where he is going, and how that place itself moves (m/s): a place in the block goes with the block
SEEN = []      # the man on the ball as this player saw him in the last ticks: (who, tick, position, velocity)
HASTE = [1.0]  # how fast he runs at most at the moment, unless he has to: 1 = sprint
FEET = [-9, 0, None, 0]   # the man on the ball: last tick, when to think again, what he does until then (direction, pace, name), how near they were
SIEGE = [None]   # since when we have had the ball near their box
CLAIM = [-9, (0.0, 0.0)]      # when the keeper was last on his way to a high ball, and where he means to have it
ROOM = [-99, None]      # when he last took the ball aside to open the way for a shot, and where to
MOMENT = [-9, 0, 0]   # last tick with the ball, when to think again, what decides chance until then
CYCLE = 550   # ticks from one attack to the next in a long match
STARS = 0.005   # how much the team looks for its best attackers
# What a man can do with the ball at his feet: direction against the way to the goal, pace (1 = sprint), name
WAYS = ((1.0, 0.0, 0.15, "hold"), (1.0, 0.0, 0.42, "on"), (0.7, 0.7, 0.42, "on"), (0.7, -0.7, 0.42, "on"), (0.0, 1.0, 0.42, "across"), (0.0, -1.0, 0.42, "across"),
        (-0.7, 0.7, 0.42, "back"), (-0.7, -0.7, 0.42, "back"), (-1.0, 0.0, 0.42, "back"), (1.0, 0.0, 0.7, "on"), (0.7, 0.7, 0.7, "on"), (0.7, -0.7, 0.7, "on"),
        (0.0, 1.0, 0.65, "across"), (0.0, -1.0, 0.65, "across"), (1.0, 0.0, 1.0, "on"), (0.75, 0.66, 1.0, "on"), (0.75, -0.66, 1.0, "on"))
OUT = 0.1     # what it is worth to bring the ball out of the own third, over its whole length
TAKES_ON = {"WG": 1.0, "WM": 1.0, "AM": 1.0, "ST": 0.8, "FB": 0.75, "WB": 0.8, "CM": 0.5}      # whose job it is to beat a man
LOOKED = 0.019      # how often a man has looked around before the ball comes, for every point of vision and decisions
HASTY = 0.009  # what it is worth to play a ball on at once instead of taking it first
RISKY = 0.45    # how likely he loses it within a moment with a man right on him
RUN = 24   # ticks of one run in behind
SHOULDER_TO_SHOULDER = 0.62      # metres from man to man in a wall
GAP = 2.4   # how open the way and the gap must be for it, in metres
# How far up each line stands in attack, own goal to theirs, for the ball at KNOTS: tracking data of real matches
KNOTS = (0.09, 0.325, 0.5, 0.69, 0.885)
ATTACK = {"CB": (0.2, 0.32, 0.445, 0.53, 0.55), "DM": (0.26, 0.365, 0.475, 0.57, 0.61), "FB": (0.29, 0.375, 0.485, 0.61, 0.69),
          "WB": (0.32, 0.41, 0.53, 0.66, 0.77), "CM": (0.35, 0.455, 0.557, 0.67, 0.75), "WM": (0.42, 0.505, 0.595, 0.715, 0.82),
          "AM": (0.45, 0.53, 0.62, 0.74, 0.85), "WG": (0.47, 0.525, 0.635, 0.755, 0.86), "ST": (0.532, 0.566, 0.675, 0.79, 0.89)}
BACK = 0.015
OWN_WAY = 0.45       # however undisciplined he is: so much of what the coach asks he does
QUICKLY, ALL = 4.0, 99.0
SPARE, EARLY, STOPS = 0.2, 0.35, 4.0       # seconds in hand with which he chooses where to meet a ball, seconds before it he wants to be there, how hard he brakes (m/s²)
BRISK = 0.77       # a run short of a sprint: about 6.5 m a second. More only where it can still change something
RUNS_BACK = 0.75       # how fast a midfielder at most runs who is still in front of the ball in our half
WAITS = 5.0    # how much he minds going forward alone against a side that stands ready
LAY_OFF = 0.6   # how often a man in front of the goal who is played at finds the one who comes from behind him
CHOOSY = 2.8    # how much better than the bare minimum a chance has to be
JOG, STRIDE = 0.36, 0.02      # how they keep their place in the team
LEAVE = 0.012      # how far a defender leaves his line to stay with a man
# Corners are rehearsed. They wait in a bunch and burst apart together: where each waits and where he wants to be when the ball is, in metres
# from the goal line and towards the taker. "far" comes from behind the far post, "edge" from the edge of the area, "flick" heads it on at the near post.
ROUTINES = {"far": {"near": ((7.4, -5.4), (4.8, 3.6)), "spot": ((9.0, -6.4), (5.3, -0.4)), "far": ((8.0, -8.9), (6.0, -5.2)), "block": ((9.9, -8.2), None), "late": ((11.3, -6.9), (8.6, 1.0))},
            "edge": {"near": ((11.8, 2.6), (5.0, 4.0)), "spot": ((13.2, 0.9), (5.8, 0.3)), "far": ((12.0, -1.0), (6.2, -4.8)), "block": ((11.0, 0.8), None), "late": ((14.8, -0.4), (9.5, -1.5))},
            "flick": {"near": ((8.7, -0.8), (5.2, 5.2)), "spot": ((10.0, -4.0), (4.6, -2.0)), "far": ((9.8, -6.2), (4.8, -5.0)), "block": ((8.4, -3.4), None), "late": ((11.8, -3.2), (8.2, 0.6))}}
LOOK = [1.0]   # how fast at most while he still looks what happens, or stands ready near the ball
RUNS = {"seen": -99}      # our free kick into the box: last tick of it, where it is, who attacks which place
WALL = {"spot": None, "seen": -99, "who": {}}      # the wall against their free kick: for which, last tick of it, who stands where
GUARD = [-99, None]      # I shut the touchline at their throw-in or free kick: last tick of it, where
HURRY = 0.34       # how fast they get back into their lines
GOALSIDE = {"CB": 3.0, "FB": 3.0, "WB": 3.0, "DM": 5.0, "CM": 4.0, "WM": 3.0, "AM": -4.0, "WG": -4.0, "ST": -30.0}   # how far behind the ball they get when we do not have it, in metres
DEPTH = (0.093, 0.127, 0.17, 0.222, 0.278, 0.336, 0.402, 0.483, 0.522, 0.525)   # the back line by where the ball is, own goal to theirs
TUCKED = 11.0      # metres to either side of its middle that the back line covers in front of its own goal
LINES = {"DM": 0.055, "CM": 0.068, "WM": 0.07, "WG": 0.086, "AM": 0.10}   # how far in front of the back line they defend
RING = ((1.0, 0.0), (0.7, 0.7), (0.7, -0.7), (0.0, 1.0), (0.0, -1.0), (-0.7, 0.7), (-0.7, -0.7), (-1.0, 0.0))
# Who suits which post in front of their goal, in metres of way: the middle of their last line, its two ends, the space in front of it.
POSTS = {"middle": {"ST": -14.0, "AM": -1.0, "WG": 2.0, "WM": 8.0, "CM": 9.0}, "end": {"WG": -14.0, "WM": -10.0, "WB": -12.0, "FB": 0.0, "ST": 7.0, "AM": 9.0, "CM": 14.0},
         "hole": {"AM": -14.0, "CM": -5.0, "WG": 1.0, "WM": 1.0, "ST": 2.0, "DM": 4.0, "FB": 18.0}}
RUNNERS = {"ST": 0.08, "WG": 0.12, "WM": 0.14, "AM": 0.16}   # who runs, and from how far behind the line
# How each line passes: fear of losing the ball, pull towards passes that take opponents out, towards the wing (+) or the middle (-)
PASSER = {"GK": (1.2, 0.6, 0.3), "CB": (1.1, 1.0, 0.0), "FB": (1.0, 0.7, 0.5), "WB": (0.9, 1.1, 0.5), "DM": (1.0, 0.7, 0.0),
          "CM": (0.9, 0.6, 0.0), "AM": (0.7, 0.8, -0.3), "WM": (0.8, 0.8, 0.2), "WG": (0.75, 0.8, 0.0), "ST": (0.75, 0.5, -0.2)}
# Whom the others look for while the attack is built: the men at the back and in the middle, seldom the striker with a man at his back
SEEK = {"GK": 0.0, "CB": 0.010, "FB": -0.004, "WB": -0.004, "DM": 0.008, "CM": 0.004, "AM": 0.0, "WM": -0.004, "WG": -0.006, "ST": -0.015}
# Throw-ins: who takes them (metres he may be further away than another man), and where the others offer themselves, by third of the
# pitch: metres forward and into the pitch from the spot. One comes short, one goes down the line, one is behind the ball, one inside.
THROWER = {"FB": 16.0, "WB": 16.0, "WM": 5.0, "WG": 2.0, "CB": -10.0, "ST": -14.0}
AROUND_THROW = (((6.0, 5.5), (14.0, 3.5), (-8.0, 9.0), (4.0, 15.0)), ((4.0, 7.0), (13.0, 4.0), (-9.0, 8.0), (0.0, 15.0)), ((1.0, 8.0), (11.0, 4.5), (-10.0, 8.0), (-5.0, 15.0)))
# What they have rehearsed for it: where the man at each of those four places runs when the taker is ready (so far the others only stand), and who
# of them is to have it. "short": he comes with his marker at his back and gives it back at once, to the taker or the third man who runs past him.
# "swap": one leads his man away, another comes into the room he leaves. "line": one comes, and behind his back another goes down the line.
THROWS = {"short": (((2.2, 5.0), (19.0, 3.5), None, (7.5, 8.5)), 0), "swap": (((13.0, 12.0), None, None, (4.5, 6.5)), 3), "line": (((1.5, 5.5), (25.0, 3.5), None, None), 1)}
RATED = {"GK": ("save", "save", "skill", "passing"), "DEF": ("strength", "strength", "speed", "skill", "passing"),
         "MID": ("passing", "passing", "skill", "stamina", "dribbling"), "FWD": ("shooting", "shooting", "speed", "dribbling", "skill")}
CHANGES = ((0.60, 2), (0.75, 4), (0.87, 5))      # share of the match → how many fresh men are on by then
SPACES = ((9, 0), (17, 0), (8, 7), (8, -7), (0, 9), (0, -9))   # where a pass can go next to a team-mate: forward, sideways


def derive(t, line):
    """What follows from the settings of a player, worked out once."""
    if "hold" in t:
        return t
    keep = t["keep"]
    t["hold"] = 0.008 + 0.055 * keep ** 2      # what having the ball is worth, in goals
    t["caution"] = (0.8 + 0.5 * keep ** 2) / t["dribble"]      # how much he shies away from taking on a defender
    t["patience"] = 0.27 * t["shoot"] / 0.027      # how much better a pass must be than a shot
    t["wing"] = 0.03 + 0.06 * t["cross"]      # what it is worth to have the ball where a cross can be played
    t["slack"] = 0.033 * t["behind"] - 0.012      # how far beyond the last defender a runner still looks onside to the passer
    t["near"] = 9.0 + 4.0 * max(0.0, 1.0 - keep)      # how close the helpers of the man on the ball come
    t["out"] = 0.0035 * (0.6 + 0.8 * t["direct"]) * (1.1 - 0.35 * keep)      # what it is worth to take one opponent out of the game
    t["rest"] = 120.0 + 640.0 * (1.0 - t["behind"])      # ticks between two runs of a forward
    if t["runner"] is None:
        t["runner"] = RUNNERS.get(line, 0.0)      # from how far behind the line he runs in behind; 0: he does not
    return t


def takes_it(told, man):
    """The coach's settings as this man follows them, worked out once (issue #458).

    Discipline is the weight of what he is told against what he would do by himself. That is not chance: it comes from what he
    is good at. With nothing special asked of him there is little to disobey. Teamwork is another matter: whether he plays for
    the others or for himself, whatever he is told.
    """
    who = (man.get("number"), man["discipline"], man.get("teamwork"), man["dribbling"])      # a substitute has habits of his own
    if told.get("whose") == who:
        return told["mine"]
    def over(key, usual):
        return man.get(key, usual) - usual
    fierce, tricks, shot, forward = over("offensive", 12), over("flair", 12), over("shooting", 13), over("off_ball", 13) - over("positioning", 13)
    likes = {"dribble": max(0.5, min(2.0, 1.0 + 0.08 * over("dribbling", 13))), "shoot": 0.014 * (1.0 - 0.04 * shot), "long": 0.8 + 0.04 * shot,
             "forward": max(-0.06, min(0.06, 0.004 * forward)), "roam": max(0.6, 1.0 + 0.06 * tricks), "fear": max(0.5, 1.0 - 0.05 * tricks),
             "tackle": max(0.7, min(1.3, 1.0 + 0.03 * fierce)), "force": max(0.6, min(1.3, 1.0 + 0.03 * fierce)),
             "press": max(0.1, min(0.8, 0.4 + 0.02 * fierce)), "overlap": max(0.1, min(0.95, 0.55 + 0.02 * forward)),
             "direct": 0.5, "keep": 0.9, "look": 26.0, "behind": 0.55, "mark": 0.55, "wider": 1.0, "between": 1.0, "man": 0.0, "gap": 1.6, "toward": 0.0, "left": 0.0, "cross": 0.5, "serve": 1.0}
    share = max(OWN_WAY, min(1.0, 1.0 - 0.07 * (14 - man["discipline"])))
    mine = {}
    for key, value in told.items():
        if key in ("mine", "whose", "then"):
            continue
        mine[key] = likes[key] + share * (value - likes[key]) if share < 1.0 and key in likes else value
    others = over("teamwork", 13)
    mine["shoot"] = mine["shoot"] * max(0.7, 1.0 + 0.025 * others)        # he looks for the better placed man first
    mine["dribble"] = mine["dribble"] * max(0.7, 1.0 - 0.03 * others)
    told["mine"], told["whose"] = mine, who
    return mine


def after_winning(t, line):
    """His settings for the moments after the ball has been won: counter (won > 0) or keep it (won < 0)."""
    if "then" not in t:
        fast, new = t["won"] > 0, {}
        for key, value in t.items():
            if key not in ("hold", "caution", "patience", "wing", "slack", "near", "out", "rest"):
                new[key] = value
        new["direct"] = min(1.4, t["direct"] + 0.5) if fast else 0.4 * t["direct"]
        new["keep"] = 0.55 * t["keep"] if fast else max(1.3, t["keep"])
        new["behind"] = max(0.85, t["behind"]) if fast else 0.5 * t["behind"]
        new["look"] = 0.4 * t["look"] if fast else 1.3 * t["look"]
        t["then"] = derive(new, line)
    return t["then"]


def lineup(players, team):
    """Line and side of everybody, from the roles in the squad, for a team of any size."""
    size = max([int(q.split("_")[-1]) for q, p in players.items() if p["team"] == team]) + 1
    out = [("GK", 0.0)] * size
    for role in ("DEF", "MID", "FWD"):
        who = sorted([int(q.split("_")[-1]) for q, p in players.items() if p["team"] == team and p["role"] == role])
        n = len(who)
        for i, place in enumerate(who):
            side = (0.5 - i / (n - 1)) if n > 1 else 0.0      # + is left, the squad is listed from left to right
            edge = i in (0, n - 1)
            if role == "DEF":
                slot = ("FB" if edge and n == 4 else "WB" if edge and n > 4 else "CB", side * (0.74 if n == 4 else 0.8 if n > 4 else 0.4 if n == 3 else 0.3))
            elif role == "MID":
                slot = ("WM" if edge and n > 3 else "DM" if n == 3 and i == 1 or n == 1 or n == 4 and i == 1 or n == 5 and i == 2 else "CM", side * (0.72 if n > 3 else 0.32))
            else:
                slot = ("WG" if edge and n > 2 else "ST", side * (0.76 if n > 2 else 0.22))
            out[place] = slot
    return out


def plan_now(game_state, team):
    """Which part of the description holds now: the last one whose condition is true."""
    tick = game_state["tick"]
    minute = 90.0 * tick / max(1.0, tick + game_state["ticks_remaining"])
    score, lead = game_state["score"], 0
    for name, goals in score.items():
        lead += goals if name == team else -goals
    now = 0
    for n, plan in enumerate(PLANS):
        when = plan["when"]
        if when and when[0] <= minute < when[1] and when[2] <= lead <= when[3]:
            now = n
    return now


def think(game_state, player_state):
    """What he would do now, if he could start from scratch in every tenth of a second. decide() makes a man's run of it."""
    f = game_state["field"]
    W, H = f["width"], f["height"]
    team, me_id = game_state["my_team"], game_state["my_player_id"]
    opp_team = "team_b" if team == "team_a" else "team_a"
    own_x, opp_x = f[team + "_goal_x"], f[opp_team + "_goal_x"]
    d = 1.0 if opp_x > own_x else -1.0
    cy = H / 2.0
    gy = (f["goal_top"] + f["goal_bottom"]) / 2.0
    pos = player_state["position"]
    ball = game_state["ball"]
    bp, bv = ball["position"], ball["velocity"]
    P = game_state["players"]
    cid = ball["carrier_id"]
    kicker = game_state["restart_kicker"]
    ready = player_state["cooldown_remaining"] <= 0
    idx = int(me_id.split("_")[-1])
    tick = game_state["tick"]
    if len(PLANS) > 1 and tick >= MEM[19]:
        MEM[18], MEM[19] = plan_now(game_state, team), tick + 10
    if not AUTO:
        AUTO.extend(SLOTS or lineup(P, team))
    S = AUTO
    line, side = S[idx] if idx < len(S) else ("DM", 0.0)
    side = -side     # as an offset times d: y grows downwards, so left of the attack is smaller y
    if line == "DM" and not SLOTS_WITH:
        # of two holding midfielders the better attacker goes forward
        for k, slot in enumerate(S):
            other = game_state["players"].get(me_id[:7] + str(k))
            if slot[0] == "DM" and k != idx and other:
                mine_, his = [p["shooting"] + p["passing"] + 0.01 * p["stamina"] for p in (player_state, other)]
                if mine_ > his or mine_ == his and idx < k:
                    line = "CM"

    plan = PLANS[MEM[18]]["players"]
    n = idx if idx < len(plan) else 0
    if "place" in plan[0]:
        n = [i for i, entry in enumerate(plan) if entry["place"] == line][0]      # described by line, not by place
    T = derive(takes_it(plan[n], player_state), line)
    HUB = T["hub"]      # who runs the game: place in the squad → how much the others look for him

    def adv(p):
        return (p[0] - own_x) * d / W

    def dist(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

    def at(a, y):
        return (own_x + d * W * max(0.01, min(0.99, a)), max(1.5, min(H - 1.5, y)))

    mates = [(q, p) for q, p in P.items() if p["team"] == team and q != me_id]
    opps = [p for p in P.values() if p["team"] != team]
    opos = [p["position"] for p in opps]

    def near_opp(p):
        return min([dist(p, o) for o in opos] or [99.0])

    def over(t, loft=32.0):
        """Where a high ball has to land so that it is at head height at `t`: the flatter it comes, the further behind him."""
        far = 1.0 + (3.2 + 0.21 * (32.0 - loft)) / max(1.0, dist(pos, t))
        return (pos[0] + (t[0] - pos[0]) * far, pos[1] + (t[1] - pos[1]) * far)

    def seen(o):
        """Where a marker thinks his man is: he follows with a delay, the longer the cleverer the other moves."""
        t, v = o["position"], o["velocity"]
        late = max(0.0, min(9.0, 4.0 + 0.45 * (o.get("off_ball", 12) - player_state["positioning"])))
        return (t[0] - late * v[0], t[1] - late * v[1])

    def ahead_of(p, loft=0.0):
        """Where a team-mate will be when a pass to him arrives."""
        t, v = p["position"], p["velocity"]
        n = 8.0 + 0.37 * dist(pos, t) if loft else 3.5 + 0.55 * dist(pos, t)
        return (max(1.0, min(W - 1.0, t[0] + v[0] * n)), max(1.0, min(H - 1.0, t[1] + v[1] * n)))

    def set_for(kick, limit):
        """Take the pace off before a kick, half a second at most, unless a man is on top of him."""
        v, now = player_state["velocity"], game_state["tick"]
        if kicker == me_id or 10.0 * (v[0] * v[0] + v[1] * v[1]) ** 0.5 <= limit or near_opp(pos) < 1.8:
            MEM[13] = MEM[14] = -9
            return kick
        if now - MEM[14] > 2:
            MEM[13] = now
        MEM[14] = now
        return Hold() if now - MEM[13] < 5 else kick

    def top(p):
        """How fast this player can run, in metres per second."""
        return 5.5 + 0.225 * p["speed"]

    def keep_in(dx, dy, speed):
        """Run on with the ball, but not over the line with it: he takes the pace off in time and turns along it or back inside.

        The ball is ahead of him, and only his next touch can hold it up. How late he can brake he judges by his feel for the ball:
        a clumsy man thinks he can do it later.
        """
        v = [10.0 * x for x in player_state["velocity"]]
        way, brakes = [dx, dy], 7.2 - 0.16 * player_state["dribbling"]
        for k, size in enumerate((W, H)):
            side = -1.0 if pos[k] < size / 2.0 else 1.0
            out = v[k] * side
            room = min(size - x if side > 0.0 else x for x in (pos[k], bp[k])) - 0.25 - 0.3 * max(0.0, out)
            if way[k] * side > 0.0 and room < 9.0:
                # What he may still have towards the line if he is to stop, ball and all, before it.
                most = (2.0 * brakes * max(0.0, room)) ** 0.5
                if most < max(out, way[k] * side * speed * top(player_state)):
                    way[k] = side * most / (speed * top(player_state)) if most > 1.0 else -0.25 * side
        m = (way[0] * way[0] + way[1] * way[1]) ** 0.5
        if way == [dx, dy] or m < 0.05:
            return Move(dx=dx, dy=dy, speed=speed) if way == [dx, dy] else Hold()
        return Move(dx=way[0] / m, dy=way[1] / m, speed=max(0.05, speed * min(1.0, m)))

    def go(t, speed=1.0):
        dx, dy = t[0] - pos[0], t[1] - pos[1]
        m = (dx * dx + dy * dy) ** 0.5
        GOAL[0] = t
        if m < 0.7:
            return Hold()
        if speed <= 1.0:
            speed = min(speed, HASTE[0], LOOK[0])
            if tick - PLAYED[0] < 18 and attacking and m > 2.5:
                speed = max(speed, 0.45)       # he has just played it: he does not stand and admire his pass, he is on his way to where he can have it again
            speed *= (7.0 + (top(player_state) - 7.0) * speed * speed) / top(player_state)      # everybody jogs alike, only the sprint shows who is quick
        speed = max(0.15, min(speed, m / 4.0))
        return keep_in(dx / m, dy / m, speed) if player_state["has_ball"] and kicker is None else Move(dx=dx / m, dy=dy / m, speed=speed)

    def in_good_time(t, seconds):
        """How fast he has to go to be there when the ball is played, so many seconds after it went dead: he sets out at once and walks, or jogs when it is far."""
        if kicker is not None:
            seconds = max(2.0, seconds - (tick - DEAD[1]) / 10.0)      # who is late jogs, he does not sprint
        return max(0.0, dist(pos, t) - 0.7) / (seconds * 6.8)

    def stroll(t, seconds=5.0, most=1.0):
        """Walk or jog there in good time for a kick that is still some seconds away."""
        return go(t, max(0.15, min(most, in_good_time(t, seconds))))

    def run(t, speed=1.0):
        """Run there, but not shoulder to shoulder with a team-mate: both keep off each other."""
        x, y = t
        for q, p in mates:
            o = p["position"]
            m = dist(o, pos)
            if m < (7.0 if attacking else 5.5) and p["role"] != "GK":
                side_ = (pos[0] - o[0], pos[1] - o[1]) if m > 0.4 else (0.0, 1.0 if q < me_id else -1.0)
                push = 2.2 * ((7.0 if attacking else 5.5) - m) / max(0.4, m)
                x, y = x + side_[0] * push, y + side_[1] * push
        # He only hurries out of the way of somebody who is almost upon him.
        tight = [1 for q, p in mates if dist(p["position"], pos) < 3.0]
        return go((x, max(0.5, min(H - 0.5, y))), max(speed, 0.4) if tight and (x, y) != t else speed)

    def stays_put(m):
        """Is he near enough to his place to stand and watch? The further away the ball, the less a few metres matter. Once he has to go he
        goes all the way, and does not follow every step of the others."""
        idle = max(0.0, min(1.0, (dist(pos, bp) - 15.0) / 25.0))
        slack = 2.0 if kicker is not None else 1.3 + 3.0 * idle
        if WATCHES[0]:
            WATCHES[0] = m < slack
        else:
            WATCHES[0] = m < 0.3 + 0.3 * slack
        return WATCHES[0]

    def shift(t, urgent=False):
        """Take up a position: walk near it, jog when further away, sprint only when it matters."""
        m = dist(pos, t)
        GOAL[0] = t
        if urgent and m > 4.0:
            # the longer the way, the harder the run
            return run(t, min(1.0 if player_state["sprint_energy"] > 15 else 0.75, (0.5 + m / 40.0) * (0.75 + 0.3 * sense)))
        crowded = m < 4.0 and [1 for q, p in mates if q < me_id and dist(p["position"], pos) < 3.5]
        if stays_put(m) and not crowded:
            return Hold()
        # Far from the ball he walks, unless he is well out of place; near it he jogs.
        idle = kicker is not None or dist(pos, bp) > 25.0 and not (own_ball and line in ("CB", "FB", "WB", "DM") and (adv(t) - adv(pos)) * W > 4.0)      # the whole side goes up together
        if not attacking and kicker is None and line != "ST" and ba < 0.65 and m > 4.0:
            return run(t, min(0.55, 0.14 + 0.035 * m))       # the block shifts as one: he keeps up with it
        return run(t, 0.36 if crowded else min(JOG, 0.14 + (0.012 if idle else STRIDE) * m))

    def apart(t, gap=6.0):
        """The same place, but not on top of a team-mate: of two men the one further forward gives way."""
        for q, p in mates:
            o = p["position"]
            if q < me_id and p["role"] != "GK" and dist(o, t) < gap:
                dx, dy = t[0] - o[0], t[1] - o[1]
                m = (dx * dx + dy * dy) ** 0.5
                if m < 0.5:
                    dx, dy, m = d * 0.6, 0.8 if pos[1] >= o[1] else -0.8, 1.0
                t = (o[0] + dx / m * gap, max(1.5, min(H - 1.5, o[1] + dy / m * gap)))
        return t

    def xg(p):
        dx = abs(opp_x - p[0])
        r = (dx * dx + (p[1] - gy) ** 2) ** 0.5 + 0.1
        return 0.9 * 2.718 ** (-0.144 * r) * (dx / r) ** 1.3

    def star(p):
        """0 for an ordinary player, 1 for one of the best in what he does with the ball."""
        return max(0.0, min(1.0, (max(p["dribbling"], p["shooting"], p["passing"]) - 15.0) / 4.0))

    def value(p, who=None):
        a, w = adv(p), abs(p[1] - gy)
        chance_ = 0.75 * xg(p)
        if who is not None:
            # worth more at the feet of a finisher, less with a defender at his back
            chance_ *= (0.6 + who["shooting"] / 36.0) * (0.3 + 0.7 * min(1.0, near_opp(p) / 3.0))
        v = 0.008 + 0.12 * a * a * a + chance_
        if who is not None and a > 0.845 and w < 18.0:
            v += 0.07       # in their box anything can happen: a shot, a rebound, a corner, a foul
        if w > 12.0 and a > 0.62:
            v += T["wing"] * min(1.0, (a - 0.62) / 0.14)   # from here he can cross
            if w > 18.0 and a > 0.86:
                v -= (0.8 * T["wing"] + 0.045) * min(1.0, (a - 0.86) / 0.1)      # but next to the corner flag there is no angle left and no way out
        return v

    def outward(p):
        """Out of our own third: as long as the ball is there every mistake is a chance for them."""
        return OUT * max(-0.2, min(p, 0.38) - min(ba, 0.38))

    ba = adv(bp)
    was = MEM[0]
    own_ball = cid is not None and P[cid]["team"] == team
    if cid is not None:
        AIR[0], AIR[1] = tick, 0.0
    their_ball = cid is not None and not own_ball
    if own_ball:
        MEM[0] = True
    elif their_ball:
        MEM[0] = False
    if kicker is not None and kicker in P:
        MEM[0] = P[kicker]["team"] == team
    attacking = MEM[0] is True

    def told(q, key):
        """What the coach has told a team-mate."""
        n, all_ = int(q.split("_")[-1]), PLANS[MEM[18]]["players"]
        if "place" in all_[0]:
            return ([entry for entry in all_ if n < len(S) and entry["place"] == S[n][0]] or all_)[0][key]
        return all_[n if n < len(all_) else 0][key]

    def swapped(places):
        """The ball is lost, and they run home. Two whose ways cross swap places: the nearer man takes the nearer place, that is what
        defenders shout to each other. All see the same, so all come to the same. None: everybody goes to his own."""
        new, any_ = list(places), False
        for kinds in (("CB", "FB", "WB"), ("DM", "CM")):
            men = [n for n in range(1, len(places)) if places[n][0] in kinds and me_id[:7] + str(n) in P
                   and told(me_id[:7] + str(n), "man") < 0.5 and told(me_id[:7] + str(n), "target") is None]      # who has a man of his own stays with him
            where = sorted([(cy - d * H * places[n][1] * 0.67, n) for n in men])
            now = sorted([(P[me_id[:7] + str(n)]["position"][1], n) for n in men])
            own = sum([abs(P[me_id[:7] + str(n)]["position"][1] - t) for t, n in where])
            if own - sum([abs(where[k][0] - now[k][0]) for k in range(len(men))]) > 5.0:
                any_ = True
                for k in range(len(men)):
                    new[now[k][1]] = places[where[k][1]]
        return new if any_ else None
    if MEM[0] is not was:
        MEM[22] = tick
        MEM[16] = tick if kicker is None and was is not None else -9999
    since = tick - MEM[16]      # how long ago the ball changed sides in open play
    chase = not attacking and since < T["lost"]      # win it back at once
    # Can he be there before the other has the ball under control? Then he goes. The others get back, unless the coach wants them all to hunt.
    all_hunt = chase and T["lost"] > 25
    hunting_from = 25.0 if all_hunt else 13.0
    drop = not attacking and since < -T["lost"]      # everybody back first
    # A counter needs room: with most of them back behind the ball he plays as usual and keeps it.
    room = len([1 for o in opps if o["role"] != "GK" and adv(o["position"]) > ba]) < 7
    if attacking and since < abs(T["won"]) and (T["won"] < 0 or room):
        T = after_winning(T, line)
    now_plan = PLANS[MEM[18]]      # the coach may have changed the shape for this part of the match
    shape = now_plan.get("with", SLOTS_WITH) if attacking else now_plan.get("back", SLOTS_BACK)
    if attacking:
        SWAP["since"] = None
    else:
        if SWAP["since"] != MEM[16]:
            SWAP["since"], SWAP["shape"] = MEM[16], swapped(shape or S)
        shape = SWAP["shape"] or shape
    if shape and idx < len(shape):
        line, side = shape[idx]
        side = -side
    if cid is not None and cid != MEM[9]:
        # who had the ball before him, and how often it has gone back and forth between the same two
        MEM[11] = MEM[11] + 1 if cid == MEM[10] else 0
        MEM[9], MEM[10], MEM[12] = cid, MEM[9], game_state["tick"]
    # In a long match nobody attacks all the time: both teams have quiet spells, on the same clock.
    tempo = 10800.0 / max(1.0, game_state["tick"] + game_state["ticks_remaining"])
    quiet = tempo < 0.95 and game_state["tick"] % CYCLE > CYCLE * tempo ** 0.8 and 0.1 < ba < 0.78
    # near the box it is time to take risks
    near = max(0.0, min(1.0, (ba - 0.6) / 0.22))
    # Nobody passes across the back for ever: the longer the ball is theirs without a way through, the more they risk.
    # A side that likes to keep it waits longer.
    calmly = max(0.0, min(1.5, T["circulate"]))       # the coach wants short passes, or a slow game
    stale = max(0.0, min(1.0, (tick - MEM[22] - 60.0 - 140.0 * T["keep"] - 90.0 * calmly) / 200.0)) if attacking and ba < 0.8 and not quiet else 0.0
    lead = 0
    for name, goals in game_state["score"].items():
        lead += goals if name == team else -goals
    # Near the end: behind they want it forward, ahead they keep it.
    hurry = 5.0 * max(0.0, tick / max(1.0, tick + game_state["ticks_remaining"]) - 0.8) * max(-1.0, min(1.0, -lead))
    # With nearly all of them behind the ball there is nothing to hurry for: keep it, look for the gap. With a few of
    # them caught in front of it every second counts.
    block = max(0.0, min(1.0, (len([1 for o in opos if adv(o) > min(ba, 0.72)]) - 5.0) / 3.0)) * (1.0 - 0.5 * stale) if attacking else 0.0
    # Just after a throw-in all of them are awake, on this side and goal side of it. The way out of there is back and across.
    if game_state.get("restart") is not None and game_state["restart"]["type"] == "throw_in":
        THROWN[0] = tick
    if kicker is not None:
        if tick - DEAD[0] > 5:
            DEAD[1] = tick
        DEAD[0] = tick
    packed = max(0.0, min(1.0, (110 - tick + THROWN[0]) / 50.0)) * block * min(1.0, ba / 0.35) * max(0.0, min(1.5, 1.8 - T["direct"])) if attacking and THROWN[0] >= 0 else 0.0
    block *= max(0.3, min(1.0, (ba - 0.12) / 0.28))      # near our own goal everybody is always in front of the ball: that is no wall, it is room behind them
    # We have just won it. If they are caught in front of the ball, or their last line is torn, we go at once: it closes again within seconds.
    # But when nearly all of them are behind the ball there is nothing to win by hurrying. The next one of them is already coming, our own
    # men still stand as they defended: first he gives it to somebody who is free and sees the pitch, beside or behind him, and the others
    # get time to spread out. (In real matches the ball gains 13 m in 4 s against six or fewer, and goes back 2 m against nine or ten.)
    secure = 0.0
    if attacking and kicker is None and 0 <= since < 80 and T["won"] <= 0 and ba < 0.75:
        four_ = sorted([adv(o) for o in opos], reverse=True)[1:4]
        goalside = len([1 for o in opos if adv(o) > ba])       # with their keeper, unless he is far out
        torn = len(four_) > 2 and (max([adv(o) for o in opos]) - four_[2]) * W > 14.0
        secure = max(0.0, min(1.0, (goalside - 7.0) / 2.0)) * min(1.0, (80 - since) / 30.0) * (0.3 if torn else 1.0) * (1.0 - 0.5 * max(0.0, min(1.0, T["direct"] - 0.5)))
    # Later on it is the same question: who comes with me? Alone in front of a side that stands ready nobody gets through. He keeps the
    # ball moving until his men are up with it. (In real matches five of ten are in front of the ball when it is 40 m from the goal, and
    # it comes forward at 1.8 m a second.)
    thin = 0.0
    if attacking and kicker is None and own_ball and 0.12 < ba < 0.8 and T["won"] <= 0 and not quiet:
        ready_ = len([1 for o in opos if adv(o) > ba]) - 6.0
        with_me = len([1 for q, p in mates if p["role"] != "GK" and q != cid and adv(p["position"]) > ba - 0.02])
        thin = WAITS * max(0.0, min(1.0, ready_ / 3.0)) * max(0.08, min(1.0, (7.0 - with_me) / 3.0)) * (1.0 - 0.6 * stale) * max(0.2, min(1.0, 1.3 - 0.6 * T["direct"]))
    # Against a side that stands ready the patient ones let the ball run from side to side and back again until a gap opens; the others try
    # it at once. Both wait for nobody when the way is open (issue #456).
    circle = 0.0
    if calmly and attacking and kicker is None and 0.12 < ba and T["won"] <= 0 and not quiet:
        circle = calmly * max(0.0, min(1.0, (len([1 for o in opos if adv(o) > ba]) - 5.0) / 3.0)) * (1.0 - 0.8 * near) * (1.0 - 0.7 * stale)
    # The ball near their box is worth something because it leads to something. They look for the gap for a while, longer if the
    # coach likes the ball; then somebody has to try it.
    if not attacking or ba < 0.6:
        SIEGE[0] = None
    elif ba > 0.7 and SIEGE[0] is None:
        SIEGE[0] = tick
    ripe = near * max(0.0, min(1.0, (tick - SIEGE[0] - 15.0) / (30.0 + 45.0 * T["keep"]))) if SIEGE[0] is not None else 0.0
    hold = T["hold"] * (1.0 - 0.45 * ripe) * (1.0 + 0.8 * near * (1.0 - ripe)) * (1.0 - 0.5 * stale * (1.0 - 0.8 * near)) * (1.0 + (0.9 - 0.4 * near * (abs(pos[1] - gy) > 13.0)) * block)
    hold *= 1.0 - 0.25 * hurry
    if quiet:
        MEM[2] = max(MEM[2], game_state["tick"] + 5 + 7 * idx % 40)   # not all runs start at once afterwards
    # Most of a match is walking and jogging. Away from the ball nobody sprints, unless the way to a goal is open.
    HASTE[0] = 1.0
    if kicker is None and idx and not player_state["has_ball"] and 0.13 < ba < 0.87 and not (chase and dist(pos, bp) < hunting_from):
        far_ = dist(pos, bp)
        if far_ > 6.0 and len([1 for o in opos if adv(o) > ba] if attacking else [1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba]) > 4:
            # a side that presses runs more
            HASTE[0] = (0.85 if far_ < 12.0 else 0.55 if far_ < 30.0 else 0.38) + (0.0 if attacking else 0.4 * (T["press"] - 0.5) + 0.08 * (T["hunters"] - 2))
    LOOK[0] = 1.0
    if kicker is None and idx and not player_state["has_ball"]:
        far_ = dist(pos, bp)
        nearer = len([1 for q, p in mates if p["role"] != "GK" and dist(p["position"], bp) < far_])
        rear_ = len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba])
        coming = -10.0 * (P[cid]["velocity"][0] if cid is not None else bv[0]) * d
        danger = not attacking and (ba < 0.17 or rear_ < 4)
        starts_ = not attacking and [1 for o in opps if o["role"] != "GK" and o["player_id"] != cid and -o["velocity"][0] * d > 0.35 and dist(o["position"], pos) < 7.0]
        eager = 2.0 * (T["press"] - 0.5) + 0.4 * (T["hunters"] - 2) + (0.0 if attacking else 1.2 if HUNT["since"] < tick < HUNT["until"] else -0.4 if tick - HUNT["waits"] < 3 else 0.0)
        if 0 <= since < 80 and not danger:
            # The ball has changed sides. In a real match one in three comes back within three seconds, so the two nearest act and the
            # others stop, look, and turn round at a walk; only then they run. How long they look is what the coach decides: who has been told
            # to counter or to regroup is on his way at once, who hunts goes if he is near, who keeps the ball takes his time.
            if attacking:
                slow_ = 0.25 if T["won"] > 0 and room else 2.2 if secure > 0.4 else 1.6 if T["won"] < 0 else 0.3 if len([1 for o in opos if adv(o) > ba]) < 5 else 0.5 if line in ("ST", "WG", "AM") else 1.0
            else:
                slow_ = 0.0 if T["lost"] < 0 else 1.0
            if slow_ and not (coming > 5.0 and rear_ < 7 and not attacking) and (attacking and not (secure > 0.4 and nearer < 4 and far_ < 20.0) or not attacking and nearer > 1 and not (all_hunt and far_ < hunting_from) or not attacking and far_ > 13.0 and not all_hunt):
                pause = slow_ * (7.0 + 0.3 * min(30.0, far_)) * (1.3 - 0.025 * player_state.get("anticipation", player_state["skill"]))
                slowly = 0.2 if attacking and T["won"] < 0 else 0.26 - 0.12 * secure      # nobody runs on before the ball is safe: if it is lost again he would be on the wrong side
                LOOK[0] = max(slowly, min(1.0, slowly + (since - pause) / ((105.0 if secure > 0.4 else 60.0) * slow_)))
                if attacking and far_ > 10.0 and slow_ > 0.4:
                    LOOK[0] = min(LOOK[0], (1.9 + 0.7 * min(6.0, max(0.0, -coming)) + 0.08 * max(0.0, (ba - adv(pos)) * W)) / 7.0)
        if not attacking and not danger and not all_hunt and not starts_ and nearer > 1 and tick - THROWN[0] > 50 and not (line in ("DM", "CM", "WM", "WG", "AM") and adv(pos) > ba - 0.035 and ba < 0.62):
            # He goes as fast as the attack goes: at a walk while they play it about, at a run when it comes at us. How far he is on the wrong
            # side of the ball makes him hurry too (a midfielder runs anyway until he is behind it), and so does the coach who wants them all back first.
            # And the ball that goes to the other side takes them with it: the further he is from his place in the block, the quicker.
            astray_ = max(0.0, min(8.0, abs(PLACE[1] - pos[1]) - 2.5)) if tick - PLACE[2] < 4 and line != "ST" and ba < 0.65 else 0.0
            LOOK[0] = min(LOOK[0], (2.0 + 0.45 * astray_ + 0.7 * min(6.5, max(0.0, coming)) + 0.1 * max(0.0, (adv(pos) - ba) * W) + 0.5 * eager + (1.2 if drop else 0.0)) / 7.0)
        if not attacking and cid is not None and not own_ball and far_ < 13.0 and not danger and tick - THROWN[0] > 50 and not all_hunt and (nearer or ba > 0.24):
            # The ball is at his feet and I am near. The next man closes him down, evenly and not at full pace: 2 m a second from far away, one
            # near him, and if he comes by himself he need not run at all. So he can stop and turn with him. The others cover at a walk, half
            # turned. All of them go when he has pushed the ball away from himself, or when a man next to them starts.
            cp, (ux, uy) = P[cid]["position"], (10.0 * P[cid]["velocity"][0], 10.0 * P[cid]["velocity"][1])
            m = dist(pos, cp) + 0.1
            pushed = dist(cp, bp) > 1.0
            if not pushed and not starts_:
                if nearer:
                    steps = 0.9 + 0.45 * (ux * ux + uy * uy) ** 0.5 + 0.08 * far_ + eager
                else:
                    to_me = (ux * (pos[0] - cp[0]) + uy * (pos[1] - cp[1])) / m
                    aside = abs(ux * (pos[1] - cp[1]) - uy * (pos[0] - cp[0])) / m
                    closes = (0.3 if m < 2.0 else 1.1 if m < 3.8 else 1.9 if m < 7.0 else 2.4) + eager + (0.8 if ux * d > 1.0 else 0.0) + (1.0 if 0 <= since < 50 and T["lost"] >= 0 else 0.0)      # he turns his back, or has only just won it: up to him
                    steps = 0.4 + ((closes - to_me) ** 2 + (0.85 * aside) ** 2) ** 0.5
                LOOK[0] = min(LOOK[0], max(0.22, min(1.0, steps / 7.0)))
        goes_to = ball["path"][-1] if cid is None and ball.get("path") else bp
        if not attacking and not danger and not all_hunt and not starts_ and far_ < 13.0 and dist(pos, goes_to) > far_ + 5.0:
            # It has been played past me, to somebody else's man: I turn round and see where I am needed, I do not run after it.
            LOOK[0] = min(LOOK[0], (2.4 + 0.1 * max(0.0, (adv(pos) - adv(goes_to)) * W) + 0.5 * eager) / 7.0)
    # second-last opponent, for offside
    depth = sorted([adv(o) for o in opos], reverse=True)
    off = max(0.5, ba, depth[1] if len(depth) > 1 else 0.9)

    if cid is not None:
        MEM[15] = own_ball and adv(pos) > off + 0.012      # when it is close he does not know

    # ---------- passing ----------
    def lane(a, b):
        L = dist(a, b) + 0.01
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        worst = 9.0
        for o in opos:
            ox, oy = o[0] - a[0], o[1] - a[1]
            s = ox * ux + oy * uy
            if s < 1.0 or s > L + 1.5:
                continue
            worst = min(worst, abs(ox * uy - oy * ux) - 0.2 * s)
        return worst

    def way_open(a, b):
        """How much room a pass along the grass has, in metres, by where they will be when it comes past them."""
        L = dist(a, b) + 0.01
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        worst = 9.0
        for o in opps:
            (ox, oy), v = o["position"], o["velocity"]
            ox, oy = ox - a[0], oy - a[1]
            late = 10.0 * max(0.0, min(1.0, (ox * ux + oy * uy) / 13.0))
            ox, oy = ox + late * v[0], oy + late * v[1]
            s = ox * ux + oy * uy
            if o["role"] != "GK" and 0.5 < s < L + 1.0:
                worst = min(worst, abs(ox * uy - oy * ux) - 0.12 * s)
        return worst

    def chance(z):
        return 1.0 / (1.0 + 2.718 ** (-z))

    # ---------- chance ----------
    # Nobody always finds the best option. What the ball carrier misjudges stays the same for about
    # a second, so he does not change his mind every tick. Better decisions: smaller errors;
    # little composure: larger ones under pressure.
    if player_state["has_ball"]:
        if tick > MOMENT[0] + 1 or tick >= MOMENT[1]:
            MOMENT[1] = tick + 12
            MOMENT[2] = int(pos[0] * 9973) + int(pos[1] * 7919) * 1013 + tick * 31 + idx
        MOMENT[0] = tick

    def luck_of(n):
        """0 to 1, the same for everybody who asks about the same moment `n`."""
        return scatter(n * 7919 + 17)

    def dice(k):
        """0 to 1, the same for the same question `k` during one moment."""
        return scatter(MOMENT[2] + 1 + k * 2654435761)

    def scatter(n):
        """A number from 0 to 1 that nobody can guess from `n`."""
        n = n % 4294967296
        n = (n ^ (n >> 15)) * 2246822519 % 4294967296
        n = (n ^ (n >> 13)) * 3266489917 % 4294967296
        return (n ^ (n >> 16)) / 4294967296.0

    press_me = near_opp(pos) if player_state["has_ball"] else 9.0
    decisions = player_state.get("decisions", player_state["skill"])
    composure = player_state.get("composure", (player_state["skill"] + player_state["discipline"]) / 2.0)
    vision = player_state.get("vision", player_state["passing"])
    flair = player_state.get("flair", player_state["dribbling"])
    rush = 1.4 * max(0.0, 1.0 - press_me / 5.0) * max(0.0, 1.5 - composure / 13.0)       # with a man near only a calm player still sees it as it is

    def slip(k):
        """Error in the judgement of option `k`: mostly small, now and then large."""
        x = 2.0 * dice(k) - 1.0
        return spread * x * (1.0 + 2.0 * x ** 4)

    spread = 0.0012 * (0.25 + 5.0 * hold) * max(1.5, 34.0 - 1.7 * decisions) * (1.0 + max(0.0, rush)) * (1.3 if player_state["sprint_energy"] < 25 else 1.0)

    # ---------- danger in front of our own goal ----------
    crowd = min(1.0, 0.6 * len([o for o in opos if adv(o) < 0.19 and abs(o[1] - gy) < 21])) if ba < 0.3 and player_state["has_ball"] else 0.0

    def peril(p):
        """What it costs, in goals, to lose the ball here with opponents in our box."""
        return crowd * 0.9 * 2.718 ** (-0.13 * dist(p, (own_x, gy))) if crowd > 0 and adv(p) < 0.3 else 0.0

    # with opponents in our box and one of them near, keeping the ball counts for little
    alarm = crowd * max(0.0, min(1.0, (0.24 - adv(pos)) / 0.08)) * max(0.0, min(1.0, (10.0 - press_me) / 6.0))
    hold *= 1.0 - 0.8 * alarm
    fear, drive, wing = PASSER[line]
    fear, wing = fear * T["fear"], wing + T["toward"]
    daring = min(2.0, T["fear"] ** -0.6)       # told to risk something, he looks for the pass that opens them up

    def cost(p):
        """What it costs to lose the ball at `p`."""
        return (0.010 + 0.09 * (1.0 - adv(p)) ** 2) * (0.6 + T["keep"] * (1.0 - 0.2 * near)) * fear

    def comes(p):
        """0 to 1: does the nearest of them come at `p`, or does he only stand there? A man who waits is no reason to hurry."""
        o = min([z for z in opps if z["role"] != "GK"] or opps, key=lambda z: dist(z["position"], p))
        m = dist(o["position"], p) + 0.1
        return max(0.0, min(1.0, 10.0 * ((p[0] - o["position"][0]) * o["velocity"][0] + (p[1] - o["position"][1]) * o["velocity"][1]) / m / 3.0))

    def foot_at():
        """Where he plays the ball from: it is in front of him, not under him."""
        return bp if cid == me_id and dist(bp, pos) < 2.0 else pos

    def smothered(t):
        """0 to 1: a man standing right in front of a kick towards `t` blocks it."""
        f = foot_at()
        L, worst = dist(f, t) + 0.01, 0.0
        for o in opos:
            r = dist(f, o) + 0.01
            if r < 4.0 and (o[0] - f[0]) * (t[0] - f[0]) + (o[1] - f[1]) * (t[1] - f[1]) > 0.75 * r * L:
                worst = max(worst, 1.0 - r / 4.0)
        return worst

    def in_the_air(t):
        """How often a high ball to `t` in front of their goal finds one of us: who can be there when it comes down, and against how many?

        It hangs in the air for more than a second. With nobody of ours within a stride or two it is theirs, however good it looks.
        """
        late = 6.0 + 0.3 * dist(pos, t)       # ticks until it is there
        ours_, best_, first_ = 0.0, 10.0, 9.0
        for q, p in mates:
            if p["role"] == "GK":
                continue
            (x, y), v = p["position"], p["velocity"]
            m = max(0.0, dist((x + late * v[0], y + late * v[1]), t) - 1.5)        # he adjusts his run a little
            first_ = min(first_, m)
            if m < 3.5:
                ours_ += 1.0 - m / 3.5
                best_ = max(best_, p.get("heading", 10) - 1.5 * m)
        them_ = [dist((o["position"][0] + late * o["velocity"][0], o["position"][1] + late * o["velocity"][1]), t) for o in opps if o["role"] != "GK"] or [9.0]
        ahead_ = max(-2.0, min(2.0, max(0.0, min(them_) - 1.0) - first_))       # who is there first
        return max(0.03, min(0.55, 0.08 + 0.15 * min(2.0, ours_) + 0.06 * ahead_ - 0.02 * max(0.0, len([1 for m in them_ if m < 3.0]) - ours_) + 0.015 * (best_ - 10.0)))

    calm = max(0.0, min(1.0, (0.65 - ba) / 0.25))      # the build-up from the back ends once the ball is well in their half

    def laid_off(p, who, others):
        """What a ball to `who` at `p` is worth because he can lay it off: one of ours comes behind him with the goal in front of him, or it is me."""
        if adv(p) < 0.74 or abs(p[1] - gy) > 15.0:
            return 0.0
        best = 0.0
        for q, t, room_ in others:
            if q != who["player_id"] and 3.0 < dist(p, t) < 13.0 and adv(t) < adv(p) + 0.02:
                best = max(best, xg(t) * min(1.0, room_ / 3.5))
        return LAY_OFF * best * (0.5 + who["passing"] / 28.0)

    # How much he likes to play with one other man, give it and get it back, and to go through a third one. Short passes and a quick game
    # are made for it; who wants it forward early has no use for either (issue #458).
    duet = max(0.0, 1.5 - T["direct"]) * (26.0 / T["look"]) ** 0.5 * (0.35 + 0.05 * player_state.get("teamwork", 13))
    trio = max(0.1, 1.6 - 1.2 * T["direct"]) * (0.35 + 0.05 * player_state.get("teamwork", 13))

    def round_him(wall):
        """I give it to a team-mate at `wall` and run past the man in front of me: (what that gains, where I want it back, who he is). None: there is
        nobody to run past, no room behind him, or the other could not play it there."""
        if line == "CB" or not 0.4 < adv(pos) < 0.93 or not 4.5 < dist(pos, wall) < 19.0 or adv(wall) < adv(pos) - 0.06:
            return None
        front = [(dist(o["position"], pos), n) for n, o in enumerate(opps) if o["role"] != "GK" and 0.5 < (o["position"][0] - pos[0]) * d < 7.5 and abs(o["position"][1] - pos[1]) < 5.0]
        if not front:
            return None
        him = opps[min(front)[1]]
        t, best = him["position"], None
        for k in (1.0, -1.0):
            spot = at(min(0.95, adv(t) + 0.055, max(off, ba) + (0.03 if ba > 0.7 else -0.004)), t[1] + 3.0 * k)
            room = min([dist(spot, (o["position"][0] + 8.0 * o["velocity"][0], o["position"][1] + 8.0 * o["velocity"][1])) for o in opps if o is not him and o["role"] != "GK"] or [9.0])
            if adv(spot) < adv(t) + 0.015 or room < 3.0 or not 4.0 < dist(spot, wall) < 20.0 or way_open(wall, spot) < 0.3:
                continue
            gain = (value(spot) - value(pos) + 0.012) * min(1.0, room / 6.0) - 0.0004 * dist(spot, pos)
            if best is None or gain > best[0]:
                best = (gain, spot, him["player_id"])
        return best if best is not None and best[0] > 0.0 else None

    def through_him(t, him):
        """What a ball to a marked team-mate at `t` is worth because of a third man: one of us behind him sees the goal, and beside him there is room to run into."""
        best = 0.0
        for q, p in mates:
            o = p["position"]
            if q != him and p["role"] != "GK" and -0.17 < adv(o) - adv(t) < 0.0 and 5.0 < dist(o, t) < 17.0 and S[int(q.split("_")[-1])][0] != "CB" and told(q, "forward") > -0.05:
                spot = at(min(0.95, adv(t) + 0.06), t[1] + (8.0 if o[1] > t[1] else -8.0))
                best = max(best, (value(spot) - value(t) + 0.01) * min(1.0, near_opp(spot) / 6.0))
        return best

    def comes_round():
        """A team-mate comes from behind at full speed to go past me, outside or inside: (he, which side of me, in how many seconds he is level). Who reads the
        game and plays for the others sees him coming, another only when he is past. None: nobody does."""
        if not player_state["has_ball"] or kicker is not None or not 0.42 < ba < 0.9 or abs(pos[1] - cy) < 8.0 \
                or scatter(MEM[12] * 7919 + idx * 104729 + 11) > 0.025 * (player_state.get("teamwork", 13) + vision) + 0.05:
            return None
        best = None
        for q, p in mates:
            t, v = p["position"], p["velocity"]
            level = (pos[0] - t[0]) * d / max(4.0, 10.0 * v[0] * d)
            if v[0] * d > 0.4 and p["role"] != "GK" and -0.6 < level < 1.9 and 2.5 < abs(t[1] - pos[1]) < 17.0 and (best is None or level < best[2]):
                best = (q, 1.0 if t[1] > pos[1] else -1.0, level)
        return best

    meant = {}      # who of ours is running for the ball he is to get from me, as far as I have understood it: {id: how much I want to play him}

    def options():
        """Every pass he sees, best first: (score as he judges it, true score, target, length, loft, chance, power, opponents taken out, for whom)."""
        found = []
        press = min(8.0, press_me)
        calm_ = 1.0 - 0.6 * near
        # Who sees more sees it clearer as well. Else every further pass he sees is only one more chance to be wrong in its favour.
        blur = max(0.5, 1.0 + 0.06 * (13.0 - vision))
        giver = MEM[10] if player_state["has_ball"] else MEM[9]        # who has just played it to me
        ahead_ = [adv(o["position"]) for o in opps if o["role"] != "GK"]
        rivals = [(o["position"], o["velocity"], 0.9 * top(o)) for o in opps if o["role"] != "GK"]
        goalie = [o["position"] for o in opps if o["role"] == "GK"]
        goalie = goalie[0] if goalie else None
        round_me = comes_round()
        at_my_back = [1 for o in opps if o["role"] != "GK" and dist(o["position"], pos) < 4.5 and adv(o["position"]) > adv(pos) - 0.01]
        # Who will be in front of the goal, facing it, when somebody lays the ball off? The man who plays it runs on as well.
        behind_ = []
        if ba > 0.6 and dice(934) < 0.1 + 0.05 * vision:
            for q, t in [(q, (p["position"][0] + 14.0 * p["velocity"][0], p["position"][1] + 14.0 * p["velocity"][1])) for q, p in mates if p["role"] != "GK"] + [(me_id, (pos[0] + 0.8 * d * 7.0, pos[1] + max(-3.0, min(3.0, 0.3 * (gy - pos[1])))))]:
                if xg(t) > 0.03 and adv(t) < 0.97:
                    behind_.append((q, t, min([dist((o["position"][0] + 8.0 * o["velocity"][0], o["position"][1] + 8.0 * o["velocity"][1]), t) for o in opps if o["role"] != "GK"] or [9.0])))
        for q, p in mates:
            t = p["position"]
            L = dist(pos, t)
            a = adv(t)
            if L > 55.0 or a > off + T["slack"] and a > ba:
                continue
            key = int(q.split("_")[-1]) * 10
            if L > 12.0 and a > ba - 0.05 and q != giver and dice(key + 310) > 0.068 * vision - 0.12:
                continue        # he has not looked up: the man further forward stays unseen
            v = p["velocity"]
            spots = [(0, 0)]
            if p["role"] != "GK" and L < 40.0 and a > 0.2:
                spots += [x for k, x in enumerate(SPACES) if dice(key + k + 400) < 0.07 * (vision - 3.0)]
                if T["through"] > 0.02 and a > off - 0.15 and dice(key + 420) < 0.075 * vision:
                    spots += [(9, 0), (17, 0)]
            for k, x in enumerate(spots):
                loft, power = None, None
                if k == 0:
                    if L < 4.0 or L > 28.0 and dice(key + 300) > 0.075 * vision - 0.35:
                        continue
                    # to him: into his stride, he is there when it arrives
                    n = 7.0 + 0.36 * L
                    lead, D = (t[0] + v[0] * n, t[1] + v[1] * n), L
                    lead = (own_x + d * W * max(0.01, min(0.97, adv(lead))), max(1.0, min(H - 1.0, lead[1])))
                else:
                    # into free space next to him
                    lead = (t[0] + d * x[0], t[1] + x[1])
                    D = dist(pos, lead)
                    if D < 7.0 or D > 42.0 or adv(lead) > 0.94 or lead[1] < 2.0 or lead[1] > H - 2.0:
                        continue
                # Who is there first? Seconds of the receiver, their nearest man, their keeper and the ball.
                his = 0.3 + dist((t[0] + v[0] * 4, t[1] + v[1] * 4), lead) / (0.9 * top(p))
                theirs = min([0.4 + dist((o[0] + ov[0] * 4, o[1] + ov[1] * 4), lead) / pace_ for o, ov, pace_ in rivals] or [9.0])
                if k and theirs < his:
                    continue
                keeper = 0.4 + dist(goalie, lead) / 5.0 if goalie else 9.0
                m = way_open(foot_at(), lead)
                shut = min(0.0, (m - 1.5) / 2.0)       # somebody will be in the way
                r = min(12.0, near_opp(lead))
                fly, high = 0.2 + 0.12 * D if k else 0.4 + 0.045 * D, 0.9 + 0.035 * D

                def race(flight):
                    """Seconds ahead of their nearest man and of their keeper, seconds behind the ball."""
                    first = max(his, flight)
                    return max(-1.0, min(2.0, theirs - first)), max(-1.0, min(2.0, keeper - first)), max(0.0, his - flight)

                # Fitted to 6800 simulated passes: is a team-mate the next to touch it? A little less for
                # long passes and marked men, who often lose it at once.
                behind = 0.6 if adv(lead) > off else 0.0
                lead_, gap, late = race(fly)
                if k:
                    # over a short way he plays it to his feet, unless the space is clearly his; next to the line it soon runs out
                    prob, power = chance(-1.8 - 0.5 * max(0.0, 1.0 - D / 18.0) - 0.15 * max(0.0, 5.0 - min(lead[1], H - lead[1])) + 0.3 + 0.03 * m + 1.0 * shut + 0.07 * D + 1.7 * lead_ + 0.7 * gap - 1.1 * late - behind), 3.4 + 0.18 * D
                else:
                    prob = chance(0.0 + 0.04 * player_state["passing"] + 0.6 + 0.05 * m + 1.5 * shut + 0.1 * press + 0.66 * lead_ + 0.26 * gap - 2.0 * late
                                  - behind - 0.05 * n * (v[0] * v[0] + v[1] * v[1]) ** 0.5 + (1.0 - 0.6 * near) * (0.06 * (r - 6.0) - 0.025 * (D - 12.0)))
                prob *= 1.0 - 0.5 * smothered(lead)        # it does not get past a man who stands right in front of him
                if D > 14.0:
                    # Over them. It hangs in the air: who has a man beside him seldom gets it.
                    lead_, gap, late = race(high)
                    pl = chance(-2.1 + 0.05 * m + 0.01 * D + 0.12 * lead_ + 0.32 * gap - 2.0 * late - behind + 0.12 * (min(r, 11.0) - 5.0))
                    if adv(lead) > 0.84 and abs(lead[1] - gy) < 11:
                        pl = min(pl, in_the_air(lead))
                    pl *= 1.0 - 0.7 * smothered(lead)
                    if pl > prob:
                        prob, loft, power = pl, 28.0, None
                if p["role"] == "GK":
                    prob *= 0.93 if ba > 0.3 else 0.98
                a1 = adv(lead)
                out = len([1 for o in ahead_ if ba < o < a1])
                gain = value(lead, p) + (T["direct"] + 0.8 * stale + hurry) * 0.05 * max(0.0, a1 - ba) + T["out"] * (1.3 + 1.5 * stale) * drive * daring * out * (0.7 + 0.6 * near)
                gain += outward(a1) + (laid_off(lead, p, behind_) if behind_ else 0.0)
                if not k and player_state["has_ball"] and kicker is None and ready and L < 24.0:
                    wall_ = round_him(lead)
                    if wall_ is not None and dice(key + 450) < 0.07 * vision - 0.15:
                        gain += 0.9 * duet * min(0.03, wall_[0])      # he sees the next pass as well: round the man in front of him
                    if a1 > ba + 0.04 and r < 5.0 and 0.45 < a1 < 0.9 and dice(key + 451) < 0.07 * vision - 0.15:
                        gain += 0.5 * trio * min(0.03, through_him(lead, q))
                if a1 > off and a1 > ba + 0.05:
                    gain += T["through"]      # behind their last defender
                if a1 > 0.84 and abs(lead[1] - gy) < 13 and abs(pos[1] - gy) > 13:
                    gain += 0.06 * (min(2.5, T["serve"]) - 1.0) + (0.07 * T["early"] if ba < 0.86 else 0.0)      # a cross by another name
                if p["role"] == "GK" and ba < 0.25 and press_me < 7.0:
                    gain += 0.007 * min(1.0, r / 12.0) * (1.0 - T["direct"] * 0.5)       # he is pressed, and behind him somebody is free who sees the whole pitch
                if quiet:
                    gain = 0.02 - 0.3 * max(0.0, a1 - 0.6)     # keep it, away from their box
                # a ball that misses its man near the line mostly goes out, and everybody is back in place
                loss = cost(lead) * (1.0 - 0.5 * max(0.0, 1.0 - min(lead[1], H - lead[1]) / 10.0)) + max(peril(lead), peril(pos) * 0.5) + 0.25 * crowd * max(0.0, 0.5 - a1)
                u = prob * (gain * (1.0 - (0.75 - 0.3 * near) * block) + 0.05 * (T["direct"] - 0.5) * block * max(0.0, a1 - ba) + hold * (1.0 + 0.4 * (a1 - ba)) * (1.0 - 0.2 * max(0.0, 1.0 - r / 4.0))) - (1.0 - prob) * loss * (1.0 + 0.5 * block) - 0.3 * peril(lead) * max(0.0, 1.0 - r / 8.0)
                u += 0.004 * (3.2 * T["left"] * (cy - lead[1]) * d + (wing + (5.0 * T["cross"] if ba > 0.5 else 0.0)) * abs(lead[1] - cy)) / H
                # Unpressed he does not go back without need, and a set defence is moved from side to side, not to and fro.
                u += prob * block * (0.008 * min(1.0, abs(lead[1] - pos[1]) / 30.0) * (1.0 + min(1.5, max(0.0, r - 5.0) / 3.0)) - 0.02 * max(0.0, ba - a1 - 0.03) * min(1.0, press_me / 6.0) * (1.0 - packed) * (1.0 - secure))
                if secure and not (v[0] * d > 0.4 and r > 4.0):       # unless one of ours is on his way into open ground
                    u += prob * secure * (0.022 * min(1.0, r / 8.0) * (a1 < ba + 0.02) - 0.16 * max(0.0, a1 - ba - 0.02))
                if thin and not (v[0] * d > 0.4 and r > 4.0):
                    u += prob * thin * (0.012 * min(1.0, r / 8.0) * (a1 < ba + 0.02) - 0.14 * max(0.0, a1 - ba - 0.02))
                if circle and not (v[0] * d > 0.4 and r > 5.0):
                    u += prob * circle * (0.03 * min(1.0, r / 8.0) * (a1 < ba + 0.03) - 0.25 * max(0.0, a1 - ba - 0.02) * (1.0 - max(0.0, min(1.0, (r - 7.0) / 6.0))))
                if packed:
                    # he gets it with his back to their goal and has to turn first, while behind him somebody sees the whole pitch
                    u += prob * packed * ((0.016 * min(1.0, max(0.0, ba - a1) * 12.0) + 0.01 * min(1.0, abs(lead[1] - pos[1]) / 20.0)) * min(1.0, r / 8.0) - 0.04 * min(1.0, max(0.0, a1 - ba) * 10.0))
                if q == giver and a1 < ba + 0.06:
                    u -= BACK * min(4, MEM[11])      # not to and fro between two men who gain nothing by it
                elif (round_me is None or q != round_me[0]) and v[0] * d > 0.35 and a1 > ba - 0.02 and (q == giver and a1 > ba or L < 20.0 and a < ba + 0.06 and at_my_back) and (cid is None or tick - MEM[12] < 15):
                    # He gave it to me and runs on, or he comes past me at full speed while I have a man at my back. Who reads the game and plays
                    # for the others knows what that is for; another sees it too late.
                    if dice(key + 460) < 0.025 * (player_state.get("teamwork", 13) + player_state.get("anticipation", player_state["skill"])) + 0.05:
                        meant[q] = 0.028 if q == giver else 0.018
                        u += meant[q] * prob
                elif round_me is not None and q == round_me[0]:
                    if round_me[2] > 0.15:
                        u -= 0.035 * prob * min(1.0, press_me / 2.5)      # not yet: played now he gets it in front of them. He waits until the other goes past him
                    elif a1 > ba and min([dist(o["position"], lead) for o in opps if o["role"] != "GK" and adv(o["position"]) > ba - 0.01] or [9.0]) > 3.0:
                        meant[q] = 0.03       # my man has looked at me, and he is free behind him
                        u += meant[q] * prob
                place = int(q.split("_")[-1])
                if a < 0.42 and S[place][0] in ("FB", "WB"):
                    u += 0.016 * prob      # out of the own third the way leads over the full-backs: 4 of 10 real passes there go to the wing
                u += (SEEK[S[place][0]] + 0.012 * HUB.get(place, 0.0)) * calm * prob
                if a > ba + 0.02 and (v[0] * (pos[0] - t[0]) + v[1] * (pos[1] - t[1])) / (L + 0.1) > 0.28 and T["direct"] < 1.0:
                    u += 0.012 * prob * calm_      # he comes towards the ball and wants it at his feet
                if place in T["to"]:
                    u += 0.02 * T["to"][place] * prob      # the man he has been told to look for
                if a > 0.4:
                    # look for the man who makes the difference; the forwards get the ball anyway
                    u += STARS * (0.4 if p["role"] == "FWD" else 1.5) * star(p) * prob
                found.append((u + blur * (slip(key) + 0.4 * (slip(key + k) if k else 0.0)), u, lead if k else ahead_of(p, loft), D, loft, prob, power, out, q))
        return sorted(found, key=lambda x: -x[0])

    def play(o):
        wall_ = round_him(o[2]) if T["forward"] > -0.05 else None
        if wall_ is not None and dice(940) < duet * (0.25 + 0.035 * player_state["off_ball"]):
            MEM[23], MEM[5], ROUND[0], ROUND[1] = tick + 24, 0, wall_[1], wall_[2]      # give and go: past his man while that one looks after the ball
        if o[4] is not None:
            # A cross is curled, away from the keeper or in behind them, as his foot has it.
            return set_for(Pass(target_pos=o[2], power=18, loft=o[4], curve=curl(o[2], 0.7) if adv(o[2]) > 0.82 and abs(pos[1] - gy) > 12.0 else 0.0), 2.0)
        return set_for(Pass(target_pos=o[2], power=o[6] or max(9.0, min(18.0, 8.0 + 0.45 * o[3])), loft=0.0), 3.0 if o[3] < 10.0 else 2.0)

    def clearance():
        """The best way to get rid of the ball: (score, Clear)."""
        side_ = 1.0 if pos[1] > cy else -1.0
        kinds = []
        for k, (s_, wide_) in enumerate(((side_, 50.0), (side_, 30.0), (-side_, 30.0), (side_, 75.0))):
            # long and wide, where few opponents are
            ahead_, across = {30.0: (41.0, 23.0), 50.0: (30.0, 36.0), 75.0: (12.0, 45.0)}[wide_]
            t = (pos[0] + d * ahead_, pos[1] + s_ * across)
            t = (t[0], max(0.0, min(H, t[1])))
            # a long clearance finds a team-mate about once in ten times; a third of them go out
            win = (0.04 + 0.015 * min(8.0, near_opp(t))) * (1.0 - smothered(t))
            kinds.append((win * (value(t) + 0.5 * T["hold"]) - (1.0 - win) * 0.5 * cost(t) + 0.02 * alarm - smothered(t) * (0.03 + 0.7 * peril(pos)) + slip(2 + k), Clear(angle=s_ * wide_, power=18)))
        line_ = H / 2.0 - abs(pos[1] - cy)
        if line_ < 8.0 and press_me < 2.6 and adv(pos) < 0.75:
            # trapped at the touchline: play it off him, into touch
            kinds.append((-0.35 * cost(pos) + slip(7), Clear(angle=78.0 * side_, power=11)))
        if adv(pos) < 0.13 and press_me < 3.0:
            # facing his own goal with a man on him: behind, for a corner
            away = abs(pos[1] - gy)
            wide_ = 70.0 if away < 7 else 90.0 + min(50.0, 50.0 * adv(pos) * W / max(5.0, 16.0 - away))
            kinds.append((-0.03 + slip(6), Clear(angle=wide_ if pos[1] > gy else -wide_, power=14)))
        return sorted(kinds, key=lambda x: -x[0])[0]

    def sight(p, y, soon=0.0):
        """How often a shot from `p` at the goal, at height `y` of the pitch, gets past those in the way. `soon`: in so many ticks, when they have moved."""
        L = dist(p, (opp_x, y)) + 0.01
        ux, uy, free_ = (opp_x - p[0]) / L, (y - p[1]) / L, 1.0
        for o in opps:
            x, z = o["position"][0] + soon * o["velocity"][0] - p[0], o["position"][1] + soon * o["velocity"][1] - p[1]
            s, l = x * ux + z * uy, abs(x * uy - z * ux)
            if o["role"] == "GK" or s < 0.2 or s > L:
                continue
            if soon and s < 8.0:
                l = max(0.0, l - 0.45)      # they see where he takes it and go along
            free_ *= 1.0 - 0.7 * max(0.2, 1.0 - s / 11.0) * max(0.0, min(1.0, 1.5 - l / (0.6 + 0.12 * min(s, 6.0))))
        return free_

    def corner(p, soon=0.0):
        """Which side of the goal he aims at: (1 or -1, how often it gets through). Away from the keeper, unless somebody stands in the way there."""
        k = 1.0 if near_side() else -1.0
        first, other = sight(p, gy + 2.2 * k * d, soon), sight(p, gy - 2.2 * k * d, soon)
        return (k, first) if first > other - 0.25 else (-k, 0.85 * other)

    def looks_up():
        """Does he see the man in the way before he shoots?"""
        return dice(932) < 0.3 + 0.035 * decisions

    def room_for_shot(skill, now):
        """A touch to the side that opens the way to goal, half a metre is enough. Where to, or None. Finishers do it, others shoot into the man."""
        if tick - ROOM[0] < 25 or dice(933) > 0.02 + 0.025 * (composure + player_state["dribbling"]):
            return None
        L = dist(pos, (opp_x, gy)) + 0.01
        ux, uy, best, bs = (opp_x - pos[0]) / L, (gy - pos[1]) / L, None, 1.2 * now
        for k in (1.0, -1.0):
            x, y = 0.3 * ux - 0.95 * k * uy, 0.3 * uy + 0.95 * k * ux
            p = (pos[0] + 2.0 * x, pos[1] + 2.0 * y)
            near_ = min([dist((o["position"][0] + 5.0 * o["velocity"][0], o["position"][1] + 5.0 * o["velocity"][1]), p) for o in opps if o["role"] != "GK"] or [9.0])
            if near_ < 0.9:
                continue
            u_ = xg(p) * skill * corner(p, 5.0)[1] * (1.0 - max(0.0, 2.0 - near_) * (0.5 - 0.02 * player_state["dribbling"]))
            if u_ > bs:
                best, bs = (x, y), u_
        return best

    def shot():
        r = dist(pos, (opp_x, gy))
        far_ = (corner(foot_at())[0] if looks_up() else 1.0 if near_side() else -1.0) * beside(r)
        ang = 57.3 * far_ / max(6.0, abs(opp_x - pos[0]))
        # Low into the corner; who can place it lifts it over the keeper's hands now and then.
        high = player_state["shooting"] > 14 and dice(925) < 0.05 * (player_state["shooting"] - 14)
        return set_for(Shoot(angle=max(-20.0, min(20.0, ang)), power=17 if r > 11 else 14, height=1.7 if high else 0.4 if r < 14 else 0.6), 4.5)

    def beside(r):
        """How far from the middle of the goal he aims from `r` metres: near the post who can place a shot, a safe metre inside who cannot.

        He knows his foot. Who has little composure takes the safe side, or forgets how hard it is.
        """
        foot = (2.0 * player_state["shooting"] + player_state["skill"]) / 3.0
        astray = 0.085 * r * (0.45 + 1.1 * max(0.0, 1.0 - foot / 20.0) ** 1.2) * (1.0 + 0.4 * max(0.0, 1.0 - press_me / 3.0))
        nerves = 0.05 * max(0.0, 15.0 - player_state.get("composure", player_state["skill"])) * (2.0 * dice(926) - 1.0)
        return max(0.6, min(3.25, 3.45 - astray + nerves))

    def near_side():
        # aim away from the keeper
        for o in opps:
            if o["role"] == "GK":
                return (o["position"][1] < gy) == (d > 0)
        return True

    path = ball.get("path") or [(bp[0], bp[1], ball["height"])]      # where the loose ball will be, every 2 ticks

    def reach(p, sp):
        """How soon a man at `p` can play the loose ball, and where: a high ball only once it has come down to his head."""
        k, r = 0, 1.0
        px, py = p
        for x, y, z in path:
            if z < 2.5 and (px - x) * (px - x) + (py - y) * (py - y) <= r * r:
                return k, (x, y)
            k += 2
            r += 2.0 * sp
        return k + dist(p, path[-1]), path[-1][:2]

    def arrives(p, spot, pace, close=0.6):
        """Seconds until `p` is within `close` metres of `spot` when he runs at `pace` m/s: first he has to turn and get going."""
        x, y = p["position"]
        vx, vy = 10.0 * p["velocity"][0], 10.0 * p["velocity"][1]
        dx, dy = spot[0] - x, spot[1] - y
        m = (dx * dx + dy * dy) ** 0.5
        if m <= close:
            return 0.0
        wx, wy = pace * dx / m, pace * dy / m
        turn = ((wx - vx) ** 2 + (wy - vy) ** 2) ** 0.5 / (4.0 + 0.15 * p["speed"])
        full = 2.0 * m / (pace + max(0.0, (vx * dx + vy * dy) / m))
        if turn > full:
            turn = full          # he is there before he is at full speed
        x, y = x + 0.5 * turn * (vx + wx), y + 0.5 * turn * (vy + wy)
        return turn + max(0.0, dist((x, y), spot) - close) / pace

    def meet():
        """Go and get the loose ball, in time but no faster than that: who meets it at full tilt runs past it."""
        most = top(player_state)
        high = player_state["height_cm"] / 100.0 + 0.3 + 0.025 * player_state["jumping"]
        seen_, when, spot, z, effort = MEET
        t = 0.1 * (when - tick)
        # A ball the others have played he has to read first: who reads it badly thinks that he is there sooner than he is, or later.
        wrong_ = 0.0 if attacking else 0.04 * (20.0 - player_state.get("anticipation", player_state["skill"])) * (2.0 * scatter(AIR[0] * 15485863 + idx * 7919) - 1.0)
        k = min(len(path) - 1, int(5.0 * max(0.0, t)))
        (x, y, z_), (x2, y2, z2) = path[k], path[min(len(path) - 1, k + 1)]
        k = min(1.0, max(0.0, 5.0 * t - k))
        if seen_ < tick - 1 or t < 0.0 or dist((x + k * (x2 - x), y + k * (y2 - y)), spot) > 0.3 or arrives(player_state, spot, most) + wrong_ * min(1.0, t) > t + SPARE or effort < 1.0 and near_opp(spot) < 5.0:
            # Where he meets it he decides once, and again only if it flies another way, he would be too late or somebody else comes for it. (He is
            # told where it is every fifth of a second: between two of those places he works it out, or he would start for another one in each tick.)
            for effort in (1.0,) if contested() else (0.65, 1.0):      # a ball that others want too he takes as high as he can
                t, spot, before = 0.0, None, None
                for x, y, z in path:
                    late = arrives(player_state, (x, y), effort * most) + wrong_ * min(1.0, t) - t + (SPARE if effort < 1.0 else 0.0) if z <= high else 9.0
                    if late <= 0.0:
                        if before is not None:
                            k = before[0] / (before[0] - late) if before[0] < 9.0 else (before[3] - high) / (before[3] - z)
                            x, y, z = before[1] + k * (x - before[1]), before[2] + k * (y - before[2]), before[3] + k * (z - before[3])
                            t -= 0.2 * (1.0 - k)
                        spot = (x, y)
                        break
                    before = (late, x, y, z)
                    t += 0.2
                if spot is None:
                    spot = path[-1][:2]
                    t = max(t, arrives(player_state, spot, effort * most))
                if near_opp(spot) >= 5.0:
                    break       # nobody else gets there: no need to sprint
            when = tick + 10.0 * t
        MEET[0], MEET[1], MEET[2], MEET[3], MEET[4] = tick, when, spot, z, effort
        dx, dy = spot[0] - pos[0], spot[1] - pos[1]
        m = (dx * dx + dy * dy) ** 0.5
        touch = first_touch(spot, z) if t < 0.7 else None
        if m < 0.3:
            return Move(dx=d, dy=0.0, speed=0.01, touch=touch) if touch else Hold()
        pace = m / max(0.1, t)
        if m > 0.8:
            # He has to get going first: who sets out at the average speed he needs comes too late, and the ball rolls past him.
            # And he wants to be there a moment before the ball: who runs across its way at full tilt has one chance, who waits on it has many.
            needed, early_ = pace, EARLY if effort < 1.0 else 0.15       # but with somebody next to him he attacks it
            if arrives(player_state, spot, most, 0.3) > t - early_:
                pace = most
            elif arrives(player_state, spot, pace, 0.3) > t - early_:
                enough = most
                for k in range(5):
                    half = 0.5 * (pace + enough)
                    if arrives(player_state, spot, half, 0.3) > t - early_:
                        pace = half
                    else:
                        enough = half
                pace = enough
            pace = max(needed, min(pace, (2.0 * STOPS * m) ** 0.5))
        return Move(dx=dx / m, dy=dy / m, speed=max(0.05, min(1.0, pace / most)), touch=touch)

    def on_its_way(p):
        """Where on its way `p` can meet a ball that flies: (ticks from now, place), or None. He has to get going first, and a ball over his
        head passes him by."""
        most = top(p)
        high = p["height_cm"] / 100.0 + 0.2
        k = 0
        for x, y, z in path:
            if k > 30:
                break
            if z < high and dist(p["position"], (x, y)) <= 1.0 + 0.1 * most * k and arrives(p, (x, y), most) <= 0.1 * k:
                return k, (x, y)
            k += 2
        return None

    def cuts_it_out():
        """Their pass has just been played: does it come past me, and can I be there before it has gone by? He asks that when the ball is
        struck, not when it is next to him (issue #455). How soon he sees it and how well he judges it is a matter of anticipation.
        """
        flown = tick - AIR[0]
        reads = player_state.get("anticipation", player_state["skill"])
        if flown <= 1 or AIR[1] == 0.0:
            AIR[1], AIR[2] = 1.0 + scatter(AIR[0] * 7919 + idx * 104729), None
        if flown < 1.0 + 0.45 * (20.0 - reads) * (AIR[1] - 0.5) or len(path) < 3:
            return None
        got = on_its_way(player_state)
        if got is None or got[0] > 24:
            return None
        k, spot = got
        # He may think he gets there and does not, or the other way round.
        k += (scatter(AIR[0] * 104729 + idx * 7919) - 0.5) * 0.35 * (20.0 - reads)
        for q, p in mates:
            if p["role"] == "GK" and adv(spot) > 0.16:
                continue
            his = on_its_way(p)
            if his is not None and (his[0] < got[0] - 1.0 or his[0] <= got[0] + 1.0 and dist(p["position"], his[1]) < dist(pos, spot)):
                return None        # a team-mate has it
        # Who comes for it leaves his place. For a ball that lands at a man's feet he needs to be sure, or that man is free behind him.
        last_ = path[-1]
        slack = 2.0 * (len(path) - 1) - k       # how much sooner than where it ends
        bold = 2.0 - 3.0 * (T["tackle"] - 1.0) - 2.0 * (T["press"] - 0.4)
        if AIR[2] is None and dist(pos, spot) > 2.0 and slack < bold + (2.0 if line in ("CB", "FB", "WB") and dist(pos, spot) > 5.0 else 0.0):
            return None
        AIR[2] = spot
        return meet()

    def contested():
        """Is a high ball coming down where an opponent can get to it as well?"""
        return ball["height"] > 1.5 and near_opp(path[-1][:2] if len(path) < 6 else path[5][:2]) < 4.0

    def play_on(spot, high):
        """A low ball comes to him: does he play it on at once? He has looked before it arrives, or he has not.

        First time it goes astray more easily, but nobody can close him down, and who runs now is not offside a second later.
        With somebody coming, or a man who has given it to him and runs, that is worth it; with room and time he takes the ball.
        """
        if not attacking or dist(pos, spot) > 2.5 or adv(spot) > 0.985:
            return None
        if tick - THROW["seen"] < 20 and THROW.get("move") == "short" and THROW["who"].get(0) == me_id and near_opp(spot) < 4.0:
            # Rehearsed: he has his man at his back and the pitch behind him, the others see it all. Back to who threw it, or to the third man.
            best, bs = None, 2.2
            for q in (MEM[9], THROW["who"].get(3), THROW["who"].get(2)):
                if q in P and q != me_id and P[q]["team"] == team and 3.0 < dist(P[q]["position"], spot) < 16.0:
                    t = ahead_of(P[q])
                    room_ = min(near_opp(t), lane(spot, t) + 1.5) + (0.6 if q == MEM[9] else 0.0)
                    if room_ > bs:
                        best, bs = t, room_
            if best is not None:
                return Pass(target_pos=best, power=max(7.0, 6.5 + 0.45 * dist(best, spot)), loft=0.0)
        if tick > MOMENT[0] + 1:
            MOMENT[1], MOMENT[2] = tick + 12, int(pos[0] * 9973) + int(pos[1] * 7919) * 1013 + tick * 31 + idx
        MOMENT[0] = tick
        if dice(960) > 0.04 * (vision + decisions) - 0.1:
            return None         # he has only watched the ball
        pace = 10.0 * (bv[0] * bv[0] + bv[1] * bv[1]) ** 0.5
        foot = (2.0 * player_state["passing"] + player_state["skill"]) / 3.0
        room_ = min(9.0, min([dist((o["position"][0] + 5.0 * o["velocity"][0], o["position"][1] + 5.0 * o["velocity"][1]), spot) for o in opps] or [9.0]))
        best, bs, seen_ = None, 0.0, options()[:5]
        top_ = seen_[0][0] if seen_ else 0.0       # what he could do with it after taking it
        for x in seen_:
            score, true_, t, D, loft, prob, power, out, q = x
            if D > 30.0 or loft is not None and D < 18.0:
                continue
            onward = 0.5 + 0.5 * ((t[0] - spot[0]) * bv[0] + (t[1] - spot[1]) * bv[1]) / (dist(t, spot) * pace / 10.0 + 0.01)
            harder = (1.5 - foot / 20.0) * (0.15 + 0.03 * pace + 0.4 * high + 0.35 * onward)
            fails = min(0.6, (0.1 + 0.012 * (14.0 - composure) * max(0.0, 1.0 - room_ / 5.0)) * harder * (0.4 + D / 20.0) * (1.0 + 2.0 * (loft is not None)))
            if prob * (1.0 - fails) < 0.6:
                continue
            # What he would do with the ball at his feet is worth less the sooner somebody is there.
            haste = HASTY * (3.4 * max(0.0, 1.0 - room_ / 5.5) * (0.4 + 0.6 * comes(spot)) - 0.8 * max(0.0, room_ - 5.0) / 4.0) * (0.55 + 0.45 * 26.0 / T["look"])
            if P[q]["velocity"][0] * d > 0.35 and adv(t) > ba - 0.03:
                haste += HASTY * (2.5 if q in meant else 1.0)      # he runs now: the wall pass, the ball round the corner
            # In front of their goal a lost ball costs little and time is on his side: he takes it, turns or holds the man off. He plays it on when
            # somebody comes at him, or when it opens something: for a man who runs, into the box, round the corner.
            if adv(spot) > 0.64 and not (P[q]["velocity"][0] * d > 0.35 or adv(t) > 0.84 and abs(t[1] - gy) < 16.0):
                haste = haste * 0.5 - 0.018 * min(1.0, (adv(spot) - 0.64) / 0.06) * (1.0 - comes(spot))
            gain = haste + score - prob * fails * (hold + cost(t))
            if gain - top_ > bs:
                best, bs = x, gain - top_
        if best is None:
            return None
        return Pass(target_pos=best[2], power=18 if best[4] is not None else best[6] or max(9.0, min(18.0, 8.0 + 0.45 * best[3])), loft=best[4] if best[4] is not None else 0.0)

    def first_touch(spot, high):
        """What to do with a high ball: at goal, across to a better placed man, or on to one who is free. A low one he shoots or controls."""
        r, aside = dist(spot, (opp_x, gy)), abs(spot[1] - gy)
        if high < 1.25:
            # First time it is harder to place, but nobody has time to get in the way. Who is good at it does it with more room
            # around him; who is alone takes the ball first.
            if r > 20.0 or adv(spot) > 0.99:
                return play_on(spot, high)
            side_, open_ = corner(spot, 2.0)
            sure = 0.5 + 0.02 * (player_state["shooting"] + player_state["skill"] + composure) / 3.0
            q = xg(spot) * (0.55 + player_state["shooting"] / 30.0) * min(1.0, 1.05 * open_) * sure
            if q > T["shoot"] * CHOOSY and sure > 1.0 - 0.5 * max(0.0, 1.0 - near_opp(spot) / 9.0):
                aim = 57.3 * 2.1 * side_ / max(6.0, abs(opp_x - spot[0]))
                return Shoot(angle=max(-20.0, min(20.0, aim)), power=16 if r > 11.0 else 14, height=0.4)
            return play_on(spot, high)
        if tick - CORNER["seen"] < 30 and attacking and routine()[0] == "flick" and (spot[1] - gy) * (1.0 if CORNER["spot"][1] > gy else -1.0) > 2.0 and adv(spot) > 0.92:
            return Pass(target_pos=(opp_x - d * 4.0, gy - (4.0 if CORNER["spot"][1] > gy else -4.0)), power=9)      # rehearsed: on to those who come at the far post
        if tick - THROW["seen"] < 30 and attacking and THROW.get("box") is not None and (spot[1] - gy) * (1.0 if THROW["spot"][1] > gy else -1.0) > 4.0 and adv(spot) > 0.86:
            return Pass(target_pos=(opp_x - d * 4.5, gy - (3.0 if THROW["spot"][1] > gy else -3.0)), power=9)
        free = [(near_opp(ahead_of(p)), p) for q, p in mates if p["role"] != "GK" and 3.0 < dist(p["position"], spot) < 16.0]
        if r < 13.0 and adv(spot) < 0.995:
            if aside > 6.0:
                # from a poor angle he heads it back across the goal to a man in front of it
                inside = [p for n, p in free if abs(p["position"][1] - gy) < 4.5 and dist(p["position"], (opp_x, gy)) < r and adv(p["position"]) < max(off, ba)]
                if inside:
                    return Pass(target_pos=ahead_of(inside[0]), power=8)
            return Shoot(angle=57.3 * (2.4 if near_side() else -2.4) / max(r, 4.0), power=15, height=0.6)
        if adv(spot) > 0.25 and near_opp(spot) < 2.5 and free:
            best, bs = None, -9.0
            for n, p in free:
                s = min(n, 6.0) + 25.0 * (adv(p["position"]) - adv(spot)) - 0.15 * abs(dist(p["position"], spot) - 8.0)
                if s > bs and adv(p["position"]) < max(off, ba) + 0.01:
                    best, bs = p, s
            if best is not None:
                return Pass(target_pos=ahead_of(best), power=8)
        return None

    def opponent(who):
        """The opponent a player has been told to mark: a shirt number, or the best of them at something."""
        if who == "playmaker":
            found = sorted([p for p in opps if p["role"] == "MID"], key=lambda p: -p["passing"])
        elif who == "dribbler":
            found = sorted([p for p in opps if p["role"] != "GK"], key=lambda p: -p["dribbling"])
        elif who == "striker":
            found = sorted([p for p in opps if p["role"] == "FWD"], key=lambda p: -p["shooting"])
        else:
            found = [p for p in opps if p["number"] == who]
        return found[0] if found else None

    def ask(hook, home=None):
        """The team's own code for this moment, if it has any: an action, or None for the base tactic."""
        return HOOKS[hook]({
            "me": player_state, "id": me_id, "position": pos, "line": line, "side": -side, "tactic": T, "home": home,
            "game": game_state, "players": P, "mates": mates, "opponents": opps, "ball": bp, "carrier": cid, "path": path,
            "we_attack": attacking, "taker": kicker, "ready": ready, "offside_line": off, "ball_at": ba, "memory": NOTES,
            "at": at, "forward": adv, "distance": dist, "free": near_opp, "lane": lane, "xg": xg,
            "go": go, "walk": shift, "meet": meet, "options": options, "play": play, "shot": shot, "clear": clearance,
        })

    def comes_on(bench):
        """The man who replaces me now, or None. Everybody works out the same list of changes and looks for himself."""
        now = tick / max(1.0, tick + game_state["ticks_remaining"]) - T["fresh"]
        planned = max([n for share, n in CHANGES if now >= share] or [0]) - bench["used"]
        ours = [(p["current_health"], q, p) for q, p in mates + [(me_id, P[me_id])] if q not in (kicker, cid)]
        hurt = {"major": 0, "minor": 1}
        off = [(hurt[p["injury_severity"]], h, q, p) for h, q, p in ours if p.get("injury_severity") in hurt]
        if now >= 0.55:
            off += [(2, h, q, p) for h, q, p in ours if h < 60.0 and p.get("injury_severity") not in hurt]
        off = sorted(off, key=lambda x: x[:3])
        chosen = [x[2] for x in off]
        off += [(3, h, q, p) for h, q, p in sorted(ours, key=lambda x: x[:2]) if q not in chosen and p["role"] != "GK"]
        free, made = list(bench["bench"]), 0

        def worth(p, role):
            total = 0.0
            for name in RATED[role]:
                total += p.get(name, 0)
            return total / len(RATED[role])

        for why, h, q, p in off:
            if made >= bench["left"] or why == 3 and made >= planned:
                break
            role, best, bs = p["role"], None, None
            for man in free:
                if (man["role"] == "GK") != (role == "GK") or why == 3 and man["role"] != role:
                    continue
                s = (0 if man["role"] == role else 1 if "MID" in (role, man["role"]) else 2, -worth(man, role), man["id"])
                if bs is None or s < bs:
                    best, bs = man, s
            # a fresh man may be a little weaker, but not much
            if best is None or why == 3 and worth(best, role) < worth(p, role) * (0.6 + 0.004 * h) - 1.5:
                continue
            if q == me_id:
                return best["id"]
            free = [man for man in free if man["id"] != best["id"]]
            made += 1
        return None

    def long_ball():
        """The keeper's long kick: to a man he looks for, or to the forward who is best in the air."""
        best, bs = None, -99.0
        for q, p in mates:
            n = int(q.split("_")[-1])
            if n in T["to"] or not T["to"] and p["role"] == "FWD":
                s = p.get("heading", 10) + 0.1 * (p.get("height_cm", 180) - 180) + min(6.0, near_opp(p["position"]))
                if s > bs:
                    best, bs = ahead_of(p, 40.0), s
        if best is None:
            return Clear(angle=0.0, power=20)
        return Pass(target_pos=best, power=20, loft=40.0)

    def patience(ticks):
        """So long a taker waits for his men to show. A short match has less time for that, a long one takes it as in reality."""
        return ticks * max(1.0, min(5.0, (tick + game_state["ticks_remaining"]) / 10800.0)) * no_hurry()

    def waiting():
        """Ticks since he could have played the dead ball."""
        if tick - TAKER["seen"] > 2:
            TAKER["since"] = tick
        TAKER["seen"] = tick
        return tick - TAKER["since"]

    def no_hurry():
        """The score and the clock: who leads takes his time, who is behind gets on with it, both the more the nearer the end is."""
        lead = game_state["score"].get(team, 0) - game_state["score"].get(opp_team, 0)
        late = max(0.0, min(1.0, (tick / max(1.0, tick + game_state["ticks_remaining"]) - 0.6) / 0.3))
        return 1.15 + 0.2 * late if lead > 0 else 0.8 - 0.35 * late if lead < 0 else 1.0

    def settled(metres=99.0, who=None):
        """How many of his men around him have arrived, 0 to 1. When a dead ball is played three of four stand or walk."""
        speeds = [p["velocity"][0] ** 2 + p["velocity"][1] ** 2 for q, p in mates + [(me_id, P[me_id])] if p["role"] != "GK" and q != kicker and dist(p["position"], bp) < metres and (who is None or q in who)]
        return len([1 for v in speeds if v < 0.03]) / len(speeds) if speeds else 1.0

    def free_kick_waits():
        """An ordinary free kick: quick when somebody is free behind several of them, for they are not ordered yet; else he waits until his men have shown."""
        held, found = waiting(), options()
        shown = len([1 for q, p in mates if p["role"] != "GK" and 5.0 < dist(p["position"], pos) < 24.0 and near_opp(p["position"]) > 4.0])
        if found and (found[0][5] > 0.9 and found[0][7] >= 4 or held >= patience(8.0) and shown >= 3 and found[0][5] > 0.8 and settled(26.0) > 0.7 or held >= patience(38.0)):
            return play(found[0])
        if held < patience(38.0) + 4:
            return Hold()
        return Clear(angle=0.0, power=18)

    def goes_long():
        """Is our goal kick a long one? If the coach wants it; else when so many of them stay up that nobody near is free."""
        kick = told(me_id[:7] + "0", "launch")
        return kick > 0 or kick == 0 and len([1 for o in opps if o["role"] != "GK" and adv(o["position"]) < 0.3]) > 3

    def taker_of(r):
        """Who of us takes this restart; None: whoever is nearest."""
        if r["type"] == "throw_in":
            if hurls(r["spot"]):
                return hurler(r["spot"])       # he comes over for it, from the other side too
            men = [(dist(p["position"], r["spot"]) - THROWER.get(S[int(q.split("_")[-1])][0], 0.0), q) for q, p in mates + [(me_id, player_state)]
                   if 0 < int(q.split("_")[-1]) < len(S)]
            return min(men)[1] if men else None
        if r["type"] not in ("corner_kick", "free_kick", "penalty"):
            return None
        near_goal = dist(r["spot"], (opp_x, gy)) <= 34.0
        for n in TAKERS.get(r["type"], ()):
            q = me_id[:7] + str(n)
            if q in P and dist(P[q]["position"], r["spot"]) < (99.0 if r["type"] == "penalty" else 45.0) and (r["type"] != "free_kick" or near_goal):
                return q
        if r["type"] == "penalty" or r["type"] == "free_kick" and not near_goal:
            return None
        best, bs = None, -99.0
        for q, p in mates + [(me_id, player_state)]:
            way = dist(p["position"], r["spot"])
            n = int(q.split("_")[-1])
            if n == 0 or way > (40.0 if r["type"] == "corner_kick" else 25.0):
                continue
            if r["type"] == "free_kick":
                s = p["shooting"] + p["passing"] + p["skill"] + 3.0 * (abs(r["spot"][1] - gy) > 13.0 and swings_in(p, r["spot"]))
            else:
                # not the men who are wanted in the box
                s = p["passing"] + 0.3 * p["skill"] - 0.2 * way - (6.0 if n < len(S) and S[n][0] in ("CB", "ST") else 0.0) + 1.5 * swings_in(p, r["spot"])
            s -= 0.001 * n
            if s > bs:
                best, bs = q, s
        return best

    def wall_line(spot, goal_x):
        """(how many, the middle of the wall, which way it runs, half its width) against a free kick at `spot`, for whoever guards the goal at `goal_x`."""
        offset, away = spot[1] - gy, dist(spot, (goal_x, gy))
        middle = abs(offset) < 0.65 * away
        size = 0 if away > 42.0 else (5 if middle else 2) if away < 24.0 else (4 if middle else 2) if away < 28.0 else 1
        dx, dy = goal_x - spot[0], gy + (1.8 if offset > 0 else -1.8) - spot[1]       # it covers the near half of the goal
        m = (dx * dx + dy * dy) ** 0.5
        if m < 9.5 or not size:
            return 0, spot, (0.0, 1.0), 0.0
        return size, (spot[0] + 9.6 * dx / m, spot[1] + 9.6 * dy / m), (-dy / m, dx / m), SHOULDER_TO_SHOULDER * (size - 1) / 2.0

    def wall(spot):
        """Who stands where in the wall against a free kick at `spot`. Everybody works out the same wall, once: then nobody changes places."""
        if WALL["spot"] == spot and tick - WALL["seen"] < 5 and not [1 for q in WALL["who"] if q not in P]:
            WALL["seen"] = tick
            return WALL["who"]
        size, middle, along, half = wall_line(spot, own_x)
        men = [(dist(p["position"], middle) + (8.0 if S[min(len(S) - 1, int(q.split("_")[-1]))][0] == "CB" else 0.0) - 0.15 * (p.get("height_cm", 180) - 180), q)
               for q, p in mates + [(me_id, player_state)] if p["role"] != "GK"]        # the centre-backs have a man each to look after
        them = [q for _, q in sorted(men)[:size]]
        # in the order in which they come, so that nobody crosses the way of another
        them.sort(key=lambda q: ((P[q]["position"][0] - middle[0]) * along[0] + (P[q]["position"][1] - middle[1]) * along[1], q))
        who = {}
        for i, q in enumerate(them):
            aside = SHOULDER_TO_SHOULDER * i - half
            who[q] = (middle[0] + along[0] * aside, middle[1] + along[1] * aside)
        WALL.update({"spot": spot, "seen": tick, "who": who})
        return who

    def beside_the_wall(t, spot, goal_x, room):
        """`t`, or a place beside the wall when that is within `room` metres of it: attackers have to keep a metre away, and nobody hides behind it."""
        size, middle, along, half = wall_line(spot, goal_x)
        if size < 2:
            return t
        x, y = t[0] - middle[0], t[1] - middle[1]
        aside, deep = x * along[0] + y * along[1], abs(x * along[1] - y * along[0])
        if abs(aside) >= half + room or deep > 4.0:
            return t
        step = (half + room) * (1.0 if aside > 0.0 else -1.0) - aside
        return (t[0] + along[0] * step, t[1] + along[1] * step)

    def air(p):
        """How dangerous he is in the air, and how much use against somebody who is."""
        return p.get("heading", 10) + 0.25 * p.get("jumping", 10) + 0.35 * (p.get("height_cm", 180) - 180)

    def routine():
        """Which of the rehearsed corners this is, and who is to have it: the coach's choice, else now this one, now that one. All know it."""
        luck = scatter(CORNER["since"] * 7919 + 5)
        if T["corner"] in ("near", "middle", "far", "edge"):
            return {"near": "flick", "middle": "far" if luck < 0.5 else "edge", "far": "edge", "edge": "edge"}[T["corner"]], {"near": "near", "middle": "spot", "far": "far", "edge": "late"}[T["corner"]]
        return ("far", "spot") if luck < 0.4 else ("edge", "spot" if luck < 0.55 else "far") if luck < 0.7 else ("flick", "near")

    def curl(t, amount=0.8):
        """Side spin for a high ball to `t`, with the inside of his foot: a right-footed man turns it to his left, a left-footed one to his right.
        Who can do both turns it towards their goal. It sets out to the other side: so much less that it does not leave the pitch on its way."""
        foot = player_state.get("foot", "right")
        turn = (1.0 if (pos[1] - gy) * d > 0.0 else -1.0) if foot == "both" else 1.0 if foot == "left" else -1.0
        dx, dy = t[0] - pos[0], t[1] - pos[1]
        m = (dx * dx + dy * dy) ** 0.5 + 0.1
        bow = 3.4 * (m / 38.0) ** 2
        for n in range(8):
            out_ = [1 for f in (0.04, 0.1, 0.2, 0.35, 0.5, 0.7, 0.85) if not (2.5 * min(f, 0.2) <= pos[0] + f * dx + 4.0 * f * (1.0 - f) * turn * amount * bow * dy / m <= W - 2.5 * min(f, 0.2))]
            if not out_:
                break
            amount *= 0.75
        return turn * amount

    def struck(t):
        """A ball to somebody's head at `t`, as hard and flat as he can: one that hangs in the air is theirs. Who has less in his leg needs more height for it."""
        loft = max(22.0, min(32.0, 22.0 + 31.0 * (2.55 - (9.5 + 0.5 * player_state["strength"]) / (dist(pos, t) + 4.5) ** 0.5)))
        return Pass(target_pos=over(t, loft), power=18, loft=loft, curve=curl(over(t, loft)))

    def swings_in(p, spot):
        """Does a corner at `spot` struck by this man turn towards the goal?"""
        return p.get("foot", "right") == "both" or (p.get("foot", "right") == "left") == ((spot[1] - gy) * d > 0.0)

    def brief():
        """Is this corner to be played short? If the coach wants it, yes; else now and then, or nobody would guard against it."""
        return T["corner"] == "short" or scatter(CORNER["since"] * 104729 + 3) < 0.15

    def corner_plan(spot, before):
        """Who does what at a corner: {id: (job, whom or None)}. Everybody works out the same, from what all of them can see.

        `before` is the plan so far: nobody changes his job or his man without a reason.
        """
        men = sorted([(q, p) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK" and q != kicker], key=lambda x: x[0])
        theirs = sorted([(o["player_id"], o) for o in opps if o["role"] != "GK"], key=lambda x: x[0])
        out = {}

        def give(job, score, whom=None):
            """The job goes to the best man who has none yet; who has it already keeps it, unless another is much better."""
            left = [(score(q, p) + (4.0 if before.get(q) == (job, whom) else 0.0), q) for q, p in men if q not in out]
            if left:
                out[max(left)[1]] = (job, whom)

        def line_of(q):
            n = int(q.split("_")[-1])
            return S[n][0] if n < len(S) else "CM"

        def near_him(q, p, o, metres):
            return -metres * dist(p["position"], o["position"])

        if attacking:
            # First of all: who stays at home? One man more than they leave up, and never fewer than two: the quick ones who are no
            # use in the air. The whole team is forward, and a ball that is headed out can be a counter in three seconds.
            up = len([1 for q, o in theirs if adv(o["position"]) < 0.62])
            home = max(1 if len(men) < 7 else 2, up + 1)
            total = 4 + (len(men) > 8) + (told(me_id, "commit") > 0.95) - (told(me_id, "commit") < 0.55)
            behind_ = game_state["score"].get(opp_team, 0) > game_state["score"].get(team, 0) and game_state["ticks_remaining"] < 0.12 * (tick + game_state["ticks_remaining"])
            box = max(1, min(total + behind_, len(men) - home - (len(men) > 5) - 2 * (T["corner"] == "short")))

            def stays(q, p):
                return 0.5 * p["speed"] + 0.25 * p["positioning"] - 0.45 * air(p) + {"FB": 5.0, "WB": 4.0, "DM": 3.0, "CM": 0.0, "ST": -5.0, "CB": 1.0}.get(line_of(q), 0.0) - 40.0 * told(q, "forward")

            def heads(q, p):
                return air(p) + 0.2 * p["shooting"] + {"ST": 3.0, "CB": 2.0}.get(line_of(q), 0.0) + 15.0 * told(q, "forward")

            if T["corner"] == "short":
                # The coach wants it short: two for that before anything else, and near enough to be there in time.
                for job in ("short", "second"):
                    give(job, lambda q, p: p["passing"] + 0.5 * p["dribbling"] - 0.4 * air(p) - 0.5 * dist(p["position"], spot))
            # Then the box: the best header to where the ball goes most often, one to each post, a strong one who stands in the keeper's way,
            # one who stands in the way of the best header's marker, one who comes late.
            for job in ("spot", "far", "near", "keeper", "late" if T["corner"] == "edge" else "block", "block" if T["corner"] == "edge" else "late")[:box]:
                if job in ("keeper", "block"):
                    give(job, lambda q, p: 0.6 * heads(q, p) + p["strength"])
                elif job == "near":
                    give(job, lambda q, p: heads(q, p) + 0.5 * p["speed"])
                else:
                    give(job, heads)
            for n in range(home):
                give("back" + str(n), stays)
            # The rest wait where the ball comes out: a good shot in the middle, and one towards the taker, who can also have it short.
            give("edge", lambda q, p: p["shooting"] + 0.3 * p["skill"])
            if T["corner"] != "short":
                give("short", lambda q, p: p["passing"] + 0.5 * p["dribbling"] - 0.1 * dist(p["position"], spot))
            while len(out) < len(men):
                give("wide", heads)
            return out

        # Who can hurt us? Whoever is near our goal, the best in the air first. While they are still on their way he expects the tall ones.
        tall = [q for _, q in sorted([(-air(o), q) for q, o in theirs if q != kicker])[:5 if tick < CORNER["since"] + 36 else 0]]
        # Who is on his way into the box counts already, or his man lets him go and somebody else has to find him when it is too late.
        coming = sorted([(-air(o) - (6.0 if adv(o["position"]) < 0.06 else 0.0), q, o) for q, o in theirs if q != kicker and (q in tall or min(adv(o["position"]), adv((o["position"][0] + 15.0 * o["velocity"][0], 0.0))) < 0.18 and abs(o["position"][1] - gy) < 20.0)])
        late = tick > CORNER["since"] + 30      # no time any more to come from the other side of the box: the nearest takes him
        zonal, few = T["corner_zonal"], len(men) < 8
        # He can have it short: somebody has to be there, or they come into the box with the ball at their feet.
        close = sorted([(dist(o["position"], spot), q, o) for q, o in theirs if q != kicker and dist(o["position"], spot) < 21.0], key=lambda x: x[:2])
        for far, q, o in close[:1]:
            give("short", lambda k, p: near_him(k, p, o, 0.8) - 0.6 * air(p), q)
        # Somebody waits for the counter if the coach wants to counter, or if we need a goal and there is little time. Otherwise all help.
        minutes_left = game_state["ticks_remaining"] / max(1.0, tick + game_state["ticks_remaining"])
        lead = game_state["score"].get(team, 0) - game_state["score"].get(opp_team, 0)
        if (told(me_id, "won") > 0 or lead < 0 and minutes_left < 0.2) and not (lead > 0 and minutes_left < 0.15) or few and len(men) > 3:
            give("up", lambda q, p: p["speed"] - 0.3 * air(p) + {"ST": 6.0, "WG": 4.0}.get(line_of(q), 0.0) if p["role"] == "FWD" else -99.0)
        # The goal area belongs to the men who guard it: the near post, where most corners come in low, first. A forward who can head
        # stands there, he is the least used to marking.
        # The best of them stands where they want to head it, in the middle of the goal area: he has the ball in front of him, and they have to come through him.
        # A ball over everybody comes down at the far post, so one looks after that as well, if each of them still has his man.
        guards = ("post", "front", "back", "gate", "far") if zonal >= 0.8 else ("post", "far") if zonal < 0.3 else ("centre", "post", "far", "front", "back")
        spare_ = len(men) - len(out) - (len(men) > 5) - (0 if zonal >= 0.8 else len(coming))
        for job in guards[:2 if few else 9 if zonal >= 0.8 else max(2, spare_)]:
            if job == "post":
                give(job, lambda q, p: air(p) + (5.0 if p["role"] == "FWD" else 0.0))
            else:
                give(job, lambda q, p: air(p) * (1.0 if zonal > 0.3 else -0.3) - 0.05 * dist(p["position"], at(0.05, gy)))      # man to man the best headers are needed elsewhere
        # One waits in front of the box: the second ball is his, and he stops the shot from there. He need not be tall.
        if len(men) > 5:
            give("edge", lambda q, p: 0.4 * p["positioning"] + 0.4 * p["passing"] - 0.7 * air(p))
        # Everybody else takes a man, the best header the most dangerous one. In a zone they stand in the way of the runners.
        # Whoever waits outside for the second ball is watched as well, as long as there is somebody left for it.
        outside = sorted([(dist(o["position"], (own_x, gy)), q, o) for q, o in theirs if q != kicker and q not in [x[1] for x in coming + close[:1]] and adv(o["position"]) < 0.205], key=lambda x: x[:2])
        for _, q, o in coming:
            give("man", lambda k, p: 0.8 * min(air(p), air(o) + 2.0) + near_him(k, p, o, 1.0 if late else 0.35), q)
        if zonal < 0.3:
            # Man to man whoever is left helps with the best headers: one behind him, one in front of him.
            for _, q, o in coming[:max(0, len(men) - len(out) - len(outside[1:]))]:
                if P[q]["role"] != "GK":
                    give("ahead", lambda k, p: 0.5 * air(p) + near_him(k, p, o, 0.35), q)
        for _, q, o in outside[1:]:
            give("watch", lambda k, p: near_him(k, p, o, 0.5) - 0.4 * air(p), q)
        n = 0
        while len(out) < len(men):
            give("spare" + str(n), lambda q, p: air(p))
            n += 1
        return out

    def at_penalty(spot):
        """Where I wait for a penalty: at the edge of the area and the arc, ours and theirs by turns, everybody ready for the rebound. A few
        stay behind: two of us in case it is caught and thrown out, two forwards of theirs who wait for exactly that."""
        men = [(q, p) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK" and q != kicker]
        goal = opp_x if attacking else own_x
        out_ = -d if attacking else d
        few_ = max(1, len(men) // 4)
        if attacking:
            men.sort(key=lambda x: (-x[1]["shooting"] - 0.5 * x[1]["speed"], x[0]))
            rows = ((17.8, 10.0), (17.8, -10.0), (20.9, 3.5), (20.9, -3.5), (17.8, 15.0), (17.8, -15.0), (24.0, 0.0))
        else:
            men.sort(key=lambda x: (x[1]["role"] == "FWD", -air(x[1]), x[0]))
            rows = ((17.8, 7.7), (17.8, -7.7), (17.8, 12.4), (17.8, -12.4), (20.9, 0.0), (20.9, 1.8), (17.8, 17.0))
        n = [q for q, p in men].index(me_id) if me_id in [q for q, p in men] else 0
        if n >= len(men) - few_:
            k = n - len(men) + few_
            return (goal + out_ * (48.0 if attacking else 40.0), gy + (8.0 if k % 2 else -8.0))
        place = rows[min(n, len(rows) - 1)]
        return (goal + out_ * place[0], gy + place[1])

    def at_corner(spot):
        """Where I go before a corner, and how fast."""
        if tick - CORNER["seen"] > 3 or CORNER["spot"] != spot:
            CORNER.update({"since": tick, "plan": {}, "due": tick, "taker": None, "placed": None, "ready": None})
        CORNER.update({"seen": tick, "spot": spot, "ours": attacking, "away": kicker in P and not swings_in(P[kicker], spot)})
        if cid is not None and CORNER["placed"] is None:
            # The taker has the ball. He waits for those who are on their way into the box; that they stand is the sign for everybody.
            CORNER["ready"] = CORNER.get("ready") or tick
            going = [q for q, (job, whom) in CORNER["plan"].items() if job in ("spot", "far", "near", "keeper", "block")] if attacking else None
            there = settled(60.0, going) if attacking else 1.0 if cid in P and len([1 for o in opps if o["player_id"] != cid and o["role"] != "GK" and adv(o["position"]) < 0.2 and o["velocity"][0] ** 2 + o["velocity"][1] ** 2 > 0.05]) < 2 else 0.0
            if there > 0.75 or tick - CORNER["ready"] >= patience(26.0):
                CORNER["placed"], CORNER["due"] = tick, tick
        if tick >= CORNER["due"] or kicker != CORNER["taker"]:
            CORNER.update({"plan": corner_plan(spot, CORNER["plan"]), "due": tick + 10, "taker": kicker})
        return corner_place(spot, CORNER["placed"] is not None) if me_id in CORNER["plan"] else spot

    def corner_place(spot, runs, job=None):
        """The place that belongs to my job, or where the run for this `job` ends. `runs`: the taker is ready, the runs begin."""
        ends_, whom = job is not None, None
        if not ends_:
            job, whom = CORNER["plan"][me_id]
        side_ = 1.0 if spot[1] > gy else -1.0      # + is towards the taker
        goal = own_x if not CORNER["ours"] else opp_x
        in_ = d if not CORNER["ours"] else -d

        def there(deep, across):
            return (goal + in_ * deep, gy + side_ * across)

        gone = tick - (CORNER["placed"] or tick)      # ticks since the taker was ready
        if CORNER["ours"]:
            if job[:4] == "back":
                # Behind the attack: one keeps their nearest man company, from the goal side, the others cover the middle behind him.
                ups = sorted([(adv(o["position"]), o["position"]) for o in opps if o["role"] != "GK" and adv(o["position"]) < 0.62], reverse=True)
                n = int(job[4:])
                if n < len(ups):
                    return (ups[n][1][0] - d * 2.5, ups[n][1][1] + (gy - ups[n][1][1]) * 0.08)
                return there(30.0 + 7.0 * (n % 2) if not ups else W * (1.0 - ups[-1][0]) + 9.0, 8.0 - 14.0 * (n % 2) if not ups else 0.0)
            if job == "keeper":
                # Right in front of the keeper, on the side where the ball comes from: he has to get round him, and cannot see it well.
                k = ([o["position"] for o in opps if o["role"] == "GK"] or [there(1.5, 0.0)])[0]
                return (k[0] + in_ * 0.9, k[1] + side_ * 0.5)
            moves = ROUTINES[routine()[0]]
            shake = [1.6 * scatter(CORNER["since"] * 31 + n) - 0.8 for n in (1, 2)]      # never twice on the same blade of grass
            if job not in moves:
                deep, across = {"edge": (20.5, -2.5), "short": (21.5, 12.5), "second": (14.0, 23.0)}.get(job, (21.5, -10.0))
                start = end = (deep + shake[0], across + shake[1])
            else:
                start, end = moves[job]
                start = (start[0] + shake[0], start[1] + shake[1])
                if end is None:
                    # He does not want the ball. Whoever could stop the best header has to go round him: his marker, or the man who guards that place.
                    best_ = [q for q, x in CORNER["plan"].items() if x[0] == "spot"]
                    goes_, them_ = there(moves["spot"][1][0], moves["spot"][1][1]), [o["position"] for o in opps if o["role"] != "GK"]
                    from_ = P[best_[0]]["position"] if best_ else goes_
                    foe = min(them_, key=lambda o: dist(o, from_)) if them_ else goes_
                    if dist(foe, from_) > 3.0:
                        foe = min(them_, key=lambda o: dist(o, goes_))
                    m = dist(foe, goes_) + 0.1
                    end = (abs(foe[0] + (goes_[0] - foe[0]) / m * 0.9 - goal), (foe[1] + (goes_[1] - foe[1]) / m * 0.9 - gy) * side_)
            if job == "short" and brief():
                # He comes close to the taker: they have to stay 9 m from the ball, so he has room whoever comes with him, and they
                # are two against one. The second one waits behind them: there he can cross, and if two come out he is alone.
                return (spot[0] - d * 5.0, spot[1] + (gy - spot[1]) * 0.09)
            if CORNER["away"] and job in moves and job != "block":
                end = (end[0] + 1.8, end[1])        # it turns away from the goal: they meet it further out
            # He sets out so that he is there when the ball is: it is struck 0.7 s after the sign, and flies for a second and a half.
            way = dist(start, end)
            place = end if ends_ or runs and gone >= 21.0 - 10.0 * (way / 6.6 + 0.55) else start
            return there(place[0], place[1])
        if job in ("man", "ahead", "short") and whom in P:
            o = P[whom]
            t, v = o["position"], o["velocity"]
            if job == "short":
                # between him and the goal, as near as the Laws allow
                m = dist(t, (own_x, gy)) + 0.1
                return (t[0] + (own_x - t[0]) / m * 3.0, t[1] + (gy - t[1]) / m * 3.0) if dist(t, spot) < 22.0 else there(12.0, 17.0)
            if adv(t) > 0.24:
                return there(9.0, 1.0 - 0.25 * (gy - t[1]) * side_)      # he is not here yet: wait for him where he will come
            # He touches him nearly, between him and the goal, and sees the ball as well: half a step to its side.
            m = dist(t, (own_x, gy)) + 0.1
            if job == "ahead":
                m = dist(t, spot) + 0.1
                return (t[0] + 3.0 * v[0] + (spot[0] - t[0]) / m * 1.0, t[1] + 3.0 * v[1] + (spot[1] - t[1]) / m * 1.0)
            gap = min(0.9, 0.5 * m)
            return (t[0] + 3.0 * v[0] + (own_x - t[0]) / m * gap, t[1] + 3.0 * v[1] + (gy - t[1]) / m * gap + side_ * 0.4)
        if job in ("edge", "watch"):
            # Near enough to be there when the ball comes to him, and in the way of the shot.
            them = sorted([(dist(o["position"], (own_x, gy)), o["position"]) for o in opps if o["player_id"] == whom or whom is None and 0.155 < adv(o["position"]) < 0.27 and abs(o["position"][1] - gy) < 15.0])
            if them and adv(them[0][1]) < 0.3:
                m, t = them[0]
                if adv(t) > 0.18:
                    # He waits far out. Not so close to him: the second ball comes down between them, and the shot has to pass here.
                    return at(0.17, gy + (t[1] - gy) * 0.75)
                return (t[0] + (own_x - t[0]) / m * 2.6, t[1] + (gy - t[1]) / m * 2.6)
        places = {"centre": (5.4, -0.6), "post": (4.0, 5.2), "front": (5.0, 1.8), "back": (5.2, -2.2), "gate": (5.0, 3.4) if T["corner_zonal"] > 0.8 else (5.0, 0.0), "far": (5.6, -5.0) if T["corner_zonal"] > 0.8 else (5.4, -4.2), "edge": (17.0, 2.0),
                  "spare0": (9.0, 3.5), "spare1": (9.0, -1.0), "spare2": (9.5, -5.0), "up": (min(48.0, W * 0.45), -6.0), "short": (12.0, 17.0), "man": (8.5, 1.0)}
        place = places.get(job, (14.0, -3.0))
        return there(place[0], place[1])

    def in_time(t):
        """To his place for a corner: a run if the way is long, a walk if there is time, but there before the ball comes."""
        left = max(1.0, 0.1 * (CORNER["since"] + 62 - tick))       # the taker waits for him
        return go(t, max(0.22, min(1.0, 1.1 * dist(pos, t) / (left * top(player_state)))))

    def past_him(t):
        """Towards `t`, but not into the man who stands in the way: past him on the shorter side, as everybody does who wants to lose his marker."""
        m = dist(pos, t) + 0.01
        ux, uy = (t[0] - pos[0]) / m, (t[1] - pos[1]) / m
        for o in sorted([p["position"] for q, p in P.items() if q != me_id], key=lambda o: dist(o, pos)):
            s, l = (o[0] - pos[0]) * ux + (o[1] - pos[1]) * uy, (o[1] - pos[1]) * ux - (o[0] - pos[0]) * uy
            if s > 1.9 or m < 2.0:
                break
            if s > 0.1 and abs(l) < 0.75:
                k = -1.0 if l > 0.0 or l == 0.0 and idx % 2 else 1.0
                return (pos[0] + 2.0 * (ux * s - k * uy * (1.0 - k * l)), pos[1] + 2.0 * (uy * s + k * ux * (1.0 - k * l)))
        return t

    def after_corner():
        """The corner is in the air, or has just been played: finish the run, stay with the man, then out together. None: play on as always."""
        job, whom = CORNER["plan"][me_id]
        gone = tick - CORNER["seen"]
        high = cid is None and ball["height"] > 0.6
        if high:
            PUSH[0] = ALL       # now every step counts
        if CORNER["ours"]:
            if not attacking or gone > (40 if cid is not None else 24) or job[:4] == "back" and gone > 12:
                return None
            if cid is not None:
                # Played short: in the box they wait for the cross, level with the last defender.
                if own_ball and cid != me_id and ba > 0.84 and abs(bp[1] - gy) > 13.0 and job in ("near", "spot", "far", "late", "block", "keeper"):
                    t = corner_place(CORNER["spot"], False)
                    return shift(at(min(adv(t), off - 0.005), t[1]))
                if own_ball and cid != me_id and job == "second" and gone < 25:
                    return stroll(corner_place(CORNER["spot"], False))      # behind the two at the flag, for whoever has it there
                return None
            if job == "short" and ball["height"] < 0.6 and dist(pos, bp) < 9.0:
                # It is for him. He lets it come: a step towards it is a step towards the line.
                return Hold() if [1 for x, y, z in path if dist(pos, (x, y)) < 1.0] else None
            t = corner_place(CORNER["spot"], True)
            if job in ("edge", "short", "second", "wide") or job[:4] == "back":
                return stroll(t)
            # Where does it come down to his head? If that is near where he is going anyway, there he goes.
            falls = [(x, y) for n, (x, y, z) in enumerate(path) if n > 1 and z < 2.3 and path[n - 1][2] > z]
            # Two go for it. The others would only be in their way: they end their run, and one of them has the ball that is flicked on.
            if falls and dist(t, falls[0]) < 5.0 and job != "keeper" and len([1 for q, p in mates if dist(p["position"], falls[0]) < dist(pos, falls[0])]) < 2:
                t = falls[0]
            return go(past_him(t), 1.0) if dist(pos, t) > 0.8 else Hold()
        if attacking or gone > 60:
            return None
        if gone > 9 and job not in ("man", "ahead", "edge", "short", "up"):
            # The ball has been played, his place is empty grass now. Is somebody free next to him? He takes him, the nearest of those who
            # guarded a place.
            guards_ = [(q, P[q]["position"]) for q, x in CORNER["plan"].items() if x[0] not in ("man", "ahead", "edge", "short", "up") and q in P]
            for o in sorted([o["position"] for o in opps if o["role"] != "GK" and o["player_id"] != cid and adv(o["position"]) < 0.2], key=lambda o: dist(o, (own_x, gy))):
                if min([dist(p["position"], o) for q, p in P.items() if p["team"] == team and p["role"] != "GK" and q not in [g[0] for g in guards_]] or [99.0]) > 3.0 and guards_:
                    who = min(guards_, key=lambda g: (dist(g[1], o), g[0]))
                    guards_.remove(who)
                    if who[0] == me_id and 1.6 < dist(pos, o) < 12.0:
                        m = dist(o, (own_x, gy)) + 0.1
                        return go((o[0] + (own_x - o[0]) / m * 1.2, o[1] + (gy - o[1]) / m * 1.2), 0.9)
        if high and ba < 0.2 and gone < 26 or cid is None and ba < 0.12 and gone < 26:
            if job == "man" and whom in P and P[whom]["velocity"][0] ** 2 + P[whom]["velocity"][1] ** 2 < 0.02:
                # His man stands, perhaps only to be in the way. Somebody runs past them whose marker is held up? They swap.
                loose_ = [o["position"] for o in opps if o["role"] != "GK" and o["player_id"] != whom and -o["velocity"][0] * d > 0.25 and dist(o["position"], pos) < 4.0
                          and not [1 for q, p in mates if dist(p["position"], o["position"]) < 1.6]]
                if loose_:
                    o = min(loose_, key=lambda o: dist(o, pos))
                    return go((o[0] - d * 1.2, o[1] + (gy - o[1]) * 0.15), 1.0)
            # Nobody looks after the ball alone: his man starts now, and he goes with him, between him and the goal.
            t = corner_place(CORNER["spot"], True)
            if job == "man" and whom in P and dist(P[whom]["position"], (own_x, gy)) > 24.0:
                return None
            falls = [(x, y) for n, (x, y, z) in enumerate(path) if n > 1 and z < 2.3 and path[n - 1][2] > z]
            if job in ("edge", "watch") and falls and adv(falls[0]) < 0.13:
                # He sees where it comes down. From there it is headed out, to the middle or to that side: he is on his way already.
                t = at(adv(falls[0]) + 0.085, falls[0][1] + (gy - falls[0][1]) * 0.4)
                return go(t, 0.5) if dist(pos, t) > 0.8 else Hold()
            return go(t, 1.0 if job in ("man", "ahead") and dist(pos, t) > 1.0 else min(1.0, 0.2 + 0.15 * dist(pos, t))) if dist(pos, t) > 0.5 else Hold()
        if job == "up" or not 0.15 < ba < 0.45:
            return None
        # It is out: everybody leaves the goal area at once, or whoever stays plays them all onside. The nearest two go to the ball.
        if len([1 for q, p in mates if p["role"] != "GK" and dist(p["position"], bp) < dist(pos, bp)]) < 2:
            return None
        line_ = min(ba - 0.045, 0.21)
        if adv(pos) > line_ - 0.015:
            return None
        return go(at(line_ + 0.02, pos[1] + (home[1] - pos[1]) * 0.3), 0.9)

    def shoots_it(spot):
        """Do we shoot this free kick at goal? Mostly from the middle just outside the box, hardly ever from 30 m, and more often with a man who can.

        In the Premier League of today a fifth of the free kicks in the last third is shot.
        """
        man = P.get(kicker) or player_state
        away, aside = dist(spot, (opp_x, gy)), abs(spot[1] - gy)
        if adv(spot) < 0.6 or away > 32.0 or away < 15.0:
            return False
        good = max(man["shooting"], man.get("skill", 10) - 1.0)
        likes = 1.15 - 0.09 * max(0.0, away - 21.0) - 0.07 * max(0.0, aside - 5.0) + 0.07 * (good - 15.0)
        return scatter(int(spot[0] * 131) + int(spot[1] * 7919)) < likes

    def into_the_box(spot):
        """Is our free kick at `spot` one for the box? Too far for a shot or from the side, near enough for a ball to the heads."""
        return attacking and adv(spot) > 0.6 and 19.0 < dist(spot, (opp_x, gy)) < 45.0 and abs(spot[1] - cy) < H * 0.47

    def box_runs(spot):
        """Our free kick into the box: {id: job}. Everybody works out the same. The best headers go for the places, one shoots what comes out."""
        if tick - RUNS["seen"] > 3 or RUNS["spot"] != spot:
            RUNS.update({"plan": {}, "due": tick, "ready": None, "sign": None})
        RUNS.update({"seen": tick, "spot": spot})
        if tick >= RUNS["due"]:
            before, men = RUNS["plan"], []
            for q, p in mates + [(me_id, player_state)]:
                n = int(q.split("_")[-1])
                if n and q != kicker and n < len(S):
                    men.append((air(p) + {"ST": 3.0, "CB": 2.0, "FB": -4.0, "WB": -4.0, "DM": -3.0}.get(S[n][0], 0.0) + 4.0 * (before.get(q, "edge") != "edge"), q))
            men = [q for _, q in sorted(men, reverse=True)]
            box = max(1, min(5 if abs(spot[1] - gy) > 13.0 else 4, len(men) - 4))
            plan = dict(zip(men[:box], ("middle", "far", "near", "late", "second")))
            if len(men) > box + 2:
                plan[max(men[box:], key=lambda q: (P[q]["shooting"] - 0.15 * dist(P[q]["position"], at(0.8, gy)), q))] = "edge"
            rest_ = [q for q in men[box:] if q not in plan and dist(P[q]["position"], spot) < 30.0]
            if len(men) > box + 3 and rest_ and dist(spot, (opp_x, gy)) < 32.0 and abs(spot[1] - gy) < 17.0:
                # Two stand over it, and nobody knows who strikes it. The other one runs over the ball first.
                plan[max(rest_, key=lambda q: (P[q]["passing"] + P[q]["shooting"] + 4.0 * (P[q].get("foot", "right") != (P.get(kicker) or player_state).get("foot", "right")) - 0.3 * dist(P[q]["position"], spot), q))] = "over"
            RUNS["plan"], RUNS["due"] = plan, tick + 10
        if cid is not None and cid == kicker and RUNS["sign"] is None:
            # They have lined up: now the taker starts his run-up, and they start theirs with him.
            RUNS["ready"] = RUNS["ready"] or tick
            if tick - RUNS["ready"] >= patience(26.0) or tick - RUNS["ready"] >= 3 and settled(60.0, [q for q, job in RUNS["plan"].items() if job != "edge"]) >= 0.75:
                RUNS["sign"] = tick
        return RUNS["plan"]

    def box_place(spot, job, end):
        """Where the run for this job starts, level with their last man, and where it ends: in front of the goal, all at different places."""
        side_ = 1.0 if spot[1] > gy else -1.0
        if job == "over":
            return (spot[0] + d * 7.0, spot[1] - side_ * 4.0) if end else (spot[0] - d * 2.2, spot[1] + side_ * 1.8)
        line_ = max(11.0, (1.0 - off) * W + 0.8) + 1.5        # two metres behind it: so he is in full run when it is struck, and still onside
        deep, across = {"near": (6.0, 4.0), "middle": (7.5, 0.3), "far": (7.5, -5.5), "late": (10.5, 1.5), "second": (9.5, -3.0), "edge": (20.0, -1.0)}[job]
        if not end and job != "edge":
            # from the outside in, and the late one from behind the others
            deep, across = line_ + (2.2 if job == "late" else 0.0), {"near": 6.5, "middle": 2.0, "far": -3.5, "late": -1.0, "second": -7.0}[job]
        t = (opp_x - d * deep, gy + side_ * across)
        return t if end or job == "edge" else beside_the_wall(t, spot, opp_x, 2.2 + {"near": 0.0, "middle": 1.4, "far": 0.4, "late": 2.8, "second": 1.6}[job])

    def against_free_kick(spot):
        """Where I stand against a free kick near our goal: in the wall, or in the line in front of the goal with a man each.

        Tracking data of real matches: nine or ten men are back, seven or eight of them in a line 12 to 15 m from the goal,
        a metre from the man they mark. The line decides who is offside, so nobody stands behind it.
        """
        men = wall(spot)
        deep, away = abs(spot[0] - own_x), dist(spot, (own_x, gy))
        row = max(5.0, min(14.5, 3.0 + 0.36 * away, deep - 1.0))
        if away > 36.0 and len([1 for o in opps if o["role"] != "GK" and adv(o["position"]) < 0.21]) < 3:
            row = min(18.5, deep - 6.0)       # nobody waits for a cross: they play it short, and there is no reason to stand so deep
        left = [(q, p) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK" and q not in men]
        ahead = [x for x in left if S[int(x[0].split("_")[-1])][0] == "ST"] or [x for x in left if x[1]["role"] == "FWD"]
        if ahead:
            out = max(ahead, key=lambda x: (x[1]["speed"], x[0]))[0]      # the quickest forward stays out for the break
            if out == me_id:
                return at(max(26.0, row + 12.0) / W, gy + (spot[1] - gy) * 0.4)
            left = [x for x in left if x[0] != out]
        near = 1.0 if spot[1] > gy else -1.0
        taken = []
        for o in sorted([o for o in opos if adv(o) * W < row + 9.0 and abs(o[1] - gy) < 23.0 and dist(o, spot) > 7.0], key=lambda o: dist(o, (own_x, gy))):
            if left:
                who = min(left, key=lambda x: (dist(x[1]["position"], o), x[0]))[0]
                y = o[1] + 0.6 * (1.0 if gy > o[1] else -1.0)
                if who == me_id:
                    return at(row / W, y)
                taken.append(y)
                left = [x for x in left if x[0] != who]
        # the others close the gaps, from the near post on; the last one waits for the second ball
        spots = [gy + near * y for y in (6.0, 2.0, -2.0, -6.0, 10.0, -10.0)]
        for y in [y for y in spots if not [1 for t in taken if abs(t - y) < 1.8]][:max(0, len(left) - 1)]:
            who = min(left, key=lambda x: (dist(x[1]["position"], at(row / W, y)), x[0]))[0]
            if who == me_id:
                return at(row / W, y)
            left = [x for x in left if x[0] != who]
        return at((row + 7.0) / W, gy + near * 3.0)

    def soon_at():
        """A loose ball near our goal: (in how many seconds, where) one of them can head or shoot it, or None. Seconds 0: it can be any moment.

        The keeper does not look where the ball is now but where the next kick will come from: there he has to stand against, before it is made.
        """
        if max([z for x, y, z in path[:9]]) > 1.6:
            for n, (x, y, z) in enumerate(path):
                if n and z < 2.5 and path[n - 1][2] > z and adv((x, y)) < 0.17 and abs(y - gy) < 15.0 and min([dist(o["position"], (x, y)) for o in opps] or [99.0]) < 1.0 + 1.1 * n:
                    return 0.2 * n, (x, y)
            return None
        k, spot = min([reach(o["position"], 0.1 * top(o)) for o in opps if o["role"] != "GK"] or [(99, bp)], key=lambda x: x[0])
        ours_ = min([reach(p["position"], 0.1 * top(p))[0] for q, p in mates] or [99])
        return (0.1 * k, spot) if k < ours_ + 3 and k < 15 and adv(spot) < 0.15 and abs(spot[1] - gy) < 13.0 else None

    def keeper_place(bp=bp, ba=ba):
        """Where the keeper waits. What can the man on the ball do next: play somebody through, cross, or shoot?

        The places are those of keepers in tracking data of real matches. `bp`: where the ball is, or will be when it is played next.
        """
        if restart is not None and restart["type"] == "free_kick" and restart["team"] != team and dist(restart["spot"], (own_x, gy)) < 30.0 and abs(restart["spot"][1] - gy) < 16.0:
            # The wall has the near half of the goal. The other half is his, but no further over than he can still get back.
            return (own_x + d * 1.3, gy - (1.0 if restart["spot"][1] > gy else -1.0) * 0.8)
        k = max(0.0, min(5.99, (ba - 0.07) * 7.0))
        far = KEEPER[attacking]
        deep, wide = max(1.0, abs(bp[0] - own_x)), abs(bp[1] - gy)
        side_ = 1.0 if bp[1] > gy else -1.0
        if ba > 0.25:
            # Far away: the space behind his back line is his, the more of it the higher they stand.
            out = (far[int(k)] + (far[int(k) + 1] - far[int(k)]) * (k - int(k))) * (0.7 + 0.6 * T["line"]) * T["sweep"]
            return (own_x + d * out, gy + side_ * min(1.9, wide * out / deep))
        if wide > 13.0:
            # From there comes a cross, and he has to get to any place in front of the goal: nearly in the middle, close to his line.
            # The nearer their man is to goal and goal line, the more it can be a shot or a hard ball to the near post; and if
            # nobody waits in the middle, there is nothing else to guard.
            inside = [o for o in opps if o["role"] != "GK" and o["player_id"] != cid and adv(o["position"]) < 0.2 and abs(o["position"][1] - gy) < 11.0]
            post = 1.5 * max(0.0, min(1.0, (24.0 - wide) / 7.0)) * max(0.0, 1.0 - deep / 40.0) + (0.0 if inside else 0.5)
            return (own_x + d * (1.3 + 0.055 * deep), gy + side_ * min(2.9, 1.3 + post))
        # In front of the goal: he can shoot. The keeper stands on the line from the ball to the goal. With his men in the way he
        # stays back, where he has time to see the ball; who is through alone he meets, to make the goal small.
        out = 1.4 + 0.055 * deep
        if cid in P and P[cid]["team"] != team:
            to_goal = dist(bp, (own_x, gy))
            helpers = [1 for q, p in mates if dist(p["position"], (own_x, gy)) < to_goal and abs((p["position"][1] - gy) * deep - (bp[1] - gy) * abs(p["position"][0] - own_x)) < 2.5 * deep or dist(p["position"], bp) < 1.8]
            if not helpers:
                out = max(out, min(0.42 * deep, deep - 4.0, 7.0))
        return (own_x + d * out, gy + (bp[1] - gy) * min(1.0, out / deep))

    def down_the_line(spot):
        """Their throw-in or free kick near the touchline. All markers stand on the inside, towards our goal, and so the way down the line
        is open. One man shuts it, 10 m down the line; if somebody of theirs waits down there his marker stands goal side of him and on the
        outside, however far down he is, for there is no offside and he will start the moment it is thrown.
        Returns (where, their man there); (None, None) if the ball is not near the line."""
        line_ = 0.0 if spot[1] < cy else H
        if attacking or abs(spot[1] - line_) > 16.0 or not 0.2 < adv(spot) < 0.9:
            return None, None
        into = 1.0 if line_ == 0.0 else -1.0
        t = (spot[0] - d * 10.0, line_ + into * 4.0)
        there = [o["position"] for o in opps if o["role"] != "GK" and 4.0 < (spot[0] - o["position"][0]) * d < 22.0 and abs(o["position"][1] - line_) < 11.0]
        if not there:
            return t, None
        o = max(there, key=lambda o: (spot[0] - o[0]) * d)
        return (o[0] - d * 2.2, line_ + into * max(2.5, min(8.0, abs(o[1] - line_) - 0.7))), o

    def guards(t):
        """He is the one who shuts the line."""
        GUARD[0], GUARD[1] = tick, t
        return t, 0.18 + 0.035 * dist(pos, t)

    def comes_for_it():
        """A high ball comes down in front of his goal: where he meets it with his arms up, or None and he stays on his line.

        He comes only for a ball that is his: he has to be there before their men can head it, and the more stand around the spot the
        surer he must be. Half-way is the worst place for a keeper. How well he judges that is a matter of his decisions.
        """
        hands = 1.17 * player_state["height_cm"] / 100.0 + 0.1 + 0.025 * player_state["jumping"]
        brave = 0.35 * (T["sweep"] - 1.0) + 0.02 * (player_state["save"] + player_state["jumping"] - 28.0)
        wrong_ = 0.03 * (20.0 - decisions) * (2.0 * dice(970) - 1.0)
        # Somebody else may head it on its way, before it is where he could have it: then he would only meet an empty place, with his goal behind him.
        before_ = [(0.2 * n, (x, y)) for n, (x, y, z) in enumerate(path) if z < 2.55 and adv((x, y)) < 0.2]
        head_ = min([t for t, at_ in before_ for q, p in P.items() if p["role"] != "GK" and dist((p["position"][0] + 3.0 * p["velocity"][0], p["position"][1] + 3.0 * p["velocity"][1]), at_) - 0.8 < 5.5 * max(0.0, t - 0.25)] or [99.0])
        steps_ = [(n, k, path[n], path[n + 1]) for n in range(len(path) - 1) if min(path[n][2], path[n + 1][2]) < hands and max(path[n][2], path[n + 1][2]) > 1.3 for k in (0.0, 0.25, 0.5, 0.75)]
        lands_ = min([0.2 * n for n, (x, y, z) in enumerate(path) if z < 0.5 and n > 2] or [99.0])
        for n, k, a_, b_ in steps_:
            x, y, z = [a_[i] + k * (b_[i] - a_[i]) for i in (0, 1, 2)]
            when = 0.2 * (n + k)
            if tick - CLAIM[0] < 3 and dist((x, y), CLAIM[1]) > 0.7:
                continue        # he has made up his mind where he takes it, and does not change it with every step
            if z > hands or z < 1.3 or adv((x, y)) > 0.105 or adv((x, y)) < 0.003 or abs(y - gy) > 10.5:
                continue
            # His hands reach a metre; to get going takes him half a second, unless he runs already.
            way_ = max(0.0, dist(pos, (x, y)) - 0.8)
            mine = way_ / 5.4 + min(0.45, 0.45 * way_) * (0.3 if tick - CLAIM[0] < 3 else 1.0) + 0.1
            if way_ > 0.5:
                # Every man between him and the ball costs him time: that is what they stand there for.
                mine += 0.3 * len([1 for q, p in P.items() if q != me_id and dist(p["position"], pos) + dist(p["position"], (x, y)) < dist(pos, (x, y)) + 0.35 and dist(p["position"], (x, y)) > 0.8])
            if mine > when + 0.1 or when > lands_ or head_ < when - (0.05 if tick - CLAIM[0] > 2 else 0.12):
                continue
            theirs = min([max(0.0, dist((o["position"][0] + 3.0 * o["velocity"][0], o["position"][1] + 3.0 * o["velocity"][1]), (x, y)) - 0.7) / 6.0 for o in opps if o["role"] != "GK"] or [9.0])
            crowd_ = len([1 for q, p in P.items() if q != me_id and dist(p["position"], (x, y)) < 2.5])
            # Lower than a header it is a race; higher up it is his alone if he gets through.
            sure = (0.5 if z > 2.35 else 0.0) + 0.5 * min(1.0, theirs - when + 0.3) + 0.4 * min(0.6, when - mine) - 0.09 * crowd_ - 0.12 * max(0.0, abs(x - own_x) - 5.5) - 0.1 * max(0.0, abs(y - gy) - 5.0) + brave + wrong_
            if sure > (0.2 if tick - CLAIM[0] > 2 else -0.15):       # once on his way he goes on, unless it is no longer his
                if tick - CLAIM[0] > 2:
                    CLAIM[1] = (x, y)
                CLAIM[0] = tick
                return CLAIM[1]
        return None

    def throws(p):
        """How far he throws, in metres: an ordinary man 23, the few who can do it 30."""
        return 12.1 + 0.92 * p["strength"]

    def hurler(spot):
        """Who throws it long into the box, or None: the man the coach has named, else the strongest who is not wanted in there. It has to reach
        the near post, or it is only a ball given away."""
        named = [me_id[:7] + str(n) for n in TAKERS.get("throw_in", ()) if me_id[:7] + str(n) in P and dist(P[me_id[:7] + str(n)]["position"], spot) < 55.0]
        able = named[:1] or [q for _, q in sorted([(-throws(p), q) for q, p in mates + [(me_id, player_state)]
                                                  if p["role"] != "GK" and S[min(int(q.split("_")[-1]), len(S) - 1)][0] not in ("CB", "ST") and dist(p["position"], spot) < 45.0])][:1]
        return able[0] if able and throws(P[able[0]]) > max(24.0, abs(opp_x - spot[0]) * 0.9) else None

    def hurls(spot):
        """Does our throw-in from `spot` go long into the box, like a corner? If the coach wants it and somebody can."""
        return told(me_id, "hurl") > 0 and adv(spot) > 0.76 and hurler(spot) is not None

    def box_throw(spot, end=True):
        """Who waits where for the long throw: {id: place}. The best in the air comes to meet it and heads it on, the others are where it comes
        down then; one waits for the second ball, one can have it short, and the rest look after those they have left up. `end`: where they are when it comes down."""
        near, out = 1.0 if spot[1] > gy else -1.0, {}
        left = {q: p for q, p in mates + [(me_id, player_state)] if p["role"] != "GK" and q != kicker}
        deep = max(5.5, min(12.0, 0.5 * abs(opp_x - spot[0])))
        reach_ = throws(P[kicker]) - 1.5 if kicker in P else 25.0       # he can meet it only as far as it flies
        jobs = [(deep, max(8.5, abs(spot[1] - gy) - (max(0.0, reach_ ** 2 - (abs(opp_x - spot[0]) - deep) ** 2)) ** 0.5)), (7.5, 1.0), (5.5, -4.5), (3.4, 2.5)]
        if not end:
            jobs = [(jobs[0][0] + 1.5, jobs[0][1] - 5.0), (11.5, -3.0), (9.5, -7.5), (3.4, 2.5)]      # they come from behind, with a run
        for n, (x, y) in enumerate(jobs):
            if len(left) > 5 - (n > 2):
                who = max([(air(p) + (2.5 if S[min(int(q.split("_")[-1]), len(S) - 1)][0] in ("CB", "ST") else 0.0), q) for q, p in left.items()])[1]
                out[who] = at(1.0 - x / W, gy + near * y)
                del left[who]
        for x, y, score in ((18.0, 3.0, lambda p: p["shooting"] + 0.3 * p["skill"]), (abs(opp_x - spot[0]) + 5.0, 24.0, lambda p: p["passing"] - 0.1 * air(p))):
            if len(left) > 2:
                who = max([(score(p), q) for q, p in left.items()])[1]
                out[who] = at(1.0 - x / W, gy + near * y)
                del left[who]
        up = sorted([o["position"] for o in opps if o["role"] != "GK" and adv(o["position"]) < 0.62], key=lambda o: adv(o))
        for n, q in enumerate(sorted(left, key=lambda q: (P[q]["position"][1], q))):
            out[q] = at(0.55 if n < 2 else 0.7, gy + (n - 0.5) * 12.0 * (1.0 if n < 2 else 0.0)) if n >= len(up) else (up[n][0] - d * 2.5, up[n][1])
        return out

    def at_throw(spot):
        """Where I go at a throw-in at `spot`, and how fast (None: now he runs); None: nothing special. Everybody works out the same places.

        Tracking data of real matches: the nearest four are 9, 13, 17 and 22 m away, each with a man some 3 m from him.
        """
        infield = 1.0 if spot[1] < cy else -1.0
        if not attacking:
            left = [(q, p["position"]) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK"]
            shut_, him_ = down_the_line(spot)
            for o in ([shut_] if shut_ is not None and him_ is None else []) + sorted([p["position"] for q, p in P.items() if p["team"] != team and q != kicker and dist(p["position"], spot) < 23.0], key=lambda o: dist(o, spot))[:5]:
                if not left:
                    break       # a small side: everybody has somebody already
                who = min(left, key=lambda x: (dist(x[1], o) + (8.0 if S[int(x[0].split("_")[-1])][0] == "CB" and adv(o) > 0.35 else 0.0), x[0]))
                left = [x for x in left if x is not who]
                if who[0] == me_id and dist(pos, o) < 27.0:
                    if o == him_ or o == shut_:
                        return guards(shut_)
                    m = dist(o, (own_x, gy)) + 0.1
                    t = (o[0] + (own_x - o[0]) / m * 2.4, o[1] + (gy - o[1]) / m * 2.4)
                    return t, 0.18 + 0.035 * dist(pos, t)
            if adv(spot) < 0.22:
                # So near our goal a throw is half a corner. Whoever has nobody at the line looks in front of the goal: is one of them
                # free there? If not, the way to the near post, the middle and the edge of the box need somebody, in this order.
                near = 1.0 if spot[1] > gy else -1.0
                men = [x for x in left if S[int(x[0].split("_")[-1])][0] != "ST"]
                for o in sorted([o["position"] for o in opps if o["role"] != "GK" and dist(o["position"], spot) >= 23.0 and adv(o["position"]) < 0.2], key=lambda o: dist(o, (own_x, gy))):
                    m = dist(o, (own_x, gy)) + 0.1
                    if men:
                        who = min(men, key=lambda x: (dist(x[1], o), x[0]))
                        men = [x for x in men if x is not who]
                        if who[0] == me_id:
                            t = (o[0] + (own_x - o[0]) / m * 1.3, o[1] + (gy - o[1]) / m * 1.3)
                            return t, 0.18 + 0.035 * dist(pos, t)
                # No deeper than they have to be, or they play the others onside; the back line in front of the goal, the midfield at the edge.
                row = max(0.065, 0.65 * adv(spot))
                for n, t in enumerate((at(row, gy + near * 5.0), at(row + 0.01, gy - near * 1.0), at(row + 0.08, gy + near * 6.0), at(row + 0.015, gy - near * 7.0))):
                    if men:
                        who = min(men, key=lambda x: (dist(x[1], t) + (8.0 if (P[x[0]]["role"] == "DEF") == (n == 2) else 0.0), x[0]))
                        men = [x for x in men if x is not who]
                        if who[0] == me_id:
                            return t, 0.18 + 0.03 * dist(pos, t)
            else:
                # They throw it into this corner of the pitch and nowhere else: one more than they have there, behind the markers.
                t = (spot[0] - d * 9.0, spot[1] + infield * 11.0)
                men = [x for x in left if S[int(x[0].split("_")[-1])][0] not in ("CB", "ST") and dist(x[1], t) < 25.0]
                if men and min(men, key=lambda x: (dist(x[1], t), x[0]))[0] == me_id:
                    return t, 0.18 + 0.03 * dist(pos, t)
            return None
        if tick - THROW["seen"] > 3 or THROW["spot"] != spot:
            THROW.update({"spot": spot, "who": {}, "sign": None, "ready": None, "move": None, "box": None})
        THROW["seen"] = tick
        if cid is not None and cid == kicker:
            # He has the ball in his hands. They stand: that is the sign. What they run is over after a second and a half; then they try something else.
            THROW["ready"] = THROW["ready"] or tick
            if THROW["sign"] is None and (settled(22.0) > 0.7 or tick - THROW["ready"] >= patience(14.0)) or THROW["sign"] is not None and tick - THROW["sign"] > 16:
                THROW["sign"] = tick
                direct_, luck = told(kicker, "direct") - 0.5, scatter(tick * 7919 + int(spot[0] * 131))
                line_ = max(0.08, (0.35 if ba < 0.35 else 0.18) + 0.35 * direct_)
                THROW["move"] = "line" if luck < line_ else "short" if luck < line_ + 0.55 * (1.0 - line_) else "swap"
        runs_ = THROWS[THROW["move"]][0] if THROW["sign"] is not None else (None, None, None, None)
        left = [(q, p["position"], S[int(q.split("_")[-1])][0]) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK" and q != kicker and int(q.split("_")[-1]) < len(S)]
        for k, (ahead_, inside) in enumerate(AROUND_THROW[0 if ba < 0.35 else 1 if ba < 0.68 else 2]):
            t = (max(2.0, min(W - 2.0, spot[0] + d * ahead_)), spot[1] + infield * inside)
            if not left:
                break
            # the forwards go down the line, the others come short or stay behind the ball
            who = [x for x in left if x[0] == THROW["who"].get(k)] if THROW["sign"] is not None else None      # from now on everybody keeps his job
            who = who[0] if who else min(left, key=lambda x: (dist(x[1], t) + (0.0 if x[2] in (("WG", "ST", "WM", "AM") if k == 1 else ("DM", "CB", "CM", "FB", "WB") if k == 2 else ("CM", "AM", "WG", "WM", "DM", "FB")) else 14.0), x[0]))
            left = [x for x in left if x is not who]
            THROW["who"][k] = who[0]
            if who[0] == me_id:
                if runs_[k] is not None:
                    return (max(2.0, min(W - 2.0, spot[0] + d * runs_[k][0])), spot[1] + infield * runs_[k][1]), None
                if dist(pos, t) < 6.0 and THROW["sign"] is None:
                    # there: he gets away from his marker, now to one side, now to the other
                    close = min(opos, key=lambda o: dist(o, pos)) if opos else t
                    m = dist(close, pos) + 0.1
                    # One after the other, or nobody knows whom to look at: the rest stand and watch.
                    step = 4.5 if m < 5.0 and (tick // 11 + k) % 4 == 0 else 0.0
                    if not step:
                        return (t, 0.3) if dist(pos, t) > 1.5 else (pos, 0.2)
                    turn = 0.8 if (tick // 9 + idx) % 2 else -0.8
                    ux, uy = (pos[0] - close[0]) / m, (pos[1] - close[1]) / m
                    t = (0.5 * (t[0] + pos[0]) + step * (ux - turn * uy), 0.5 * (t[1] + pos[1]) + step * (uy + turn * ux))
                    t = (max(1.0, min(W - 1.0, t[0])), max(2.0, min(H - 2.0, t[1])))
                    return t, 0.75
                return t, 0.2 + 0.035 * dist(pos, t)
        return None

    def throw():
        """The throw-in: he waits a moment until somebody is free, then throws to him; near the goal a strong man throws it into the box."""
        held = waiting()
        at_throw(restart["spot"])       # he knows as well what they are about to do
        if hurls(pos):
            plan, before = box_throw(pos), box_throw(pos, False)
            waits = [q for q, t in plan.items() if adv(t) > 0.86]
            if waits:
                if held < patience(22.0) or held < patience(75.0) and len([1 for q in waits if dist(P[q]["position"], before[q]) < 2.5]) < len(waits):
                    return Hold()       # the tall ones are still on their way from the back
                MEM[25] = tick + 25
                best = min(waits, key=lambda q: (abs(plan[q][1] - pos[1]), q))      # he comes to meet it
                t, far = plan[best], dist(pos, plan[best]) + 0.1
                return Pass(target_pos=(t[0] + (t[0] - pos[0]) / far * 2.5, t[1] + (t[1] - pos[1]) / far * 2.5), power=18, loft=32.0)      # at the height of his head
        found, inside = [], []
        longest = 48.0 if 0.3 < ba < 0.7 else 33.0      # far from both goals nobody is in a hurry
        for q, p in mates:
            t = ahead_of(p)
            far = dist(pos, t)
            if p["role"] == "GK" or far < 4.0:
                continue
            if abs(t[1] - gy) < 14.0 and adv(t) > 0.87:
                inside.append((p.get("heading", 10) + 0.1 * (p.get("height_cm", 180) - 180) + min(4.0, near_opp(t)), t))
            if far < 21.0:
                # forward counts near the own goal; further up what counts is to keep the ball, and a man at the line is soon trapped
                gain = adv(t) - ba
                s = 1.4 * min(5.0, near_opp(t)) + 0.8 * max(0.0, min(3.0, near_opp(t) - 5.0)) + 0.6 * min(3.0, lane(pos, t)) - 0.12 * abs(far - 8.0) - 0.15 * max(0.0, far - 12.0) + (6.0 + 12.0 * T["direct"]) * max(0.0, 1.0 - 1.8 * ba) * max(-0.12, min(0.12, gain))
                s -= 0.35 * max(0.0, 8.0 - min(t[1], H - t[1])) * min(1.0, 2.0 * ba)
                if ba > 0.35:
                    s -= 8.0 * max(-0.1, min(0.15, gain))       # who stands behind the ball sees the pitch and can play it on
                if ba < 0.3 and gain < -0.02:
                    s -= 1.5       # not towards his own goal
                found.append((s + 1.5 * dice(960 + int(q.split("_")[-1])), t))
        if len(inside) > 1 and ba > 0.8 and dice(950) < 0.25 * (player_state["strength"] - 14.0):
            best = max(inside)[1]
            if held < 12:
                return Hold()       # the others are still on their way
            MEM[25] = tick + 25
            far = dist(pos, best)
            t = (pos[0] + (best[0] - pos[0]) * min(1.0, throws(player_state) / far), pos[1] + (best[1] - pos[1]) * min(1.0, throws(player_state) / far))
            return Pass(target_pos=t, power=18, loft=36.0)
        if THROW["seen"] >= tick - 1 and THROW.get("sign") is not None and tick - THROW["sign"] >= 4:
            # They are on their way. Is the one it is meant for where he can have it, with nobody between us?
            q = THROW["who"].get(THROWS[THROW["move"]][1])
            if q in P:
                p, run_ = P[q], THROWS[THROW["move"]][0][THROWS[THROW["move"]][1]]
                t = ahead_of(p) if THROW["move"] != "line" else (p["position"][0] + 16.0 * p["velocity"][0], p["position"][1] + 16.0 * p["velocity"][1])
                far, goes_ = dist(pos, t), p["velocity"][0] ** 2 + p["velocity"][1] ** 2 > 0.06
                if goes_ and 3.5 < far < throws(player_state) - 2.0 and 1.0 < t[1] < H - 1.0 and adv(t) < 0.97 and lane(pos, t) > (0.9 if THROW["move"] != "line" else 0.2) and (near_opp(t) > (0.7 if THROW["move"] == "short" else 1.8) if THROW["move"] != "line" else
                        min([arrives(o, t, top(o)) for o in opps if o["role"] != "GK"] or [9.0]) > arrives(p, t, top(p)) + 0.4):      # down the line he has to be clear of them
                    MEM[25] = tick + 25
                    return Pass(target_pos=t, power=18, loft=12.0 if far < 11.0 else 22.0)
        # At once if somebody is quite free. Else he waits until they are there and one of them has got away from his marker, and he
        # asks for less every moment.
        moving_ = THROW["seen"] >= tick - 1 and THROW.get("sign") is not None and tick - THROW["sign"] < 13
        if found and (max(found)[0] > (11.0 if moving_ else 12.0) and held > 3 or not moving_ and THROW.get("sign") is not None and max(found)[0] > 8.8 - 3.0 * held / patience(30.0) or held >= patience(longest)):
            MEM[25] = tick + 25
            return Pass(target_pos=max(found)[1], power=18, loft=14.0)
        if held < patience(longest + 1.0):
            return Hold()
        MEM[25] = tick + 25
        far = [o for o in options() if o[3] < 26.0]
        return Pass(target_pos=far[0][2] if far else at(ba + 0.15, pos[1] + (cy - pos[1]) * 0.3), power=18, loft=25.0)

    if HOOKS and kicker is not None:
        hook = "corner" if (ba > 0.94 or ba < 0.06) and abs(bp[1] - cy) > H * 0.36 and "corner" in HOOKS else "restart"
        own = ask(hook) if hook in HOOKS else None
        if own is not None:
            return own

    # ---------- substitutions ----------
    if game_state.get("substitutions") is not None and kicker != me_id and cid != me_id:
        on = comes_on(game_state["substitutions"])
        if on is not None:
            return Substitute(on=on)

    # ---------- a restart of ours, or theirs near our goal ----------
    restart = game_state.get("restart")
    if restart is not None and restart["type"] == "corner_kick" and idx:
        corner_spot = at_corner(restart["spot"])      # also for the taker: he may still be relieved, and has to know what the others know
    if restart is not None and cid is None:
        if restart["team"] == team:
            if taker_of(restart) == me_id:
                return Take()
        elif restart["type"] == "penalty" and idx == 0:
            # he picks a side anew every second and sometimes stays
            luck = scatter(tick // 10 * 7919 + int(pos[0] * 9973) + 1)
            return Hold() if luck < 0.12 else Move(dx=0.0, dy=1.0 if luck < 0.56 else -1.0, speed=1.0)
        elif restart["type"] == "free_kick" and idx:
            if dist(restart["spot"], (own_x, gy)) <= 42.0:
                place = wall(restart["spot"]).get(me_id)
                if place is not None:
                    # Shoulder to shoulder: here every hand's breadth counts.
                    far = dist(pos, place)
                    return Hold() if far < 0.12 else Move(dx=(place[0] - pos[0]) / far, dy=(place[1] - pos[1]) / far, speed=min(0.7, 0.05 + 0.16 * far))
                return stroll(beside_the_wall(against_free_kick(restart["spot"]), restart["spot"], own_x, 2.0), 3.6)
    if restart is not None and restart["type"] == "penalty" and idx and kicker != me_id:
        t = at_penalty(restart["spot"])
        return go(t, min(0.85, 0.3 + 0.1 * dist(pos, t))) if dist(pos, t) > 0.6 else Hold()
    if restart is not None and restart["type"] == "corner_kick" and kicker != me_id:
        if idx:
            t, job = corner_spot, CORNER["plan"][me_id][0]
            if CORNER["ours"]:
                # he walks to where he starts, and goes when the taker is ready
                return go(past_him(t), 1.0) if CORNER["placed"] is not None and dist(pos, t) > 0.7 and job[:4] != "back" else in_time(t)
            return go(t, min(1.0, 0.25 + 0.3 * dist(pos, t))) if job in ("man", "ahead") and dist(pos, t) < 6.0 else in_time(t)
        if not attacking:
            return stroll((own_x + d * 1.2, gy))
    if restart is not None and restart["type"] == "throw_in" and idx and kicker != me_id:
        place = at_throw(restart["spot"])
        if attacking and hurls(restart["spot"]):
            THROW.update({"seen": tick, "spot": restart["spot"], "box": box_throw(restart["spot"]).get(me_id, pos), "who": {}, "sign": None, "move": None})
            t = box_throw(restart["spot"], False).get(me_id, pos)
            return go(t, min(0.9, 0.25 + 0.05 * dist(pos, t))) if dist(pos, t) > 0.8 else Hold()
        if place is not None:
            if place[1] is None:
                return go(past_him(place[0]), 0.95)       # the run they have rehearsed
            return go(place[0], max(0.15, min(0.5, in_good_time(place[0], 3.5))) if 0.2 < ba < 0.8 and dist(pos, place[0]) > 6.0 else min(0.5, place[1]) if 0.2 < ba < 0.8 else min(0.95, 1.7 * place[1]))       # the taker waits for them; near a goal it is half a corner

    if restart is not None and restart["type"] == "free_kick" and idx and into_the_box(restart["spot"]):
        job = box_runs(restart["spot"]).get(me_id)      # the taker as well has to know what the others know
        if job is not None and kicker != me_id:
            if RUNS["sign"] is not None and job != "edge" and tick > RUNS["sign"] + 6 * (job != "over" and "over" in RUNS["plan"].values()):
                return go(box_place(restart["spot"], job, True), 1.0)
            return stroll(box_place(restart["spot"], job, False), 3.6)
    if idx and kicker is None and cid is None and attacking and tick - RUNS["seen"] < 24 and me_id in RUNS["plan"]:
        # It has been played: now he runs, and is there when the ball is. Where it comes down goes whoever is near that place.
        job = RUNS["plan"][me_id]
        t = box_place(RUNS["spot"], job, True)
        PUSH[0] = ALL
        falls = [(x, y) for n, (x, y, z) in enumerate(path) if n > 1 and z < 2.3 and path[n - 1][2] > z]
        if falls and dist(t, falls[0]) < 5.0 and len([1 for q, p in mates if dist(p["position"], falls[0]) < dist(pos, falls[0])]) < 2:
            t = falls[0]
        if ball["height"] > 0.6 or tick - RUNS["seen"] < 4:
            return go(t, 1.0 if job != "edge" else 0.4) if dist(pos, t) > 0.8 else Hold()

    # ---------- keeper ----------
    if idx == 0:
        own = ask("goalkeeper") if "goalkeeper" in HOOKS else None
        if own is not None:
            return own
        if player_state["has_ball"]:
            if not ready:
                return Hold()
            if ball.get("in_hands"):
                # Nobody can take it off him: he throws it out at once when a man is free behind some of them. Otherwise he
                # walks to the edge of his box and gives his team time to spread out, but no more than the eight seconds he has.
                waited = tick - MEM[12]
                if waited < min(70.0, ((22 if T["won"] > 0 else 38) + 24.0 * luck_of(tick - waited) + (12 if quiet else 0)) * no_hurry()):
                    if waited > 6:
                        for o in options()[:4]:
                            if o[5] > 0.85 and o[7] > (3 if T["won"] > 0 else 5):
                                return play(o)
                    out = (own_x + d * 12.0, gy + (pos[1] - gy) * 0.5)
                    return go(out, 0.3) if dist(pos, out) > 1.5 else Hold()
            if restart is not None and restart["type"] == "goal_kick" and kicker == me_id:
                # He puts the ball down and lets them get into place, unless one of ours is free behind several of them.
                held, found = waiting(), options()
                if held < patience(42.0) and settled(60.0) < 0.7 and not (found and found[0][5] > 0.9 and found[0][7] >= 3):
                    return Hold()
            if T["launch"] > 0:
                return long_ball()
            for o in options()[:4]:
                # Never to a man in front of the box with an opponent at his back: a ball lost there is a goal.
                if adv(o[2]) < 0.3 and abs(o[2][1] - gy) < 20.0 and near_opp(o[2]) < 4.5:
                    continue
                if o[5] > 0.88 - 0.25 * T["keep"] + 0.2 * T["launch"] + (0.08 if o[3] > 24.0 else 0.0):
                    return play(o)
            return Clear(angle=-12.0 if pos[1] > cy else 12.0, power=20)
        if cid is None and kicker is None and ba < 0.16 and abs(bp[1] - gy) < 16 and ball["height"] < 2.0:
            mine = dist(pos, bp)
            if mine < near_opp(bp) - 0.5:
                return meet()
            # A loose ball in front of his goal: with a dive he has his hands on it a moment before or together with their man. Then he throws
            # himself at it, and does not wait for the shot.
            for n, (x, y, z) in enumerate(path[:8]):
                way_ = max(0.0, dist(pos, (x, y)) - 1.5)
                mine_ = way_ / 5.0 + (0.25 if way_ > 0.3 else 0.0)
                if z < 1.0 and adv((x, y)) < 0.11 and way_ < 4.0 and mine_ <= 0.2 * n + 0.05 and max(mine_, 0.2 * n - 0.2) < 0.2 + 0.02 * (decisions - 13.0) + 0.2 * (T["sweep"] - 1.0) + min(
                        [arrives(o, (x, y), top(o), 0.9) for o in opps if o["role"] != "GK"] or [9.0]):
                    m = dist(pos, (x, y)) + 0.01
                    return Move(dx=(x - pos[0]) / m, dy=(y - pos[1]) / m, speed=1.0) if m > 0.3 else Hold()
        if cid is None and kicker is None and ba < 0.35 and (ball["height"] >= 2.0 or max([z for x, y, z in path]) > 2.4):
            spot = comes_for_it()
            if spot is not None:
                m = dist(pos, spot)
                # He brakes as late as he can, but in time: who runs past the place has the ball behind him.
                v = player_state["velocity"]
                fast_ = 10.0 * ((spot[0] - pos[0]) * v[0] + (spot[1] - pos[1]) * v[1]) / (m + 0.01)
                return Hold() if m < 0.3 or fast_ > 0.0 and fast_ * fast_ / 11.0 > m - 0.2 else Move(dx=(spot[0] - pos[0]) / m, dy=(spot[1] - pos[1]) / m, speed=1.0)
        if cid is None and kicker is None and 0.02 < ba < 0.42 and ball["height"] < 2.2:
            # a ball behind the back line: he sweeps up when he is there clearly before their nearest man
            k, spot = reach(pos, 0.09 * top(player_state))
            if adv(spot) < 0.34 and k + 9.0 - 5.0 * T["sweep"] < min([reach(o["position"], 0.1 * top(o))[0] for o in opps if o["role"] != "GK"] or [99]) and k <= min(
                    [reach(p["position"], 0.1 * top(p))[0] for q, p in mates] or [99]):
                return meet()
        if cid in P and P[cid]["team"] != team and adv(bp) < 0.15 and abs(bp[1] - gy) < 19.0 and dist(pos, bp) < 6.0:
            # He has let it run too far, or takes it straight at me: down at his feet before he plays it again.
            away_, his_ = dist(P[cid]["position"], bp), P[cid]["velocity"]
            there = (bp[0] + 3.0 * his_[0], bp[1] + 3.0 * his_[1])
            if dist(pos, there) < 1.6 + 1.6 * max(0.0, away_ - 0.6) + 0.06 * (decisions - 13.0) + 0.5 * (T["sweep"] - 1.0):
                m = dist(pos, there) + 0.01
                return Move(dx=(there[0] - pos[0]) / m, dy=(there[1] - pos[1]) / m, speed=1.0)
        next_ = soon_at() if cid is None and kicker is None and ba < 0.3 else None
        if next_ is not None:
            # He goes along with the ball while it is in the air or runs loose, and stands still, arms out, when it is headed or shot.
            t = GOAL[0] = keeper_place(next_[1], adv(next_[1]))
            deep_ = dist(next_[1], (own_x, gy)) + 0.1
            if not [1 for q, p in mates if p["role"] != "GK" and dist(p["position"], next_[1]) < 1.2] and abs(next_[1][1] - gy) < 9.0:
                # Nobody of ours will be in the way: as near as he gets in time, the goal is smaller from there.
                out_ = min(0.4 * deep_, max(1.2, dist(pos, (own_x, gy)) + 5.0 * max(0.0, next_[0] - 0.5)), 5.0)
                if out_ > dist(t, (own_x, gy)):
                    t = (own_x + (next_[1][0] - own_x) / deep_ * out_, gy + (next_[1][1] - gy) / deep_ * out_)
            m = dist(pos, t)
            return Hold() if m < 0.35 or next_[0] < 0.25 else go(t, min(1.0, max(0.35, m / max(0.2, next_[0] - 0.2) / top(player_state))))
        if attacking and kicker is None and ba < 0.3 and (own_ball or cid is None and MEM[0] is True):
            # We build up from the back: he is the eleventh man of it. Two strides out of his goal, on the line on which the man on the ball can play him,
            # beside or behind him: if they press him he has a way out, and the other side is open from there.
            deep = max(5.5, min(15.0 * min(1.2, T["sweep"]), ba * W - 5.0))
            spots = [(own_x + d * deep, gy + y * (1.0 if bp[1] > gy else -1.0)) for y in (-5.0, -1.0, 3.0)]
            best = max(spots, key=lambda t: min(3.5, lane(bp, t)) + 0.25 * min(10.0, near_opp(t)) - 0.12 * abs(dist(t, bp) - 15.0) - 0.15 * dist(t, pos) - 0.1 * abs(t[1] - gy))
            m = dist(pos, best)
            MEM[1] = m > (0.6 if MEM[1] else 1.8)
            return go(best, min(0.6, 0.2 + 0.05 * m)) if MEM[1] else Hold()
        t = GOAL[0] = keeper_place()
        # no small steps all the time: he moves when he is well off his spot, in front of a shot sooner than otherwise
        far = dist(pos, t)
        MEM[1] = far > (0.4 if MEM[1] else 0.7 if ba < 0.25 else 1.0 if ba < 0.45 else 2.0)
        if cid in P and P[cid]["team"] != team and dist(bp, (own_x, gy)) < 22.0 and abs(bp[1] - gy) < 13.0 and far < 0.6 + 0.05 * (20.0 - player_state.get("positioning", player_state["skill"])):
            # That man can shoot now: he stands, feet on the ground, and lets half a metre be half a metre.
            shoots_ = [1 for q, p in mates if dist(p["position"], bp) < 1.6]
            if not shoots_:
                return Hold()
        if not MEM[1]:
            return Hold()
        return go(t, min(1.0, 0.25 + 0.3 * far) if ba < 0.45 and not attacking else 0.5)

    # ---------- taking a restart ----------
    if player_state["has_ball"] and kicker == me_id:
        if not ready:
            return Hold()
        if idx == 0 and T["launch"] > 0:
            return long_ball()
        if restart is not None and restart["type"] == "throw_in":
            return throw()
        if restart is not None and restart["type"] == "kick_off":
            # Everybody is behind the ball and the others wait in front of it: back to a midfielder, or to a centre-back, and the
            # game begins. Long forward it is theirs.
            back = [(min(6.0, near_opp(p["position"])) - 0.12 * abs(dist(p["position"], pos) - 11.0) + 1.5 * dice(970 + int(q.split("_")[-1])), q) for q, p in mates
                    if p["role"] != "GK" and adv(p["position"]) < 0.47 and dist(p["position"], pos) < 30.0]
            if back:
                return Pass(target_pos=ahead_of(P[max(back)[1]]), power=12 if dist(P[max(back)[1]]["position"], pos) < 14.0 else 15)
        if restart is not None and restart["type"] == "goal_kick" and idx == 0 and goes_long():
            return long_ball()
        r = dist(pos, (opp_x, gy))
        corner = restart is not None and restart["type"] == "corner_kick"
        if restart is not None and restart["type"] == "penalty":
            luck = scatter(tick * 7919 + int(player_state["stamina"] * 131) + idx + 2)
            return Shoot(angle=0.0 if luck < 0.1 else 13.0 if luck < 0.55 else -13.0, power=18)
        if corner:
            # He raises his arm, the others start, then he plays it to where one of ours will be first.
            waited = tick - CORNER["placed"] if CORNER["placed"] is not None else 0
            if waited < 7:
                return Hold()
            jobs = {job: q for q, (job, _) in CORNER["plan"].items()}
            near_post = 1.0 if pos[1] > gy else -1.0
            best, bs = None, -99.0
            if "short" in jobs:
                mate = P[jobs["short"]]
                there = dist(mate["position"], pos) < 8.0
                if brief() and not there and dist(mate["position"], pos) < 22.0 and waited < 16:
                    return Hold()       # he is still coming
                # One man against the two of them, or three at most when the coach wants it: they can play. Else they have fewer in the box.
                come = len([1 for o in opps if o["role"] != "GK" and dist(o["position"], mate["position"]) < 9.0])
                if there and near_opp(mate["position"]) > 2.5 and come < (3 if T["corner"] == "short" else 2):
                    return Pass(target_pos=mate["position"], power=10)
            meant = routine()[1]
            for job in [x for x in ((meant,) if T["corner"] in ("near", "middle", "far", "edge") and meant in jobs else ("near", "spot", "far")) if x in jobs]:
                t, man = corner_place(restart["spot"], True, job), P[jobs[job]]
                deep, across = abs(opp_x - t[0]), (t[1] - gy) * near_post
                s = 0.12 * air(man) - 0.02 * abs(across) + 0.35 * min(4.0, near_opp(man["position"])) + 1.5 * (job == meant) + 1.2 * dice(920 + int(deep * 2))
                # not into the arms of the keeper, unless somebody stands in his way, and not where they stand in a row
                s -= (0.3 if "keeper" in jobs else 0.7) * max([max(0.0, 6.0 - dist(o["position"], t)) for o in opps if o["role"] == "GK"] or [0.0])
                s -= 0.5 * len([1 for o in opps if o["role"] != "GK" and dist(o["position"], t) < 2.0]) + (1.0 if deep < 6.0 and near_opp(t) < 2.0 else 0.0)
                if s > bs:
                    best, bs = t, s
            return struck(best or (opp_x - d * 7.0, gy))
        elif restart is not None and restart["type"] == "free_kick" and shoots_it(restart["spot"]):
            over_ = "over" in box_runs(restart["spot"]).values() if into_the_box(restart["spot"]) else False
            if waiting() < patience(26.0) and settled(30.0) < 0.75 and RUNS.get("sign") is None or over_ and (RUNS["sign"] is None or tick - RUNS["sign"] < 13):
                return Hold()       # they are still lining up, or the other one is just running over the ball
            # over the wall, away from the keeper
            return Shoot(angle=57.3 * (2.9 if near_side() else -2.9) / max(8.0, abs(opp_x - pos[0])), power=17, height=1.9, curve=0.4 if player_state.get("foot") == "left" else -0.4)
        elif adv(pos) > 0.6 and r < 45:
            # Into the box: not to where somebody stands, but to where one of them will be first. He waits until they have lined up.
            from_ = restart["spot"] if restart is not None else pos
            plan = box_runs(from_) if into_the_box(from_) else {}
            goes_ = [q for q, job in plan.items() if job not in ("edge", "over")]
            if goes_ and (RUNS["sign"] is None or tick - RUNS["sign"] < (13 if "over" in plan.values() else 7)):
                return Hold()
            best, bs = None, -99.0
            for q in goes_:
                t = box_place(from_, plan[q], True)
                late_by = max(0.0, dist(P[q]["position"], t) - 6.5 * (0.2 + dist(pos, t) / 20.0))        # so far he comes while it is in the air
                s = 0.12 * air(P[q]) + 0.35 * min(4.0, near_opp(t)) - 0.4 * late_by - 0.5 * len([1 for o in opps if dist(o["position"], t) < 2.0]) + 1.6 * dice(930 + len(plan[q]))
                s -= 0.7 * max([max(0.0, 8.5 - dist(o["position"], t)) for o in opps if o["role"] == "GK"] or [0.0])
                if s > bs:
                    best, bs = t, s
            if best is not None:
                return struck(best)
        elif restart is not None and restart["type"] == "free_kick":
            return free_kick_waits()
        found = options()
        return play(found[0]) if found else Clear(angle=0.0, power=18)

    def past(step, pace):
        """Run on with the ball; with a man in the way: stop, cut or burst past him, whatever leaves him behind.

        He looks half a second ahead. The defender needs a moment to see what is happening, and neither can
        turn on the spot: who comes in at full speed runs past.
        """
        close = [o for o in opps if o["role"] != "GK" and dist(o["position"], pos) < 6.0]
        if not close or adv(pos) < 0.3 or dice(930) > 0.35 + 0.035 * player_state["dribbling"] * min(1.5, T["dribble"] ** 0.5):
            return go(step, pace)
        if tick < MEM[20] and MEM[21]:
            way = MEM[21]
        else:
            most, push = 0.092 * top(player_state), 0.06
            fx, fy = step[0] - pos[0], step[1] - pos[1]
            m = (fx * fx + fy * fy) ** 0.5 + 0.01
            fx, fy = fx / m, fy / m
            way, bs = (fx, fy, pace), -99.0
            for c, s, speed in ((1.0, 0.0, 1.0), (1.0, 0.0, 0.5), (0.8, 0.6, 1.0), (0.8, -0.6, 1.0), (0.34, 0.94, 1.0), (0.34, -0.94, 1.0), (-0.4, 0.92, 0.8), (-0.4, -0.92, 0.8), (1.0, 0.0, 0.08)):
                wx, wy = (fx * c - fy * s) * most * speed, (fx * s + fy * c) * most * speed
                x, y, vx, vy = pos[0], pos[1], player_state["velocity"][0], player_state["velocity"][1]
                them = [[o["position"][0], o["position"][1], o["velocity"][0], o["velocity"][1]] for o in close]
                room, touch = 9.0, 9.0
                for n in range(8):
                    ax, ay = wx - vx, wy - vy
                    k = min(1.0, push / ((ax * ax + ay * ay) ** 0.5 + 0.001))
                    vx, vy = vx + ax * k, vy + ay * k
                    x, y = x + vx, y + vy
                    for o in them:
                        if n >= 3:       # now he has seen it
                            ax, ay = x - o[0], y - o[1]
                            q = 0.75 / ((ax * ax + ay * ay) ** 0.5 + 0.1)
                            ax, ay = ax * q - o[2], ay * q - o[3]
                            k = min(1.0, push / ((ax * ax + ay * ay) ** 0.5 + 0.001))
                            o[2], o[3] = o[2] + ax * k, o[3] + ay * k
                        o[0], o[1] = o[0] + o[2], o[1] + o[3]
                        m = dist((x, y), (o[0], o[1]))
                        touch = min(touch, m)
                        if n >= 2:
                            room = min(room, m)
                if not (1.0 < y < H - 1.0 and 0.0 < adv((x, y)) < 0.99):
                    continue
                s = 1.3 * min(3.5, room) - 2.0 * max(0.0, 1.5 - touch) + 0.45 * ((x - pos[0]) * fx + (y - pos[1]) * fy) + 0.02 * (20.0 - player_state["dribbling"]) * dice(931 + int(9.0 * c + 4.0 * s + 20.0 * speed))
                if s > bs:
                    way, bs = ((wx + 0.0001) / (most * speed), wy / (most * speed), speed), s
            MEM[20], MEM[21] = tick + 4, way
        return go((pos[0] + 8.0 * way[0], pos[1] + 8.0 * way[1]), max(0.05, way[2]))

    def go_past(him, toward):
        """Take a man on who stands off and waits: run at his inside shoulder until he has to turn, then past him on the other side, flat out."""
        o, w = him["position"], him["velocity"]
        gap = dist(pos, o)
        ux, uy = (o[0] - pos[0]) / (gap + 0.01), (o[1] - pos[1]) / (gap + 0.01)
        coming = max(0.0, -10.0 * (w[0] * ux + w[1] * uy))
        if tick < MEM[20] and MEM[21]:
            return go((pos[0] + 8.0 * MEM[21][0], pos[1] + 8.0 * MEM[21][1]))
        if gap > 2.7 + 0.3 * coming:
            side_ = (0.9 if gy > o[1] else -0.9) * (-1.0 if T["inside"] > 0 else 1.0)
            shoulder = (o[0], o[1] + side_)
            m = dist(pos, shoulder) + 0.01
            return go((pos[0] + (shoulder[0] - pos[0]) / m * 8.0, pos[1] + (shoulder[1] - pos[1]) / m * 8.0), 0.72)
        most, push, best, bs = 0.09 * top(player_state), 0.06, None, -99.0
        for c, z in ((0.87, 0.5), (0.87, -0.5), (0.6, 0.8), (0.6, -0.8), (0.25, 0.97), (0.25, -0.97)):
            wx, wy = (ux * c - uy * z) * most, (ux * z + uy * c) * most
            x, y, vx, vy = pos[0], pos[1], player_state["velocity"][0], player_state["velocity"][1]
            ox, oy, ax, ay = o[0], o[1], w[0], w[1]
            for n in range(9):
                bx, by = wx - vx, wy - vy
                k = min(1.0, push / ((bx * bx + by * by) ** 0.5 + 0.001))
                vx, vy = vx + bx * k, vy + by * k
                x, y = x + vx, y + vy
                if n >= 3:       # now he has seen it, and has to turn
                    bx, by = x - ox, y - oy
                    q = 0.75 / ((bx * bx + by * by) ** 0.5 + 0.1)
                    bx, by = bx * q - ax, by * q - ay
                    k = min(1.0, push / ((bx * bx + by * by) ** 0.5 + 0.001))
                    ax, ay = ax + bx * k, ay + by * k
                ox, oy = ox + ax, oy + ay
            if not (1.0 < y < H - 1.0 and 0.0 < adv((x, y)) < 0.98):
                continue
            next_ = min([dist((x, y), (p["position"][0] + 6.0 * p["velocity"][0], p["position"][1] + 6.0 * p["velocity"][1])) for p in opps if p is not him and p["role"] != "GK"] or [9.0])
            s = min(2.5, (x - ox) * toward[0] + (y - oy) * toward[1]) + 0.3 * min(2.5, dist((x, y), (ox, oy))) - 0.5 * max(0.0, 3.0 - next_) + (0.02 + 0.5 * T["inside"]) * (abs(pos[1] - gy) - abs(y - gy))
            s += 0.05 * (20.0 - player_state["dribbling"]) * dice(970 + int(9.0 * c + 4.0 * z))
            if s > bs:
                best, bs = (wx / most, wy / most, 1.0), s
        if best is None:
            return past((pos[0] + 6.0 * toward[0], pos[1] + 6.0 * toward[1]), 0.8)
        MEM[20], MEM[21] = tick + 7, best
        return go((pos[0] + 8.0 * best[0], pos[1] + 8.0 * best[1]))

    # ---------- on the ball ----------
    # He looks, lists what he can do with the ball at his feet, and weighs it against the best pass (docs/thinking.md).
    def ways(now, axis, arriving):
        """What he can do without passing: stand and shield it, or take it somewhere. Best first: (worth, direction, pace, name).

        A moment later he is somewhere else, and so are they. What is the ball worth there, does he still have it, and whom can he
        play from there? Forward is only better where there is room to gain, a man to beat, or few of them left behind the ball.
        """
        v = [10.0 * x for x in player_state["velocity"]]
        dribbler, touch_ = player_state["dribbling"], player_state["skill"]
        quick, soon = top(player_state), 0.8 + 0.03 * decisions       # how far he thinks ahead, in seconds
        left = len([1 for o in opps if o["role"] != "GK" and adv(o["position"]) > ba])
        them, near_ = [], min([dist(o["position"], pos) for o in opps if o["role"] != "GK"] or [99.0])
        for n, o in enumerate(opps):
            t, w = o["position"], o["velocity"]
            m = dist(t, pos)
            if o["role"] == "GK" or m > 20.0:
                continue
            if m > 4.0 and (t[0] - pos[0]) * v[0] + (t[1] - pos[1]) * v[1] < -0.5 * m and dice(950 + n) > 0.35 + 0.035 * vision:
                continue        # behind his back: he has not noticed him
            them.append((t, w, m, 0.35 + 0.65 * (m < near_ + 0.1), o))
        # Whom he could play in a moment, with the runs they make now.
        men = []
        for q, p in mates:
            t, w = p["position"], p["velocity"]
            t = (t[0] + 10.0 * soon * w[0], t[1] + 10.0 * soon * w[1])
            if p["role"] != "GK" and 5.0 < dist(t, pos) < 32.0 and adv(t) < max(off, ba) + T["slack"] and 0.0 < adv(t) < 0.98 and 0.0 < t[1] < H:
                gain = (value(t, p) + T["direct"] * 0.05 * max(0.0, adv(t) - ba)) * (1.0 - 0.6 * block) + hold * (1.0 + 0.4 * (adv(t) - ba))
                men.append((gain, t, cost(t)))
        men = sorted(men, key=lambda x: -x[0])[:3 + int(vision) // 4]

        def worth(p):
            """What a place is worth to him: from the wing he can cross, but only to somebody, and not out of a crowd."""
            a_, w_ = adv(p), abs(p[1] - gy)
            if w_ < 12.0 or a_ < 0.62:
                return value(p)
            crowd_ = len([1 for o in them if dist(o[0], p) < 8.0])
            use_ = min(1.0, 0.3 + 0.35 * arriving) * max(0.15, 1.0 - 0.4 * max(0, crowd_ - 1))
            return value(p) - T["wing"] * (min(1.0, (a_ - 0.62) / 0.14) - use_ * min(1.0, (a_ - 0.5) / 0.26)) - (1.0 - 0.75 * use_) * max(0.0, a_ - 0.89)

        here_ = worth(pos)
        round_me = comes_round()
        few = min(1.0, max(0.0, 1.0 - (left - 1.0) / 4.0))      # hardly anybody left in front of him: every second counts
        back_up = len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba])
        alone_ = 1.0 if back_up > 1 else 1.4        # nobody behind him: a ball lost here is a chance for them
        tries = ba > 0.45 and TAKES_ON.get(line, 0.0) * T["dribble"] ** 0.5 * (dribbler - 9.0) > 0.8 + 2.2 * dice(960) + (2.5 if round_me is not None and round_me[2] > 0.15 else 0.0)      # whose job it is, who can do it, and who feels like it now
        ax, ay = axis
        out = []
        for k, (c, s, pace, name) in enumerate(WAYS):
            x, y = ax * c - ay * s, ax * s + ay * c
            if name == "hold" and them and near_ < 6.0:
                o = min(them, key=lambda z: z[2])[0]        # his body between the man and the ball
                x, y = (pos[0] - o[0]) / (near_ + 0.1), (pos[1] - o[1]) / (near_ + 0.1)
            run_ = 7.0 * pace if pace < 1.0 else quick * 0.9
            t = (pos[0] + 0.3 * v[0] + (soon - 0.3) * run_ * x, pos[1] + 0.3 * v[1] + (soon - 0.3) * run_ * y)
            if not (0.8 < t[1] < H - 0.8 and 0.005 < adv(t) < 0.985):
                continue
            a1, wide_ = adv(t), abs(t[1] - gy)
            safe, room_, beat = 1.0, 12.0, None
            for o, w, m, comes, him in them:
                r = dist((o[0] + 5.0 * w[0], o[1] + 5.0 * w[1]), t) - 1.6 * comes
                r = max(0.3, min(r, 0.6 + dist((o[0] + 4.0 * w[0], o[1] + 4.0 * w[1]), ((pos[0] + t[0]) / 2.0, (pos[1] + t[1]) / 2.0))))
                into = max(0.0, ((o[0] - pos[0]) * x + (o[1] - pos[1]) * y) / (m + 0.1)) * min(1.0, pace / 0.4)      # who runs at a man shows him the ball
                room_, safe = min(room_, r), safe * (1.0 - RISKY * 2.718 ** (-0.7 * r) * (0.6 + 0.8 * into))
                if into > 0.75 and m < 8.0 and pace > 0.6 and x * d > 0.2 and (beat is None or m < beat[0]):
                    beat = (m, him)
            risk = min(0.8, (1.0 - safe) * (1.75 - 0.055 * dribbler) * T["caution"] / 1.2)
            gain = worth(t) - here_ + (T["direct"] + 0.8 * stale) * 0.05 * (a1 - ba) + outward(a1)
            joined = 0.1 + 0.45 * min(2, arriving) if wide_ > 16.0 and a1 > 0.8 else 1.0      # down there he needs somebody to play it to
            gain *= (0.0 if quiet else 1.0 - (0.8 - 0.3 * near) * block + 0.8 * few) * joined if gain > 0.0 else 1.0
            gain += 0.1 * hurry * (a1 - ba) - 0.1 * max(secure, circle if near_ < 14.0 else 0.0, thin if 6.0 < near_ < 14.0 else 0.0) * max(0.0, a1 - ba)      # he can wait for the others, unless he has a man in front of him, or nobody at all
            if beat is not None:
                him, mine = beat[1], ((dribbler + player_state["speed"]) / 2.0) ** 2.5
                duel = mine / (mine + (0.4 * (him["strength"] + him["skill"] + him["positioning"])) ** 2.5)
                spot = him["position"]
                cover = [1 for o, w, m, comes, z in them if z is not him and (dist(o, spot) < 9.0 and adv(o) > adv(spot) - 0.01 or m < 4.0)]      # the next man, or one at his back
                # Past him there is room, or the next man. In their half a dribbler goes at a man who is alone.
                risk = max(0.35 * risk, (0.2 + 0.15 * min(2, len(cover)) if tries else 0.5) * (1.0 - duel) * T["caution"] / 1.2)
                beyond = (spot[0] + 5.0 * x, max(1.0, min(H - 1.0, spot[1] + 5.0 * y)))
                free_ = (0.0 if not tries else 1.0 if not cover else 0.45 if len(cover) < 2 else 0.1) * joined * (1.0 - 0.6 * block * (ba < 0.66))
                gain = max(gain, duel * (worth(beyond) - here_ + 2.0 * T["out"]) * free_)
                gain += ((0.065 * max(0.0, dribbler - 10.0) / 8.0 * TAKES_ON.get(line, 0.0) if ba > 0.45 else 0.0) + 0.03 * (T["dribble"] - 1.0)) * free_
            elif x * d > 0.5 and pace > 0.3:
                gain += 0.012 * (T["dribble"] - 1.0) * joined
                if line in ("CB", "FB", "WB", "DM", "CM") and room_ > 4.0 and ba < 0.62:
                    gain += (0.004 + 0.012 * stale) * calm * min(1.0, (room_ - 4.0) / 4.0)      # nobody attacks him: he brings it forward until somebody has to leave his man
            if round_me is not None and pace < 0.5 and (name == "hold" or y * round_me[1] < -0.3 and x * d > -0.3):
                gain += 0.016      # he goes the other way with the ball and takes his man along: that makes the room for the one who comes round him
            elif round_me is not None and pace > 0.6 and round_me[2] > 0.15 and few < 0.5:
                gain -= 0.06 * min(1.0, 2.0 * round_me[2])      # nor does he run away from the man who comes to help him
            if T["inside"] and ba > 0.5 and abs(pos[1] - gy) > 8.0:
                gain += 0.006 * T["inside"] * (abs(pos[1] - gy) - wide_)
            best = max([chance(0.9 + 0.35 * min(5.0, lane(t, z)) - 0.02 * dist(t, z)) * (g + l) - l for g, z, l in men] or [0.0])      # whom he can play from there
            edge_ = min(t[1], H - t[1])
            u = (1.0 - risk) * (here_ * (1.0 - 0.7 * block) + gain + 0.85 * hold) - risk * cost(t) * alone_ - 0.4 * peril(t)
            u += 0.3 * max(-0.04, min(0.04, best - now)) - 0.006 * max(0.0, 1.0 - edge_ / 5.0) - 0.004 * max(0, len([1 for o in them if dist(o[0], t) < 7.0]) - 1)
            turn = ((run_ * x - v[0]) ** 2 + (run_ * y - v[1]) ** 2) ** 0.5
            u -= 0.0009 * max(0.0, (ba - a1) * W) + 0.0024 * turn * (1.5 - 0.035 * touch_)
            # He runs when it brings something: away from few defenders or past a man. Otherwise he jogs, with the ball under control.
            u -= (0.036 if beat is None or not tries else 0.026) * max(0.0, pace - 0.42) * (1.0 if player_state["sprint_energy"] > 30.0 else 2.0) * (1.0 - 0.9 * few)
            # What he misjudges is a way out, not every pace of it: eight ways forward are not eight chances to be wrong in its favour.
            u += slip({"hold": 990, "on": 991, "across": 992 + (y > 0.0), "back": 994}[name]) * 0.7 + slip(950 + k) * 0.15 + (0.02 if FEET[2] and FEET[2][3] == "at him" == (name if beat is None or not tries else "at him") else 0.005 if FEET[2] and FEET[2][2] == k else 0.0)
            out.append((u, (x, y), pace, name if beat is None or not tries else "at him", k, room_))
        return sorted(out, key=lambda z: -z[0])

    if player_state["has_ball"]:
        own = ask("on_ball") if "on_ball" in HOOKS else None
        if own is not None:
            return own
        press = press_me
        here = xg(pos)
        arriving = len([1 for q, p in mates if adv(p["position"]) > 0.82 and abs(p["position"][1] - gy) < 17.0])

        def feet(now):
            """Do the best of `ways`, for a moment: he does not change his mind with every step."""
            tilt = 0.04
            if adv(pos) > 0.62:
                tilt = 0.05 if abs(pos[1] - gy) > 13 and adv(pos) < 0.88 else 0.6
            if T["inside"] and adv(pos) > 0.5 and abs(pos[1] - gy) > 8:
                tilt = 0.45 if T["inside"] > 0 else 0.1 if adv(pos) > 0.78 and abs(pos[1] - gy) > 26 else 0.0      # told to cut inside, or to go outside, but not along the line itself
            fx, fy = d * 6.0, (gy - pos[1]) * tilt
            m = (fx * fx + fy * fy) ** 0.5
            found_ = ways(now, (fx / m, fy / m), arriving)
            if not found_:
                return (value(pos) + 0.85 * hold, None)
            level = int(min(press, 9.0) / 2.5)
            if FEET[0] < tick - 1:
                FEET[2] = None
            if FEET[2] is None or tick >= FEET[1] or level < FEET[3]:
                x = found_[0]
                FEET[1], FEET[2] = tick + 5 + (20 - decisions) // 4, (x[1], x[2], x[4], x[3])
            FEET[0], FEET[3] = tick, level
            return (found_[0][0], FEET[2])

        def carry_on(what, most=1.0):
            """Carry out what he has decided to do with the ball."""
            if what is None:
                return Hold()
            (x, y), pace, k, name = what
            t = (pos[0] + 8.0 * x, pos[1] + 8.0 * y)
            pace = min(pace, most)
            if name == "at him":
                front = [(dist(z["position"], pos), n, z) for n, z in enumerate(opps) if z["role"] != "GK" and dist(z["position"], pos) < 9.0
                         and (z["position"][0] - pos[0]) * x + (z["position"][1] - pos[1]) * y > 0.7 * dist(z["position"], pos)]
                if front or tick < MEM[20]:
                    return go_past(min(front)[2] if front else opps[0], (x, y))
            return past(t, pace) if name in ("on", "at him") and pace > 0.3 else go(t, pace)

        if ready:
            men = 0
            for o in opps:
                if o["role"] != "GK" and adv(o["position"]) > adv(pos):
                    vx, vy = opp_x - pos[0], gy - pos[1]
                    L = (vx * vx + vy * vy) ** 0.5 + 0.01
                    ox, oy = o["position"][0] - pos[0], o["position"][1] - pos[1]
                    if ox * vx + oy * vy > 0 and abs(ox * vy - oy * vx) / L < 0.8:
                        men += 1
            finish = 0.55 + player_state["shooting"] / 30.0
            q = here * finish * (min(1.0, 1.05 * corner(foot_at())[1]) if here > 0.02 and looks_up() else 0.85 ** men)
            found = options()
            o = found[0] if found else None
            u = o[0] if found else -9.0
            r = dist(pos, (opp_x, gy))
            if dice(900) < 0.01 * (flair - 10.0) * min(1.0, 3.0 * max(0.0, ba - 0.42)):
                # A flash of genius: the option nobody expects. Almost never in the own half.
                bold = sorted([x for x in found if x[7] > 1 and x[5] > 0.12], key=lambda x: -x[7] * x[5] ** 0.5)
                if r < 32.0 and here > 0.012 and men < 3 and dice(901) < 0.4:
                    return set_for(Shoot(angle=57.3 * (2.6 if near_side() else -2.6) / max(8.0, abs(opp_x - pos[0])), power=18, height=1.7, curve=0.6 if player_state.get("foot") == "left" else -0.6), 4.5)   # unorthodox
                if bold and dice(902) < 0.7:
                    return play(bold[0])   # unorthodox
                return go((pos[0] + d * 6.0, pos[1] + (gy - pos[1]) * 0.3))   # unorthodox
            outside = abs(opp_x - pos[0]) > 16.5 or abs(pos[1] - gy) > 20
            at_once = max(0.0, min(0.6, 1.0 - T["shoot"] / 0.014))        # to shoot at once rather than wait
            far = 1.75 - T["long"] - 0.5 * max(0.0, min(1.0, (player_state["shooting"] - 13.0) / 4.0))
            if line == "ST":
                far = 2.9 - T["long"] - 1.4 * at_once      # his place is in the box, others shoot from distance
            far = max(0.45, far)
            need = 1.3 * T["shoot"] * far * (2.0 - 1.2 * at_once if line == "ST" else 1.3 if player_state["shooting"] >= 16 and press > 2.5 and men == 0 else 1.5) if outside else T["shoot"]
            if outside:
                need *= max(0.4, min(1.4, T["shoot"] / 0.014)) ** 0.8       # who is told to shoot tries it from there as well
            need *= CHOOSY * (1.0 + (0.5 if outside else 0.2) * block)      # with all of them in the way there will be a better chance
            if outside and T["long"] < 0.7:
                need *= 1.0 + 1.5 * (0.7 - T["long"])        # he was told not to
            need = max(need, 0.029 - 0.013 * T["long"])     # however fond of it he is: nobody shoots from the halfway line
            if r > 22.0:
                need *= 1.0 + 0.04 * (r - 22.0)      # from there one in fifty goes in
            tight = not outside and here < (0.09 if T["shoot"] < 0.02 else 0.15)       # in the box but far out on the side, or told to wait: is somebody better placed?
            if tight and line == "ST":
                need *= 2.0
            # Somebody stands in the way. Is it open half a metre further to the side?
            if tick - ROOM[0] < 5 and q < 0.8 * here * finish and press > 0.8:
                return go((pos[0] + 8.0 * ROOM[1][0], pos[1] + 8.0 * ROOM[1][1]), 0.7)
            if here * finish > need and q < 0.72 * here * finish and not (quiet and outside) and looks_up():
                aside_ = room_for_shot(finish, q)
                if aside_ is not None:
                    ROOM[0], ROOM[1] = tick, aside_
                    return go((pos[0] + 8.0 * aside_[0], pos[1] + 8.0 * aside_[1]), 0.7)
            if q > need and not (quiet and outside) and (not (outside or tight) or o is None or q > (1.25 if line == "ST" else 1.0) * (max(0.3, 1.7 - 0.9 * T["long"]) if outside else 1.0) * T["patience"] * (u - hold * o[5])):
                return shot()
            # cross, or cut it back, once a wide man meets a defender or gets to the end of the pitch
            # While there is room in front of him and a better place to cross from, he goes on or waits for them to get there.
            onward = not T["early"] and adv(pos) < 0.8 and near_opp((pos[0] + d * 4.0, pos[1])) > 3.0
            if adv(pos) > 0.67 - 0.1 * T["early"] and abs(pos[1] - gy) > 12 and not onward:
                best, bs = None, 0.0
                for q, p in mates:
                    t = p["position"]
                    if adv(t) < 0.74 - 0.05 * T["early"] or abs(t[1] - gy) > 12 or adv(t) > max(off, ba) + T["slack"]:
                        continue
                    run_in = adv(t) < 0.88
                    # A high one goes where he can be when it comes down: ahead of him as far as he runs, no further.
                    fly = ahead_of(p, 26.0)
                    if run_in and (fly[0] - t[0]) * d < 2.0:
                        fly = (t[0] + d * (2.0 + 5.0 * T["early"]), fly[1])
                    fly = (opp_x - d * max(5.5, abs(opp_x - fly[0])), fly[1])
                    # In front of him, over his marker, or to the side: where he gets there before the other.
                    fly = max([(in_the_air(z) * xg(z), z) for z in [(min(max(1.0, fly[0] + d * x), W - 1.0), fly[1] + y) for x, y in ((0.0, 0.0), (-3.0, 0.0), (0.0, 2.5), (0.0, -2.5))] if abs(opp_x - z[0]) > 5.0] or [(0.0, fly)])[1]
                    high = in_the_air(fly) * (0.7 + 0.6 * T["cross"])
                    # Along the ground it has to come to where he really is by then: a step in front of him, or back from the goal line.
                    flat = ahead_of(p)
                    flat = (flat[0] + d * (1.5 if run_in else 0.0), flat[1])
                    m = lane(pos, flat)
                    low = chance(0.7 + 0.25 * min(5.0, m) - 0.05 * dist(pos, flat) + 0.079 * near_opp(flat) + 0.05 * press) if m > 0.3 else 0.0
                    for s, t, loft in ((0.5 * high, fly, 26.0), (low, flat, None)):      # a header is worth less than a shot, and four high ones in five are headed away
                        s = s * xg(t) * T["serve"] * (1.0 - 0.8 * smothered(t)) * (1.0 if ba > 0.8 or T["early"] else 0.75)      # from far out they have time to turn and see it
                        if s > bs:
                            best, bs = (t, loft), s
                # One man among many of them, while others are on their way: he keeps it until they are there, if he has the time.
                late_ = len([1 for q, p in mates if 0.62 < adv(p["position"]) <= 0.82 and p["velocity"][0] * d > 0.3])
                if arriving < 2 and late_ and press > 2.8 and tick - MEM[12] < 35 and not T["early"]:
                    bs *= 0.4
                # They are there and he has room to kick: it gets no better by waiting.
                if best is not None and arriving > 1 and press > 2.5 and tick - MEM[12] > 10 and bs > 0.045 * (1.6 - T["cross"]) * (0.7 + 0.4 * T["keep"]) * (1.0 + 0.5 * (ba < 0.84)):
                    return set_for(Pass(target_pos=over(best[0]) if best[1] else best[0], power=17 if best[1] else 15, loft=best[1]), 2.0)
                if best is not None and bs + (0.1 if best[1] else 0.4) * hold > u + 0.004 * (1.0 - T["cross"]) - 0.01 * (press < 2.5) - 0.08 * T["early"] and (tick - MEM[12] > 7 or press < 3.0 or T["early"]) and not (adv(pos) < 0.86 and dice(911) < 0.05 * (player_state["dribbling"] - 10.0)):
                    return set_for(Pass(target_pos=over(best[0]) if best[1] else best[0], power=17 if best[1] else 15, loft=best[1]), 2.0)
            launch = T["direct"] - T["keep"] - (1.0 if quiet else 0.0)
            if launch > 0.25 and dice(907) < 0.2 + 0.5 * launch and adv(pos) < 0.3 + 0.2 * launch and (press < 9.0 * launch or adv(pos) < 0.15):
                target = [ahead_of(p, 35.0) for q, p in mates if p["role"] == "FWD"]
                if target:
                    target = sorted(target, key=lambda t: -near_opp(t))[0]
                    return set_for(Pass(target_pos=(target[0] + d * 3.0, target[1]), power=19, loft=35.0), 2.0)
            carry, what = feet(u)
            dribbler_ = player_state["dribbling"]
            round_me = comes_round()
            if round_me is not None and round_me[2] > 0.1 and press > 1.2:
                carry += 0.04 + 0.08 * max(0.0, 1.0 - press / 4.5)       # he waits for him, a second at most: two against one is worth more than the pass he has now
            # Somebody comes: he plays it before the other is there, unless he has chosen to go at him. Who only stands beside him or
            # at his back is kept off with the body: the stronger and the better on the ball, the longer.
            hurried = max(0.0, min(1.0, comes(pos) + 0.04 * (14.0 - composure)))      # and a nervous man thinks they all come at him
            hurried += (1.0 - hurried) * max(0.35, min(1.0, 1.4 - 0.03 * (player_state["strength"] + dribbler_) + 0.25 * max(0.0, 1.5 - press)))
            carry -= 0.12 * max(0.0, 1.0 - press / 4.5) * (1.3 - 0.05 * player_state["dribbling"]) * (0.4 if what is not None and what[3] == "at him" else 1.0) * hurried
            carry += 0.016 * max(0.0, min(1.0, (press - 3.5) / 4.0)) * min(1.0, T["look"] / 26.0) * (ba > 0.36)      # nobody near him: he has time, and they have to come out to him
            carry -= 0.0012 * max(0.0, 1.0 - ba / 0.36) * min(40, tick - MEM[12])      # and near his own goal he does not wait for that
            if what is not None and what[3] in ("back", "across", "hold"):
                # He gains nothing himself, and with every second they are better placed: somebody else should have the ball.
                carry -= 0.0008 * min(40.0, max(0.0, tick - MEM[12] - 12.0)) * min(2.0, 26.0 / T["look"])
            # Near their goal nobody runs on alone against three men or more while a team-mate can be played.
            if adv(pos) > 0.6 and found and found[0][5] > 0.6 and press < 5.0 and what is not None and what[3] in ("on", "at him"):
                in_way = len([1 for x in opps if x["role"] != "GK" and adv(x["position"]) > adv(pos) and abs(x["position"][1] - (pos[1] + gy) / 2.0) < 14.0])
                carry -= (0.012 + 0.0012 * min(30.0, tick - MEM[12])) * max(0.0, min(1.0, (in_way - 1.0) / 2.0)) * (1.4 - 0.04 * player_state["dribbling"])
            if adv(pos) < 0.33 and (press < 4.5 or alarm > 0.2) or press < 2.6 and abs(pos[1] - cy) > H / 2.0 - 8.0:
                rid = clearance()
                if rid[0] > max(u, carry):
                    return rid[1]
            # Take the ball, look up, then play it: with room around him a man does not pass at the first touch.
            settled = T["look"] * (0.5 + MEM[6]) * (0.7 + 0.8 * block) * min(1.0, max(0.0, press - 1.5) / 3.0)
            # What does he wait for? While he gains ground himself they have to come out to him. Otherwise it is enough to have looked
            # up once, and near his own goal the ball does not stay with one man for long.
            onwards = what is not None and what[3] in ("on", "at him")
            settled = min(1.3 * settled, 56.0 * T["look"] / 26.0) * (1.0 if ba > 0.36 else 0.6)
            # Who has looked around while the ball was on its way knows already what he wants. In real matches half of them play it within a second.
            looked_ = scatter(MEM[12] * 7919 + idx * 104729 + 3) < LOOKED * (vision + decisions)
            looked_ = looked_ and not (T["cross"] > 0.6 and adv(pos) > 0.67 and abs(pos[1] - gy) > 12.0)       # a man who is there to cross waits for the others to arrive
            settled *= 1.8 if onwards and press > 5.0 else 0.35 if looked_ else 1.15      # who has room to run into takes it with him
            # A man is running behind their line now: the pass is on for a second only, so he does not wait to look up. Who has an
            # eye for it plays it although something else looks as good.
            if meant:
                for x in found[:6]:
                    if x[8] in meant and x[5] > 0.5 and adv(x[2]) > ba and x[0] > max(u, carry) - meant[x[8]]:
                        return play(x)       # the wall pass, the third man: now or never, in a second his man has turned round
            if found and not quiet:
                eye = 0.01 + 0.003 * player_state.get("vision", player_state["skill"])
                runners = [p["position"] for q, p in mates if p["role"] != "GK" and p["velocity"][0] * d > 0.4]
                for x in found[:8]:
                    if x[5] > 0.45 and adv(x[2]) > off - 0.02 and x[0] > max(u, carry) - eye:
                        if [1 for r in runners if 1.0 < (x[2][0] - r[0]) * d < 22.0 and abs(x[2][1] - r[1]) < 9.0]:
                            return play(x)
            # Who did not play it on at once has taken it: he sets the ball, lifts his head, and moves them for a moment.
            if tick - MEM[12] < (2.0 if looked_ else 7.0 + 8.0 * MEM[6]) * min(1.5, T["look"] / 26.0) and (press > 2.2 or hurried < 0.75) and what is not None and alarm < 0.1:
                return carry_on(what, 0.32 + 0.05 * min(8.0, press))
            if game_state["tick"] - MEM[12] < settled and adv(pos) < 0.88 and u < carry + (0.07 if onwards else 0.04) + 0.03 * max(0.0, min(5.0, press - 3.0)):
                return carry_on(what, 0.32 + 0.03 * min(8.0, press))
            # a man who is no dribbler lays the ball off when somebody is on his back
            if o is not None and (u > carry or player_state["dribbling"] < 14 and press < 3.0 and o[5] > 0.5 and hurried > 0.8):
                return play(o)
            return carry_on(what)
        # Not allowed to kick yet: he takes the ball where there is room for it.
        return carry_on(feet(0.0)[1], 0.7)

    # ---------- awareness ----------
    # Nobody is always awake and nobody finds the best place every time. Every four seconds a player draws anew;
    # his attributes and fresh legs decide how much the draw matters.
    if tick >= MEM[7]:
        MEM[6], MEM[7] = ((bp[0] * 37.7 + bp[1] * 91.3 + pos[0] * 53.9 + idx * 0.618) * 43.7) % 1.0, tick + 40
    luck = MEM[6]
    sense = player_state["off_ball" if attacking else "positioning"]
    sense *= 0.0425 + 0.000075 * player_state["sprint_energy"]
    lapse = max(0.0, 1.35 - 1.6 * sense)       # 0 for the best, 0.3 for an ordinary player, 0.7 for one who has no idea of it
    asleep = luck > 1.0 - 0.2 * lapse

    if tick - CALM[2] > 8 or kicker is not None:
        CALM[0], CALM[1] = bp[0], bp[1]
    goes_ = bp
    if not attacking and kicker is None:
        # They shift while the ball is on its way, not when it has arrived. How far ahead a man sees that is a matter of anticipation.
        n = int(0.5 * player_state.get("anticipation", player_state["skill"]))
        goes_ = path[min(len(path) - 1, n)][:2] if cid is None and len(path) else (bp[0], bp[1] + n * P[cid]["velocity"][1]) if cid is not None else bp
    CALM[0], CALM[1], CALM[2] = CALM[0] + 0.11 * (bp[0] - CALM[0]), CALM[1] + 0.16 * (max(0.0, min(H, goes_[1])) - CALM[1]), tick

    # ---------- team shape ----------
    apart_ = 1.0 + 1.5 * (T["between"] - 1.0)      # how far the lines stand from each other, 1 is usual
    tied_ = max(0.0, min(1.0, 5.5 * (1.0 - T["between"])))      # told to stay close: each line goes with the one behind it at once
    middles = [adv(p["position"]) for q, p in mates if int(q.split("_")[-1]) < len(S) and S[int(q.split("_")[-1])][0] in ("DM", "CM", "WM", "AM")]
    middle_ = sum(middles) / len(middles) if middles else None
    if attacking:
        n = 0
        while n < 3 and ba > KNOTS[n + 1]:
            n += 1
        k = max(0.0, min(1.0, (ba - KNOTS[n]) / (KNOTS[n + 1] - KNOTS[n])))
        a = ATTACK[line][n] + (ATTACK[line][n + 1] - ATTACK[line][n]) * k
        if line == "FB":
            a += 0.16 * (T["overlap"] - 0.45) * ba
        if line not in ("CB", "ST"):
            a += (0.06 + 0.3 * (T["commit"] - 0.8)) * ba     # how many men join the attack
        elif line == "CB":
            a += 0.1 * (T["line"] - 0.5) * ba
            if own_ball and cid is not None:
                a -= 0.04 * max(0.0, 1.0 - near_opp(P[cid]["position"]) / 5.0)      # all the way up only when the ball is sure
        a += T["forward"] * ba      # told to go forward, or to stay
        if line in ("FB", "WB", "DM", "CM", "WM", "AM") and ba > 0.3:
            # A side that drops leaves room in front of it: they move up into that, or the forwards are alone up there.
            a += min(0.07, max(0.0, off - 0.963 + 0.65 * (1.0 - ba))) * (0.5 if line == "DM" else 1.0)
        if line in ("CB", "FB", "WB", "DM") and middles and own_ball and ba > 0.3:
            # The back line follows the midfield up the pitch: what lies between the two belongs to the opponents once the ball is lost.
            ahead = sum(middles) / len(middles)
            a = max(a, min(a + 0.05, ahead - (0.06 if line == "DM" else 0.13) * T["between"], ba + 0.02))
        if quiet:
            a = 0.2 * 0.5 + 0.8 * a
        wide = {"CB": 1.1, "FB": 1.05, "WB": 1.05}.get(line, 1.0) * T["width"] * T["wider"]
        slide = 0.22
        if line in ("WG", "WM") and ba < 0.7 and T["inside"] >= 0 and T["wider"] <= 1.0 and [1 for x in (shape or S) if x[0] in ("FB", "WB")]:
            wide *= 0.78      # the full-back has the line: the two are never one behind the other, or the ball only goes up and down it
    else:
        # The block goes with the game, not with every pass. Only when the ball comes at them they do not wait.
        now_, ba = ba, min(adv(CALM), ba + 0.01)
        lo, hi = {"CB": (0.115, 0.67), "FB": (0.115, 0.68), "WB": (0.125, 0.69), "DM": (0.13, 0.50),
                  "CM": (0.14, 0.53), "AM": (0.27, 0.65), "WM": (0.17, 0.56), "WG": (0.23, 0.63), "ST": (0.45, 0.68)}[line]
        hi += 0.26 * (T["line"] - 0.5) if line in ("CB", "FB", "WB") else 0.34 * (T["press"] - 0.5)
        wide, slide = 0.67 * T["compact"], 0.42
        if line in ("CB", "FB", "WB"):
            wide *= 0.92 + 0.1 * min(1.0, abs(CALM[1] - cy) / 18.0)      # the ball in the middle can go to either side of him: closer together
        if quiet:
            hi = lo + 0.8 * (hi - lo)
        a = lo + (hi - lo) * ba
        # Three lines, as tracking data of real matches show them: the back line stays well behind the ball and
        # drops with it, the midfield stands in front of it, and nearly everybody is on the goal side of the ball.
        # they drop as soon as the ball starts to come, not when it is there
        # (how far a man on the ball gets in a moment, or where the pass goes: a short one is no reason to run)
        coming = min(0.09, max(0.0, -P[cid]["velocity"][0] * d * 18.0 / W)) if cid is not None else min(0.13, 0.7 * max(0.0, ba - adv(path[-1])))
        n = min(9.0, max(0.0, (ba - coming) * 10.0 - 0.5))
        k = min(8, int(n))
        back = DEPTH[k] + (DEPTH[k + 1] - DEPTH[k]) * (n - k)
        back += ba * (0.24 * (T["line"] - 0.5) - (0.08 if quiet else 0.0))
        if line in ("CB", "FB", "WB"):
            a = back - 0.02 * max(0.0, 1.0 - abs(ba - 0.5) * 4.0)
        elif line in LINES:
            # The midfield stands 7 m in front of them while the ball is far in our half, 8 m at the halfway line, 11 m beyond. Goal side of the
            # ball, too: 4 m with the ball 38 m from our goal, 9 m at the halfway line (tracking data). Who stands level with it guards nobody.
            a = back + LINES[line] * apart_ - 0.028 * max(0.0, 1.0 - abs(ba - 0.47) * 3.6) + ba * (0.04 + 0.2 * (T["press"] - 0.5))
            a -= (0.034 if line in ("WG", "AM") else 0.026) * max(0.0, 1.0 - max(0.0, abs(ba - 0.43) - 0.1) * 7.0) * max(0.3, min(1.5, 1.0 - 1.5 * (T["press"] - 0.4)))
        ba = now_
    if attacking and kicker is None:
        # Two of them press our two centre-backs: the holding midfielder drops between them and makes it three against two. They move apart and the
        # full-backs can go. Against one alone two are enough, and he stays where he is needed, in front of them. All look at the same moments.
        if DROPS[1] != (MEM[22], tick // 25):
            pairs_ = [n for n in range(1, min(len(S), len(shape or S))) if (shape or S)[n][0] == "CB" and me_id[:7] + str(n) in P]
            deep_ = [me_id[:7] + str(n) for n in range(1, len(S)) if (shape or S)[min(n, len(shape or S) - 1)][0] in ("DM", "CM") and me_id[:7] + str(n) in P and told(me_id[:7] + str(n), "drop") > 0]
            back_ = sum([adv(P[me_id[:7] + str(n)]["position"]) for n in pairs_]) / 2.0 if len(pairs_) == 2 else 0.0
            press_ = len([1 for o in opps if o["role"] != "GK" and adv(o["position"]) < max(back_ + 0.17, ba + 0.03)])
            DROPS[0], DROPS[1] = (deep_[0] if deep_ and len(pairs_) == 2 and press_ > (0 if DROPS[0] else 1) else None), (MEM[22], tick // 25)
        low_ = max(0.0, min(1.0, (0.62 - ba) / 0.1)) if DROPS[0] is not None else 0.0      # near their goal he is a midfielder again
        if low_:
            if me_id == DROPS[0]:
                a, side = a + low_ * (max(0.08, ATTACK["CB"][n] + (ATTACK["CB"][n + 1] - ATTACK["CB"][n]) * k - 0.012) - a), side * (1.0 - low_)
            elif line == "CB":
                side *= 1.0 + 0.95 * low_
            elif line == "FB":
                a += 0.07 * low_
            elif line in ("DM", "CM"):
                side *= 1.0 - 0.5 * low_      # the other one has the middle to himself
    # How far ahead of the ball a forward still helps: further up nobody finds him when it is won, and the side falls apart.
    within_reach = max(0.0, 1.5 + 22.0 * (T["between"] - 1.0) + 5.0 * (T["behind"] - 0.55) + 0.7 * (50.0 - ba * W) - 12.0 * (T["press"] - 0.4))
    # One forward waits near their last defenders. Of two it is the one who is the striker when they attack, not the
    # attacking midfielder who has joined him; of two strikers the one on the right.
    upfront = line == "ST" and side >= 0 and not attacking
    if line == "ST" and not attacking and shape:
        front = [k for k in range(min(len(shape), len(S))) if shape[k][0] == "ST" and (SLOTS_WITH or S)[k][0] == "ST"]
        if len(front) == 1:
            upfront = idx == front[0]
    if upfront:
        # stays up near the last defenders, for the ball behind them once we win it
        # but not further from his own back line than in real matches, or nobody reaches him: the whole team is 26 m long
        # The three lines belong together: he takes his height from the midfield as it stands now, not from where the ball is. Who is
        # no reader of the game notices late that they have gone back.
        a = min(max(a, off - 0.17 + 0.13 * T["behind"]), back + (0.2 + 0.1 * T["behind"]) * apart_, ba + within_reach / W)
        if middle_ is not None:
            a = min(a, middle_ + (0.1 + 0.08 * T["behind"]) * apart_ + 0.05 * lapse)
    elif line == "ST" and not attacking:
        a = min(a, back + 0.21 * apart_, ba + (within_reach - 6.0) / W)     # his partner drops off, in front of their holding midfielders
    y = cy + d * H * side * wide + ((bp[1] if attacking else CALM[1]) - cy) * slide
    if attacking and T["left"] and line not in ("CB", "WG", "WM"):
        y -= d * 1.6 * T["left"]        # more of them on the side the coach wants the attack to go down: there somebody is always free
    if not attacking and line in ("FB", "WB") and ba > 0.28 and side * d * (bp[1] - cy) > 0.0:
        # The full-back on the side of the ball looks after whoever waits at the line: two steps further out than the others allow.
        y += (1.8 if side * d > 0 else -1.8) * T["compact"] * min(1.0, abs(bp[1] - cy) / 12.0) * min(1.0, (ba - 0.28) * 8.0)
    if line in ("CB", "FB", "WB") and not attacking and ba < 0.28:
        # In front of their own goal the back line stands together, 16 to 22 m broad and shifted towards the ball: nobody
        # guards an empty wing there.
        # With the ball out on the wing it will come across: the far full-back is inside, at the far post, and not in the middle with the others.
        middle = gy + (0.45 - 0.23 * max(0.0, min(1.0, (abs(bp[1] - gy) - 10.0) / 6.0)) * max(0.0, min(1.0, (0.25 - ba) / 0.07))) * (bp[1] - gy)
        y += min(1.0, (0.28 - ba) / 0.1) * (max(middle - TUCKED, min(middle + TUCKED, y)) - y)
    if line == "ST" and not attacking:
        # a striker who presses waits near the ball, one who saves himself for the counter keeps away from it
        near_it = max(-0.3, min(0.5, T["press"] - 0.4))
        a, y = a + 0.8 * near_it * (ba + 0.04 - a), y + 0.9 * near_it * (bp[1] - y)
    stands_in = False
    def front_row():
        """Who takes which post up there: {id: post}. As without the ball everybody works out the same from what all can see. A striker between
        the centre-backs, a man at each end of the line, one or two in the space in front of it: then every one of their last four has somebody
        to look after, and none is free to help where the ball is. Whoever comes off his post is replaced before he is gone.
        Who is on his way somewhere counts as nearer to it: nobody turns round half way.
        """
        theirs_ = sorted([o["position"] for o in opps if o["role"] != "GK"], key=lambda t: -adv(t))
        if len(theirs_) < 8:
            return {}, None
        backs = sorted([t[1] for t in theirs_[:4]])
        middle, away = (backs[1] + backs[2]) / 2.0, backs[1] if abs(backs[1] - bp[1]) > abs(backs[2] - bp[1]) else backs[2]
        row1, row2 = sum([adv(t) for t in theirs_[:4]]) / 4.0, sum([adv(t) for t in theirs_[4:8]]) / 4.0
        men_ = {}
        for q, p in mates + [(me_id, player_state)]:
            n = int(q.split("_")[-1])
            if q != cid and p["role"] != "GK" and n < len(shape or S):
                men_[q] = ((shape or S)[n][0], p)
        # Two or three and the holding midfielder stay behind the ball.
        holds_ = sorted([(m[0] != "DM", told(q, "forward"), q) for q, m in men_.items() if m[0] in ("DM", "CM")])[:1]
        staying = [q for q, m in men_.items() if m[0] == "CB"] + [x[2] for x in holds_]
        lone = len([1 for q, m in men_.items() if m[0] == "CB"]) < 3        # only two at the back: one full-back goes, not both
        near_side = 1.0 if bp[1] > cy else -1.0
        todo = [("middle", at(off, gy + max(-11.0, min(11.0, middle + 0.3 * (away - middle) - gy)))),
                ("end", at(off, cy + near_side * 0.36 * H)), ("end", at(off, cy - near_side * 0.36 * H)),
                ("hole", at(0.6 * row1 + 0.4 * row2, gy + 0.3 * (bp[1] - gy)))]
        if ba > 0.48:
            todo.append(("hole", at(0.5 * row1 + 0.5 * row2, gy - near_side * 11.0)))
        out, spare = {}, None
        for post, t in todo:
            ways = []
            for q in sorted(men_):
                l_, p = men_[q]
                if q in out or q in staying or l_ not in POSTS[post] or post != "middle" and l_ not in ("ST", "AM", "WG") and told(q, "commit") + told(q, "forward") < 0.5:
                    continue        # the coach wants him to stay, or few of them forward
                if l_ == "FB" and (told(q, "overlap") < 0.2 or post == "hole" and told(q, "wider") > 0.8 or lone and [1 for k in out if men_[k][0] == "FB"]):
                    continue
                m = dist((p["position"][0] + 10.0 * p["velocity"][0], p["position"][1] + 10.0 * p["velocity"][1]), t) + POSTS[post][l_]
                if l_ == "ST" and told(q, "forward") < -0.05:
                    m += 9.0 if post == "middle" else -12.0 if post == "hole" else 0.0
                if l_ in ("WG", "WM") and told(q, "inside") > 0 and post != "middle":
                    m += 6.0 if post == "end" else -6.0
                if l_ == "FB":
                    m -= 12.0 * (told(q, "overlap") - 0.55)
                if post == "middle" and p["velocity"][0] * d < -0.25 and adv(p["position"]) < off - 0.03 and theirs_ and own_ball:
                    m += 6.0        # he is coming to meet the ball
                ways.append((m, q))
            ways = sorted(ways)
            if ways:
                out[ways[0][1]] = post
                if post == "middle" and len(ways) > 1 and dist(men_[ways[1][1]][1]["position"], t) < 16.0:
                    spare = ways[1][1]
        return out, spare

    if attacking and kicker is None and (tick >= FRONT["due"] or FRONT["due"] - tick > 10):
        got_ = front_row()
        FRONT.update({"who": got_[0], "next": got_[1], "due": tick - tick % 10 + 10})
    enough = attacking and len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba - 0.03]) > len([1 for o in opos if adv(o) < ba - 0.04]) + 1
    if line in ("DM", "CM") and T["target"] is None and kicker is None and (not attacking or ba > 0.45 and not enough):
        # A full-back who has gone forward leaves a gap: until he is back the nearest of the midfield stands in for him.
        # In attack he keeps deep on that side, without the ball he takes the place in the line.
        places_ = shape or S
        depth_ = back if not attacking else 0.0
        free_ = [(q, p) for q, p in mates + [(me_id, player_state)] if q != cid and int(q.split("_")[-1]) < len(places_) and places_[int(q.split("_")[-1])][0] in ("DM", "CM")]
        for q, p in sorted(mates, key=lambda x: x[0]):
            n = int(q.split("_")[-1])
            if n >= len(places_) or places_[n][0] not in ("FB", "WB") or not free_:
                continue
            gone = adv(p["position"]) > (max(ba, 0.62) if attacking else depth_ + 0.2)       # the line shifts over for a man who is late; only for one who is far away somebody leaves the midfield
            if not gone or dist(p["position"], bp) < 4.0 and not attacking:
                continue
            gap_y = cy - d * H * places_[n][1] * (0.72 if not attacking else 0.6) + (bp[1] - cy) * slide
            # level with the last two in attack: behind them he would guard nothing
            gap_ = at(depth_ if not attacking else max(min(0.55, ba - 0.18), sum(sorted([adv(m["position"]) for k, m in mates if m["role"] != "GK"])[:2]) / 2.0), gap_y)
            who = min(free_, key=lambda x: (dist(x[1]["position"], gap_), x[0]))[0]
            if not attacking and dist(p["position"], gap_) < dist(P[who]["position"], gap_) + 2.0:
                continue        # he will be back sooner than anybody could stand in for him
            free_ = [x for x in free_ if x[0] != who]
            if who == me_id and dist(pos, gap_) < 35.0:
                stands_in, a, y = True, adv(gap_), gap_y
                line = "DM" if attacking else "FB"
                break
    home = at(a, y)
    if HOOKS:
        if "position" in HOOKS:
            home = ask("position", home) or home
            a, y = adv(home), home[1]
        if kicker is None:
            hook = "loose_ball" if cid is None else "support" if own_ball else "defend"
            own = ask(hook, home) if hook in HOOKS else None
            if own is not None:
                return own

    # ---------- dead ball ----------
    if cid is None and kicker is not None:
        if restart is not None and restart["type"] == "goal_kick":
            if attacking and not goes_long():
                # Short: the centre-backs left and right of the area, the full-backs wide and higher, one in front of the box. So
                # broad that they cannot cover everybody, and whoever comes to press leaves somebody free.
                out_ = 1.0 if y > cy else -1.0
                spread_ = {"CB": (0.1, 14.0 if abs(y - cy) > 3.0 else 0.0), "FB": (0.24, H * 0.42), "WB": (0.27, H * 0.43), "DM": (0.23, min(6.0, abs(y - cy)))}.get(line)
                if spread_ is not None:
                    return stroll(at(spread_[0] + (0.08 if line == "CB" and spread_[1] == 0.0 else 0.0), cy + out_ * spread_[1]), 6.0, 0.5)
                return shift(apart(at(max(a, {"CM": 0.36, "AM": 0.46}.get(line, 0.52)), y)))
            if attacking:
                # The keeper kicks it long: nobody waits for it in front of him. All go up to where it comes down, close together.
                there_ = [p["position"] for q, p in mates if p["role"] == "FWD"]
                y_ = there_[0][1] if there_ else cy
                return stroll(apart(at(a + 0.08, y + (y_ - y) * 0.2)), 7.5, 0.45)
            if not attacking and line in ("CB", "FB", "WB"):
                # There is no offside from a goal kick: somebody has to be behind their last man.
                deep = min([adv(o["position"]) for o in opps if o["role"] != "GK"] or [1.0])
                if line == "CB" and deep - 0.02 < a:
                    return shift(apart(at(max(0.2, deep - 0.02), y)))
            if not attacking and adv(home) > 1.0 - 18.0 / W and abs(home[1] - gy) < 21.5:
                return shift(apart(at(1.0 - 18.0 / W, home[1])))      # outside their area until the ball is in play
        if attacking or restart is None or restart["type"] not in ("throw_in", "free_kick"):
            return shift(apart(home))
        if restart["type"] == "free_kick":
            t, him_ = down_the_line(restart["spot"])
            men = [(dist(p["position"], t) - (5.0 if S[int(q.split("_")[-1])][0] in ("FB", "WB") else 0.0), q) for q, p in mates + [(me_id, player_state)]
                   if S[int(q.split("_")[-1])][0] not in ("GK", "CB", "ST")] if t is not None else []
            if men and min(men)[1] == me_id:
                guards(t)
                return stroll(t, 4.0, 0.6)
        # Their throw-in or free kick is defended like any other ball: goal side, and everybody somebody, before it is played.

    # ---------- loose ball ----------
    hub, man = bp, cid      # where the ball is or arrives, and who has it then
    if cid is None and kicker is None:
        k, spot = reach(pos, 0.72)
        rank, first = 0, 99.0
        for q, p in mates:
            if p["role"] != "GK":
                there = reach(p["position"], 0.72)
                # a high ball comes down for everybody at the same time: the nearest goes
                soon = there[0] + 0.05 * dist(p["position"], there[1])
                rank += soon < k + 0.05 * dist(pos, spot)
                if soon < first:
                    first, hub, man = soon, there[1], q
        if not attacking and rank > 0 and tick - AIR[0] < 30:
            got_it = cuts_it_out()
            if got_it is not None:
                return got_it
        if MEM[15] and attacking:
            rank = 9        # he was offside when it was played: leave it to the others
        cross_in = (ba > 0.8 if attacking else ba < 0.2) and ball["height"] > 1.5 and k < 15      # in the air near a goal: whoever is close attacks it
        # Their pass: who reads the game badly sees only after a while where it goes.
        asleep_ = not attacking and dist(pos, spot) > 3.0 and tick - AIR[0] < 0.3 * (18.0 - player_state.get("anticipation", player_state["skill"])) * 2.0 * scatter(AIR[0] * 7919 + idx * 104729)
        if rank == 0 and not asleep_ and not attacking and ba > 0.17 and dist(pos, spot) > 4.0:
            # One of them has it before me: then I do not run after the ball but towards him, goal side, while it is still on its way.
            mine_ = on_its_way(player_state)
            theirs_ = min([(x[0], x[1]) for x in [on_its_way(o) for o in opps if o["role"] != "GK" and dist(o["position"], spot) < 30.0] if x is not None] or [(99, None)])
            if theirs_[1] is not None and theirs_[0] + 1 < (99 if mine_ is None else mine_[0]):
                there_, PUSH[0] = theirs_[1], ALL
                m = dist(there_, (own_x, gy)) + 0.1
                # How near? He takes it with his back to our goal when it comes from the other side of him: then somebody has to be at his back, or he
                # turns. Whoever can be there with the ball is close at his first touch, which may be a bad one. Too late for that he keeps off and waits.
                at_him, soon_ = (there_[0] + (own_x - there_[0]) / m, there_[1] + (gy - there_[1]) / m), 0.1 * theirs_[0]
                in_time_ = arrives(player_state, at_him, top(player_state)) < soon_ + 0.2
                away_ = 3.0 if not in_time_ else 0.6 if bv[0] * d < -0.3 * (bv[0] * bv[0] + bv[1] * bv[1]) ** 0.5 else 1.2
                t = (there_[0] + away_ * (own_x - there_[0]) / m, there_[1] + away_ * (gy - there_[1]) / m)
                most = 0.9 if away_ > 2.0 else 1.0
                return go(t, max(0.25, min(most, 0.3 + 0.06 * dist(pos, t) if away_ > 2.0 else 1.0, 10.0 * dist(pos, t) / (theirs_[0] + (3.0 if away_ > 2.0 else 0.5)) / top(player_state))))       # and not so fast that he runs past him
        if rank == 0 and not asleep_ or (rank == 1 and k < 15 and line not in ("CB",)) or cross_in and (rank < 4 and dist(pos, spot) < 9.0 if attacking else rank < 3 and dist(pos, spot) < 5.0):
            return meet()

    if tick - CORNER["seen"] < 61 and me_id in CORNER["plan"]:
        after = after_corner()
        if after is not None:
            return after

    if tick - THROW["seen"] < 24 and attacking and kicker is None and cid is None and THROW.get("box") is not None and ball["height"] > 0.8:
        # The long throw is in the air: they come from behind to where it comes down, or where it goes when it is headed on.
        PUSH[0] = ALL
        return go(past_him(THROW["box"]), 1.0 if adv(THROW["box"]) > 0.86 else 0.3) if dist(pos, THROW["box"]) > 0.8 else Hold()
    if tick - GUARD[0] < 12 and GUARD[1] is not None and kicker is None and not attacking and dist(pos, bp) > 5.0 and adv(GUARD[1]) < ba:
        return go(GUARD[1], 0.35)      # it has just been played: he stays in the way until he sees where to

    def stops_him(back_, came_, goal_):
        """He is past me. Do I pull him back? It costs a free kick and perhaps a card, and it stops them:
        worth it in midfield with nobody behind me, never in front of our goal, and not for a man who is booked."""
        cp, v = P[cid]["position"], P[cid]["velocity"]
        if player_state["yellow_cards"] > 0 or goal_ < 24.0 or ba < 0.165 and abs(cp[1] - gy) < 21.0:
            return False
        fast = -10.0 * v[0] * d
        beaten_ = adv(pos) > adv(cp) + 0.003 and fast > 2.5
        if not beaten_:
            return False
        lost_it = MEM[10] == me_id and since < 30       # I had it a moment ago, and I am cross with myself
        # A break: they come fast, and there are hardly more of us behind the ball than of them.
        breaks_ = beaten_ and fast > 3.5 and len(back_) <= max(3, len(came_) + 1)
        want = (0.32 if breaks_ else 0.07) + (0.05 if lost_it else 0.0) + (0.06 if ba > 0.66 else 0.0)       # up there a free kick costs nothing
        want *= 0.5 if goal_ < 32.0 else 1.0
        # His temper, and how hard the coach wants them to go in.
        want *= player_state["offensive"] / 11.0 * (1.0 + 0.08 * (13 - player_state.get("temperament", player_state["discipline"]))) * T["tackle"] * T["force"]
        return scatter(MEM[12] * 7919 + idx * 104729 + tick // 12) < want

    def forward_waits(cp):
        """A forward while they have the ball and he is not the one who closes it down: the man we find when we win it, the
        shadow on whoever they would turn to, or one more man who keeps the block short."""
        theirs = sorted([adv(o["position"]) for o in opps if o["role"] != "GK"], reverse=True)[:2]
        last_man = sum(theirs) / 2.0 if theirs else 0.9
        rest = [(q, (p["position"][0] + 6.0 * p["velocity"][0], p["position"][1] + 6.0 * p["velocity"][1])) for q, p in mates if p["role"] != "GK"]
        higher = [1 for q, t in rest if P[q]["role"] == "FWD" and (adv(t), q) > (adv(pos), me_id) and adv(t) > ba] or not upfront
        reach_ = min(last_man - 0.012, ba + (within_reach - (6.0 if higher else 0.0)) / W)
        if tied_ > 0.0:
            # Close together: he counts from his own last men as they stand now, not from the ball alone.
            reach_ = min(reach_, sum(sorted([adv(t) for q, t in rest])[:2]) / 2.0 + (34.0 - 11.0 * tied_) / W)
        could = {"block": (2.5 - 0.1 * dist(pos, home), home)}      # nobody passes through a short side
        # The outlet: in a gap, where a ball won now can find him.
        best, bs = home, -99.0
        for k in (-14.0, -7.0, 0.0, 7.0, 14.0):
            t = at(reach_, 0.6 * bp[1] + 0.4 * gy + k)
            s = 0.4 * min(8.0, near_opp(t)) + 0.3 * min(4.0, lane(cp, t)) - 0.1 * dist(pos, t)
            s -= 0.4 * max([8.0 - dist(m, t) for q, m in rest] + [0.0])        # nor where one of his own stands
            if s > bs:
                best, bs = t, s
        could["outlet"] = (bs + 3.0 * T["behind"] + (1.5 if T["won"] > 0 else 0.0) - (5.0 if higher else 0.0), best)       # one is enough
        for o in opps:
            # The man they would turn to: their holding midfielder first, the next centre-back only for a side that presses.
            t, v = o["position"], o["velocity"]
            t = (t[0] + 6.0 * v[0], t[1] + 6.0 * v[1])
            way, deep = dist(t, cp), (adv(t) - ba) * W
            if o["role"] == "GK" or o["player_id"] == cid or way < 5.0 or way > 28.0 or deep < -5.0 or deep > 24.0:
                continue
            spot = (t[0] + (cp[0] - t[0]) / way * 2.5, t[1] + (cp[1] - t[1]) / way * 2.5)
            s = (3.0 + 5.0 * T["press"]) * max(0.2, 1.0 - abs(t[1] - gy) / 26.0) * (1.0 if o["role"] != "DEF" else 1.3 * T["press"]) - 0.12 * dist(pos, spot)
            s -= 0.25 * max(0.0, (adv(spot) - reach_) * W)
            s -= 4.0 * max([1.0 / (1.0 + dist(m, spot) ** 2 / 12.0) for q, m in rest] or [0.0])        # somebody is on him already
            could[o["player_id"]] = (s, spot)
        if tick >= MEM[30] or MEM[31] not in could:
            names = sorted(could)
            best = max(names, key=lambda k: could[k][0] + (1.2 if k == MEM[31] else 0.0) + (0.5 + 2.0 * lapse) * (scatter(tick // 30 * 7919 + idx * 104729 + 31 * names.index(k)) - 0.5))
            MEM[30], MEM[31] = tick + 8, best
        spot = GOAL[0] = apart(could[MEM[31]][1])
        m = dist(pos, spot)
        if m < 3.0:
            return Hold() if m < 1.2 or near_opp(pos) > 2.0 else shift(spot)       # near enough: he stands and watches
        ahead_ = (adv(pos) - adv(spot)) * W         # the ball has gone past him: he comes back, the further the quicker
        if ahead_ > 3.0:
            HASTE[0] = max(HASTE[0], 0.5)
        return run(spot, min(0.5 + 0.2 * tied_, 0.22 + (0.035 + 0.035 * tied_) * max(ahead_, 0.45 * m)))

    # ---------- without the ball ----------
    if their_ball or not attacking:
        cp = P[cid]["position"] if their_ball else bp

        runs_at_us = their_ball and -P[cid]["velocity"][0] * d > 0.22 and ba < 0.7

        # Where a man who runs at us is going, half a second apart: on as he runs now, then more and more towards the goal (issue #457).
        route = [cp]
        if runs_at_us:
            vx, vy = P[cid]["velocity"]
            quick = (vx * vx + vy * vy) ** 0.5
            for k in range(7):
                x_, y_ = route[-1]
                m = dist((x_, y_), (own_x, gy)) + 0.1
                bend = min(0.35, 0.08 * k) if m < 50.0 else 0.04 * k
                vx, vy = (1.0 - bend) * vx + bend * quick * (own_x - x_) / m, (1.0 - bend) * vy + bend * quick * (gy - y_) / m
                route.append((x_ + 5.0 * vx, y_ + 5.0 * vy))

        def meets(p, fast):
            """In how many ticks somebody at `p` can be in his way, or 99."""
            for k in range(1, len(route)):
                if dist(p, route[k]) < 0.5 * fast * k - 0.4:
                    return 5.0 * k - 5.0 * min(1.0, (0.5 * fast * k - 0.4 - dist(p, route[k])) / (0.5 * fast))
            return 99.0

        def to_ball(p, fast=7.5):
            """How far `p` is from stopping the man on the ball. Against one who runs it is not the nearest who goes but who is in his way
            first: somebody he has just passed is near him and stops nobody."""
            if not runs_at_us:
                return dist(p, cp)
            k = meets(p, fast)
            return 0.75 * k if k < 99.0 else 24.0 + dist(p, cp)

        def hurts(p):
            """What an opponent with the ball at `p` is worth to them, in goals."""
            return 0.9 * 2.718 ** (-0.14 * dist(p, (own_x, gy))) + 0.03 * (1.0 - adv(p)) ** 2

        crossing = []
        if their_ball and ba < 0.32 and abs(cp[1] - gy) > 13.0:
            beside_ = 1.0 if cp[1] > gy else -1.0
            # Who nobody has to look after stands where the ball can come: near post, in the middle, far post, and at the edge of the area, where it is cut back to.
            crossing = [("near post", at(0.06, gy + 4.0 * beside_), 0.055), ("spot", at(0.095, gy - 1.0 * beside_), 0.075), ("far post", at(0.075, gy - 7.0 * beside_), 0.065)]
            if ba < 0.2:
                crossing.append(("edge", at(0.165, gy + 1.0 * beside_), 0.05))

        def line_of(q):
            """Where a team-mate plays without the ball."""
            n = int(q.split("_")[-1])
            return (shape or S)[n][0] if n < len(shape or S) else None

        def keeps(m, k):
            """How much somebody at `m` has the opponent `k` already: 1 next to him, 0 from 9 m. What all of them can see, not what he alone remembers:
            otherwise two of them think that he is theirs."""
            return max(0.0, min(1.0, 1.35 - 0.15 * dist(m, P[k]["position"]))) if k in P else 0.0

        def busy(m):
            """Has somebody at `m` a man of his own, apart from the one the ball goes to?"""
            return len([1 for o in opps if o["role"] != "GK" and o["player_id"] not in (cid, NEXT[2] if cid is None else None) and dist(o["position"], m) < 6.5 and adv(o["position"]) < ba + 0.02]) > 0

        def share_out():
            """Who takes whom: {id: opponent, "cover" or None}. Everybody works out the same from what all of them can see, so no two take
            the same man and no danger is left to "somebody". The greatest danger first, to the man who is best placed for it.

            A defender does not look for a man: his place in the block comes first. He has somebody only if he is in his zone. Who is with him
            keeps him, until he runs into the zone of the next, who then is so much nearer that he takes him over.
            """
            men = {}
            for q, p in mates + [(me_id, player_state)]:
                n = int(q.split("_")[-1])
                if p["role"] != "GK" and n < len(shape or S) and (shape or S)[n][0] != "ST":
                    men[q] = ((shape or S)[n][0], p["position"], top(p))
            goes_ = line_of(first) if first is not None else None       # the line of the man who goes to the ball
            if first in men and dist(men[first][1], aim_) < 12.0:
                del men[first]
            row_ = sorted([adv(m[1]) for m in men.values() if m[0] in ("CB", "FB", "WB")])
            height = row_[len(row_) // 2] if row_ else 0.15
            todo = []
            if aim_ is not None:
                c_ = route[min(2, len(route) - 1)] if their_ball else aim_       # the next one closes the gap he is heading for
                m = dist(aim_, (own_x, gy)) + 0.1
                deep_ = min(6.0, 0.5 * m)
                todo.append((9.0, "cover", (c_[0] + (own_x - c_[0]) / m * deep_, c_[1] + (gy - c_[1]) / m * deep_)))
                if crossing:
                    # Who has nobody to look after stands where a cross goes: at the near post, or in the middle in front of the keeper.
                    # If one of them waits there, whoever marks him is there as well: a second man would only be missing elsewhere.
                    todo += [(v, k, t) for k, t, v in crossing if not [1 for o in opps if o["player_id"] != cid and dist(o["position"], t) < 3.5]]
            for o in opps:
                t = (o["position"][0] + 8.0 * o["velocity"][0], o["position"][1] + 8.0 * o["velocity"][1])
                if o["role"] != "GK" and o["player_id"] != cid and adv(t) < ba + 0.15 and not (aim_ is not None and cid is None and o["player_id"] == NEXT[2]):
                    near_ = max(0.25, 1.0 - dist(t, cp) / 60.0)
                    todo.append((hurts(t) * near_, o["player_id"], t))
            out = {}
            for worth, k, t in sorted(todo, reverse=True):
                best, bs = None, 20.0 if k == "cover" else 13.0 if dist(t, (own_x, gy)) > 25.0 else 18.0       # within shooting distance nobody is left to himself, and somebody is always behind the man who goes
                for q in men:
                    if q in out:
                        continue
                    l_, m = men[q][:2]
                    # From how far he picks him up is what the coach wants: with man to man everybody has somebody, and keeps him.
                    man_ = told(q, "man") if k in P else 0.0
                    c = dist(m, t) - ((6.0 + 8.0 * max(man_, min(1.0, 2.5 * max(0.0, told(q, "mark") - 0.55)) if k in P else 0.0)) * keeps(m, k)) - 9.0 * (told(q, "mark") - 0.55) - 12.0 * man_
                    if man_ > 0.5:
                        if c < bs or c == bs and best is not None and q < best:
                            best, bs = q, c
                        continue
                    if l_ in ("CB", "FB", "WB"):
                        c += 0.8 * max(0.0, (adv(t) - height) * W - 7.0)       # in front of the line he is the midfield's man
                        c += 0.5 * max(0.0, abs(t[1] - gy) - 16.0) if l_ == "CB" else 0.0
                    else:
                        c += 1.5 * max(0.0, (height - adv(t)) * W + 1.0)       # behind it he is the back line's
                    if k == "edge" and l_ in ("CB", "FB", "WB") or k in ("spot", "far post") and l_ not in ("CB", "FB", "WB"):
                        c += 7.0       # the line guards the goal, the midfield the space in front of it
                    if k == "cover":
                        # Who covers? If one of the midfield goes, the next of the midfield: the line stays a line. If one of the line goes, the man
                        # beside him or the holding midfielder, whoever is nearer to the hole. Who has to turn round first comes too late.
                        # Nor does he leave a man of his own for it, if another has none.
                        c = dist(m, t) + 6.0 * (adv(m) > adv(aim_) - 0.01) + 4.0 * busy(m)
                        if l_ in ("CB", "FB", "WB"):
                            c += 3.0 if goes_ in ("CB", "FB", "WB") else 12.0 * max(0.0, min(1.0, ((adv(t) - height) * W - 4.0) / 6.0))       # close in front of the line he need not leave it
                    if c < bs or c == bs and best is not None and q < best:
                        best, bs = q, c
                if best is not None:
                    out[best] = k
            return out

        def near_to(spot):
            """How near the nearest of us is to it."""
            return min([dist(p["position"], spot) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK"])

        def way_out(at_him):
            """Where the third man of a hunt stands: in the pass to the nearest of them whom nobody has, a step nearer to him than to the ball."""
            free_ = [o["position"] for o in opps if o["role"] != "GK" and 5.0 < dist(o["position"], at_him) < 22.0 and adv(o["position"]) > adv(at_him) - 0.08
                     and not [1 for q, p in mates if p["role"] != "GK" and dist(p["position"], o["position"]) < min(3.5, dist(pos, o["position"]))]]
            if not free_:
                return None
            t = min(free_, key=lambda t: dist(t, pos) + 0.3 * dist(t, at_him))
            return (t[0] + 0.3 * (at_him[0] - t[0]), t[1] + 0.3 * (at_him[1] - t[1]))

        ways_ = {q: to_ball(p["position"], top(p)) for q, p in mates + [(me_id, player_state)] if p["role"] != "GK"}
        first, aim_ = None, cp if their_ball else None       # who goes to the man on the ball, or to the one it is on its way to, and where that is
        if cid is None and kicker is None and len(path) > 1:
            if tick % 3 == 0 or NEXT[0] < tick - 3:
                there_ = [(on_its_way(o), o["player_id"]) for o in opps if o["role"] != "GK" and dist(o["position"], path[-1]) < 25.0]
                NEXT[0], NEXT[1], NEXT[2] = tick, None, None
                for x, q in sorted([x for x in there_ if x[0] is not None])[:1]:
                    NEXT[1], NEXT[2] = x[1], q
            aim_ = NEXT[1]
        if aim_ is not None:
            # How they run now counts: who is on his way there already stays the first. All see that, so all come to the same.
            soon_ = {q: ways_[q] if runs_at_us else dist((P[q]["position"][0] + 4.0 * P[q]["velocity"][0], P[q]["position"][1] + 4.0 * P[q]["velocity"][1]), aim_) for q in ways_}
            if ba > 0.17 and [1 for q in ways_ if line_of(q) not in ("CB", "FB", "WB") and dist(P[q]["position"], aim_) < 7.0 and adv(P[q]["position"]) < adv(aim_) + 0.015]:
                # Nobody leaves the line, and the man he has there, for somebody whom one of the midfield can take: he would be free behind him.
                for q in soon_:
                    if line_of(q) in ("CB", "FB", "WB") and dist(P[q]["position"], aim_) > 2.5 and busy(P[q]["position"]):
                        soon_[q] = soon_[q] + 6.0
            first = min(sorted(soon_), key=lambda q: soon_[q])
        if tick >= SHARE["due"] or SHARE["cid"] != cid or SHARE["first"] != first:
            SHARE.update({"who": share_out(), "due": tick - tick % 10 + 10, "cid": cid, "first": first})
        covers = SHARE["who"].get(me_id) == "cover"
        mine = dist(pos, cp)
        # The ball is what he wants, and it is in front of the man, not in him: how far has his foot to go, round the man if he is in the way?
        between_ = max(0.0, min(1.0, 0.5 - ((bp[0] - cp[0]) * (pos[0] - cp[0]) + (bp[1] - cp[1]) * (pos[1] - cp[1])) / (0.7 * mine + 0.01)))
        foot_ = dist(pos, bp) + 0.6 * between_
        rank = len([1 for q in ways_ if ways_[q] < ways_.get(me_id, 99.0) - 0.2])
        if their_ball:
            rank = 0 if first == me_id else max(1, rank)
        if their_ball and ball.get("in_hands") and mine < 14.0 and kicker is None:
            # Nobody can take it from the keeper. Whoever stands in front of him turns round and goes back to where he is needed.
            t = at(min(a, adv(cp) - 15.0 / W), y)
            return go(t, 0.45 if mine > 6.0 else 0.6)
        engage = 1.0 if chase else 0.3 if drop else (0.43 + 0.62 * T["press"]) * (0.7 if quiet else 1.0)
        # Nobody watches for ever how the others pass it to and fro: after a while the block steps up.
        engage += (0.12 + 0.36 * T["press"]) * max(0.0, min(1.0, (tick - MEM[22] - 80.0) / 150.0))
        if their_ball and since < 50 and first is not None:
            # We have just lost it, and our men are out of place. Whoever is near the ball does not turn round and go home with the others: he stands
            # in the way and holds the man up until they are back, and the next one covers him. A side that is told to regroup leaves one there, if he is near.
            there_ = P[first]["position"]
            if dist(there_, cp) < (10.0 if T["lost"] >= 0 else 6.0) and adv(there_) < adv(cp) + 0.03 and (rank == 0 or covers and T["lost"] >= 0):
                engage = 1.0
        # Nobody wins the ball up there alone, and nobody can run all the time. They wait for the moment, and then they go together: it is played back, or to
        # a man at the touchline who has nowhere to go; he turns his back; it jumps away from him. How good the moment has to be, and how far up the
        # pitch they go for it, is a matter of how much the coach wants to press.
        if aim_ is not None and kicker is None and not ball.get("in_hands") and not quiet and 0.42 < adv(aim_) < 0.35 + 0.65 * T["press"]:
            sign_ = min(0.7, 0.3 + 3.0 * (adv(aim_) - ba + bv[0] * d * (tick - AIR[0]) / W)) * (cid is None and bv[0] * d > 0.4 and adv(aim_) > ba + 0.03) + 0.45 * (abs(aim_[1] - cy) > H / 2.0 - 9.0)
            if their_ball:
                if tick - MEM[12] < 4 and MEM[10] in P and P[MEM[10]]["team"] != team:
                    sign_ += min(0.7, 0.3 + 3.0 * (ba - adv(P[MEM[10]]["position"]))) * (ba > adv(P[MEM[10]]["position"]) + 0.03)
                sign_ += 0.5 * (dist(cp, bp) > 1.1) + 0.4 * (P[cid]["velocity"][0] * d > 0.12)
            near_ = sorted([dist(P[q]["position"], aim_) for q in ways_])
            if tick > max(HUNT["until"], HUNT["over"] + 40) and len(near_) > 2 and near_[0] < 18.0 and near_[2] < 25.0 and sign_ > 0.9 - 0.45 * T["press"]:
                HUNT.update({"since": tick, "until": tick + 40, "from": (adv(aim_), aim_[1])})
        if tick < HUNT["until"]:
            there_ = aim_ if aim_ is not None else bp
            if adv(there_) < HUNT["from"][0] - 0.11 or abs(there_[1] - HUNT["from"][1]) > 27.0:
                HUNT["until"], HUNT["over"] = tick, tick       # played through, or out of it to the other side: they give it up, all of them, and get back behind the ball
            elif tick + 12 > HUNT["until"] and near_to(there_) < 4.0 and tick - HUNT["since"] < 90:
                HUNT["until"] = tick + 12       # they have him: nobody lets go now
        hunting_ = 0.3 * (20.0 - player_state.get("anticipation", player_state["skill"])) < tick - HUNT["since"] and tick < HUNT["until"]      # some see it sooner than others
        pack = T["hunters"] + 1 if hunting_ and player_state["sprint_energy"] > 20 else T["hunters"]
        gave_up = tick - HUNT["over"] < 35.0 - 10.0 * T["press"]
        # Until then a side that presses stands high and close: one goes near the man on the ball and shows him the way to the touchline, the others have
        # everybody near him. That is what makes the next pass the one they wait for.
        waits_ = T["press"] > 0.5 and not hunting_ and not chase and since > 50 and kicker is None and adv(cp) > 0.5
        if waits_:
            pack, HUNT["waits"] = min(pack, 2), tick
        if hunting_:
            engage = 1.2
            if covers or rank < pack:
                HASTE[0], LOOK[0] = max(HASTE[0], 0.9), max(LOOK[0], 0.85)       # now it pays to run
        elif gave_up and rank and not covers:
            engage = min(engage, 0.3)
        if gave_up and line == "ST" and adv(pos) > ba + 0.03:
            PUSH[0], HASTE[0], LOOK[0] = 6.0, max(HASTE[0], 0.6), max(LOOK[0], 0.6)
        in_box = ba < 0.165 and abs(cp[1] - gy) < 20
        if line == "ST" and not (chase and mine < hunting_from) and (rank >= max(2, pack) or kicker is not None or mine > (22.0 if hunting_ else 14.0) or adv(cp) > engage or adv(pos) > ba + 0.04):
            return forward_waits(cp)
        # He has turned his back on us: he sees nobody, and cannot go past anybody. Whoever is next to him goes up to him, wherever it is.
        turned_ = their_ball and P[cid]["velocity"][0] * d > 0.1 and rank == 0 and mine < 8.0 and line != "ST" and adv(pos) < adv(cp) + 0.01
        if (their_ball and adv(cp) < engage or adv(cp) < 0.3 or turned_) and not ball.get("in_hands") and kicker is None:
            PUSH[0] = ALL if rank == 0 else QUICKLY if covers or rank == 1 and mine < 9.0 else 0.0
            # He runs to where the man will be when he gets there, not after him. What he knows of him is a moment
            # old: a straight run he follows easily, a stop or a cut sends him the wrong way until he has seen it.
            back_line_ = line in ("CB", "FB", "WB")
            reads = player_state.get("anticipation", player_state["skill"])
            lead_t, to_ = min(14.0, 1.3 * max(0.0, mine - 1.5)), cp
            if runs_at_us:
                # to where he can be in his way: a good reader sees it three seconds ahead, a poor one hardly one
                lead_t = min(6.0 + 1.3 * reads, max(lead_t, meets(pos, top(player_state))) if adv(pos) > adv(cp) - 0.02 else lead_t)
            if their_ball:
                if SEEN and (SEEN[-1][0] != cid or SEEN[-1][1] < tick - 1):
                    SEEN.clear()
                SEEN.append((cid, tick, cp, P[cid]["velocity"]))
                late_by = max(1, min(4, int(5.2 - 0.2 * player_state.get("anticipation", player_state["skill"]) + 0.5)))
                if len(SEEN) > 5:
                    SEEN.pop(0)
                was_ = SEEN[max(0, len(SEEN) - 1 - late_by)]
                ago = tick - was_[1] + lead_t
                to_ = (was_[2][0] + ago * was_[3][0], was_[2][1] + ago * was_[3][1])
                if runs_at_us and lead_t > 8.0:
                    there_ = route[min(len(route) - 1, int(lead_t / 5.0 + 0.5))]       # he will turn towards the goal sooner or later
                    to_ = (to_[0] + 0.05 * reads * (there_[0] - to_[0]), to_[1] + 0.05 * reads * (there_[1] - to_[1]))
            # Is somebody behind me? How many are we, how many are they? That decides whether I may go for the ball.
            goal_ = dist(to_, (own_x, gy)) + 0.1
            back_ = [p["position"] for q, p in mates if p["role"] != "GK" and adv(p["position"]) < adv(to_) - 0.01]
            covered = [1 for m in back_ if dist(m, cp) < 10.0]
            came_ = [o for o in opps if o["role"] != "GK" and o["player_id"] != cid and adv(o["position"]) < adv(cp) + 0.06]
            few = their_ball and not chase and len(back_) < 4 and len(came_) >= len(back_) + 1
            if their_ball and mine < 2.1 and foot_ < 2.0 and rank < 2 and ready and stops_him(back_, came_, goal_):
                return Tackle(target_player_id=cid, force=1.3 if T["force"] >= 1.0 else 1.0)
            if rank == 0 and few and goal_ > 25.0 and mine > 1.5 and adv(pos) < adv(cp) + 0.02:
                # They are more. Nobody can win the ball here: he drops, keeps the pass to the next man in his shadow, and gains time.
                other_ = min(came_, key=lambda o: dist(o["position"], (own_x, gy)) + 0.5 * abs(dist(o["position"], cp) - 12.0))["position"]
                keep_ = max(4.0, min(10.0, 4.6 + 0.32 * (goal_ - 28.0)))
                spot = (to_[0] + (own_x - to_[0]) / goal_ * keep_ + 0.3 * (other_[0] - cp[0]), to_[1] + (gy - to_[1]) / goal_ * keep_ + 0.3 * (other_[1] - cp[1]))
                quick_ = 10.0 * (P[cid]["velocity"][0] ** 2 + P[cid]["velocity"][1] ** 2) ** 0.5
                return go(spot, max(0.2, min(0.95, (0.85 * quick_ + 0.6 * dist(pos, spot)) / top(player_state))))
            if rank == 0 and not (runs_at_us and back_line_ and mine > 11.0 and adv(pos) < adv(cp)):       # the back line lets him come, in his way
                # He does not dive in: he gets in the way, waits for his moment, and goes when the ball is there to be won.
                carrier = P[cid] if their_ball else player_state
                loose = game_state["tick"] - MEM[12] < 6 or (carrier["velocity"][0] ** 2 + carrier["velocity"][1] ** 2) ** 0.5 > 0.55 or their_ball and dist(cp, bp) > 0.8
                moment = scatter((tick // 10) * 7919 + idx * 104729) < (0.16 + (0.22 if loose else 0.0) + (0.25 if chase or hunting_ else 0.0)) * T["tackle"] * (1.1 if covered else 0.8 + 0.02 * (13 - player_state.get("decisions", player_state["skill"])))
                if their_ball and foot_ < 1.8 * T["tackle"] and ready and moment:
                    booked = player_state["yellow_cards"] > 0
                    goalside = adv(pos) <= adv(cp) + 0.005
                    if (goalside or foot_ < 1.2 * T["tackle"]) and not ((booked or in_box) and not goalside) and not (booked and foot_ > 0.9) and (not in_box or foot_ < 1.2):
                        # careful in his own box and with a card, harder where the tactic asks for it
                        return Tackle(target_player_id=cid, force=0.2 if in_box else min(0.7, T["force"]) if booked else T["force"])
                # Between him and the goal, on the inside: outwards he may go. Without cover he keeps a metre more.
                wing_ = min(1.0, abs(to_[1] - gy) / 20.0)
                # Tracking data of real matches: whoever has come within 6 m is 3 to 3.5 m from the man a second later, alone or not, and
                # nearer when he stands still. Who has turned his back cannot go past: now he goes up to him.
                forward_ = -10.0 * P[cid]["velocity"][0] * d if their_ball else 0.0
                crosses_ = their_ball and ba < 0.33 and abs(to_[1] - gy) > 13.0 and not in_box       # from there it comes in: his foot has to be in the way of it
                keep_ = 2.0 if in_box else 1.6 if crosses_ else 2.3 if ba < 0.33 else 2.7
                if forward_ < -1.0 and not in_box:
                    keep_ = 1.4
                elif their_ball and mine < 4.0 and carrier["velocity"][0] ** 2 + carrier["velocity"][1] ** 2 < 0.05 and tick - MEM[12] > 6:
                    keep_ = 1.6 if [1 for m in back_ if dist(m, cp) < 12.0] else 2.0       # he stands, and cannot be past me before I have turned: up to him, step by step
                # A colleague who runs after him helps as well: he cannot stop and turn. Two against one, so he need not wait.
                chased_ = runs_at_us and [1 for q, p in mates if p["role"] != "GK" and dist(p["position"], cp) < 5.0 and adv(p["position"]) > adv(cp)]
                keep_ += (0.0 if covered or chased_ else 0.3 if ba < 0.17 else 0.5) - (0.3 if chased_ else 0.0) - 2.4 * (T["press"] - 0.5) * (0.4 if in_box else 1.0)
                keep_ += (0.1 if ba < 0.17 or chased_ else 0.16) * max(0.0, forward_ - 2.5)         # the faster he comes, the more room he needs to turn with him
                if their_ball and dist(P[cid]["position"], bp) > 1.1 and dist(pos, bp) < dist(P[cid]["position"], bp) + 2.0:
                    moment = True       # he has let it run too far: that is the moment
                keep_ = 0.6 if mine < 3.8 and moment else 1.2 if chase or hunting_ or goal_ < 13.0 else max(1.3, keep_) + (0.6 if waits_ else 0.0)
                side_ = (1.0 if gy > to_[1] else -1.0) * wing_ * (0.6 if covered else 1.3) * min(1.0, keep_ / 2.0)
                wx, wy = (own_x - to_[0]) / goal_, (gy - to_[1]) / goal_
                if mine > 3.0 and (pos[0] - to_[0]) * wx + (pos[1] - to_[1]) * wy > 0.3 * mine:
                    # He is on the right side of him already: straight at him, and only a little round towards the line to the goal.
                    wx, wy = wx + 1.5 * (pos[0] - to_[0]) / mine, wy + 1.5 * (pos[1] - to_[1]) / mine
                    m = (wx * wx + wy * wy) ** 0.5 + 0.01
                    wx, wy = wx / m, wy / m
                spot = (to_[0] + wx * keep_, to_[1] + wy * keep_ + side_)
                if their_ball and moment and mine < 3.8:
                    spot = (bp[0] + 2.0 * P[cid]["velocity"][0], bp[1] + 2.0 * P[cid]["velocity"][1])       # now he goes for the ball itself
                if mine < 8.0 and not moment and not chase and their_ball and adv(pos) < adv(cp) + 0.01:
                    # Near him he slows down and moves as he moves, instead of running past.
                    quick_ = 10.0 * (P[cid]["velocity"][0] ** 2 + P[cid]["velocity"][1] ** 2) ** 0.5
                    if mine > keep_ + 1.5 and adv(pos) < adv(cp) - 0.02 and forward_ > 2.5:
                        # Still too far off: the man comes to him by himself. He gives way more slowly than the other comes, and takes his speed from him.
                        return go((pos[0] - d * 3.0, spot[1]), max(0.2, min(0.7, (0.55 * forward_) / top(player_state))))
                    return go(spot, max(0.2, min(1.0, (0.9 * quick_ + 1.2 + 0.9 * dist(pos, spot)) / top(player_state))))
                return go(spot, 1.0 if chase and mine < hunting_from or mine < 9.0 or in_box or ba < 0.3 else 0.55 + 0.35 * T["press"])
            if runs_at_us and not in_box and adv(pos) < adv(cp) - 0.03 and mine > 4.5 and tick - MEM[12] > 3.0 + 0.9 * (20.0 - reads):
                # Of those who are still well in front of him (who is beside him already has his own work) the first steps into his way, whoever else is after him: he has to run into
                # somebody who is waiting. How many half seconds ahead he sees that way, and when he starts, is a matter of anticipation.
                sooner = [1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < adv(cp) - 0.03 and dist(p["position"], cp) > 4.5 and meets(p["position"], top(p)) < meets(pos, top(player_state)) - 0.3]
                sight = max(2, min(len(route) - 1, int(0.36 * reads + 0.5)))
                if not sooner:
                    PUSH[0] = ALL
                    ahead_ = [k for k in range(1, sight + 1) if dist(route[k], cp) > 3.5] or [sight]
                    k = min(ahead_, key=lambda k: dist(pos, route[k]) - 0.25 * dist(route[k], cp))
                    m = dist(pos, route[k])
                    if m < 18.0:
                        if adv(route[k]) < 0.16 and abs(route[k][1] - gy) < 21.0:
                            return go(route[k], max(0.25, min(0.7, 1.2 * m / (0.5 * k) / top(player_state))))       # in his own box he does not run into him: that is a penalty
                        return go(route[k], max(0.25, min(1.0, 1.6 * m / (0.5 * k) / top(player_state)))) if m > 0.8 else go((pos[0] - d * 3.0, pos[1]), 0.3)
            # One goes, one covers, and the line stays a line: who covers is the same for all of them, not simply the next one to the ball.
            if rank and covers and (pack > 1 or ba < 0.3) or rank == 1 and chase and line not in ("CB", "FB", "WB"):
                close = 5.5 - 2.0 * T["press"] + 2.0 * (line == "CB")       # near enough to be there when the first is beaten
                if their_ball and P[cid]["dribbling"] >= 17:
                    close = 3.0     # two against one
                if chase or hunting_ or runs_at_us and mine < 5.0:
                    close = 2.5     # hunting it back at once: both on him; or he has got past me: beside him, so that he cannot turn inside
                spot = (to_[0] - d * close, to_[1] + (gy - to_[1]) * (0.35 if back_line_ else 0.18))
                if back_line_ and adv(spot) > a + 3.0 / W:
                    spot = at(a + 3.0 / W, spot[1])       # he comes across behind him, he does not leave the line as well
                LOOK[0] = max(LOOK[0], min(0.7, 0.25 + 0.035 * dist(pos, spot)))       # behind him is nobody yet: he does not stroll there
                hard = 0.85 if hunting_ and mine > 4.0 or chase and 4.0 < mine < hunting_from or mine > 9 and ba < 0.35 else 0.6
                return run(spot, min(hard, 0.2 + 0.1 * dist(pos, spot) + (10.0 * (P[cid]["velocity"][0] ** 2 + P[cid]["velocity"][1] ** 2) ** 0.5 / top(player_state) if their_ball else 0.0)))       # once he is there he moves as the ball moves
            # The centre-backs stay where they are: then the next man goes instead.
            stay = len([1 for q, p in mates if int(q.split("_")[-1]) < len(S) and S[int(q.split("_")[-1])][0] == "CB" and dist(p["position"], cp) < mine]) if pack > 2 else 0
            if rank - stay < pack + (2 if all_hunt else 0) and (pack > 2 or all_hunt) and line not in ("CB",) and mine < (hunting_from if chase else 18.0 + 8.0 * (pack - 2)):
                # one more: he closes the side the ball could go to, and when they hunt he takes away the pass that is left, so that there is no way out
                turn = 1.0 if pos[1] > cp[1] else -1.0
                PUSH[0] = QUICKLY if pack > 2 else 0.0
                spot = (to_[0] - d * 2.0, to_[1] + turn * 4.0)
                if hunting_ and rank - stay == pack - 1:
                    spot = way_out(cp) or spot
                return go(spot, min(1.0 if all_hunt else 0.65 + 0.3 * (pack - 2), 0.35 + 0.09 * dist(pos, spot)))
        elif cid is None and kicker is None and pack > 1 and line not in ("GK", "CB") and len(path) > 1:
            # It is on its way to the next man. Who hunts with the first does not turn round and go home for that second: he goes there with it.
            there_ = aim_
            if there_ is not None and adv(there_) < engage:
                before_ = [q for q, p in mates if p["role"] != "GK" and dist(p["position"], there_) < dist(pos, there_) - 0.2]
                before_ = len([q for q in before_ if not (pack > 2 and int(q.split("_")[-1]) < len(S) and S[int(q.split("_")[-1])][0] == "CB")])
                m = dist(there_, pos)
                if covers or pack > 2 and 0 < before_ < pack and m < 18.0 + 8.0 * (pack - 2):
                    PUSH[0] = QUICKLY if pack > 2 or m < 9.0 else 0.0
                    aside_ = 0.0 if covers else 4.0 if pos[1] > there_[1] else -4.0      # the second behind the first, the third on the side it could go to
                    spot = (there_[0] - d * (4.5 if covers else 2.0), there_[1] + aside_)
                    if hunting_ and not covers and before_ == pack - 1:
                        spot = way_out(there_) or spot
                    if covers:
                        LOOK[0] = max(LOOK[0], min(0.7, 0.25 + 0.035 * dist(pos, spot)))
                        if line in ("FB", "WB") and adv(spot) > a + 3.0 / W:
                            spot = at(a + 3.0 / W, spot[1])
                    return go(spot, min(0.65 + 0.3 * (pack - 2), 0.35 + 0.09 * dist(pos, spot)))
        # He looks, asks what he could do now, and does what takes away most of the danger that the others leave open
        # (docs/thinking.md). His place in the team is one of the answers; the coach's instructions are weights in the choice.
        back_line = line in ("CB", "FB", "WB")
        sees = player_state.get("anticipation", player_state["skill"])
        wise = player_state.get("decisions", player_state["skill"])
        # The ball is past me, or about to be? He looks a moment ahead.
        ball_next = ba * W - (max(0.0, -bv[0] * d) if cid is None else max(0.0, -P[cid]["velocity"][0] * d)) * 6.0
        beaten = adv(pos) * W - max({"DM": 12.0, "CM": 14.0, "WM": 14.0, "AM": 17.0, "WG": 17.0}.get(line, 6.0), ball_next - GOALSIDE[line] - (1.5 if line in ("DM", "CM", "WM") else 0.0))
        if back_line and T["man"] == 0.0:
            # Out on the wing the ball can be level with them: from there nobody shoots, and on the goal line they would only be in their keeper's way.
            a = min(a, max(0.055 + 0.025 * max(0.0, min(1.0, (abs(bp[1] - gy) - 12.0) / 5.0)), (ball_next - GOALSIDE[line]) / W))       # the same for all of them: the line has one height
            home = at(a, y)
        elif beaten > 0.0 and mine > 4.0:
            a = min(a, max(0.055, adv(pos) - 0.02 - beaten / W))
            home = at(a, y)
        comes_fast = ba * W - ball_next > 2.0
        look_up = min([dist(p["position"], cp) for q, p in mates if p["role"] != "GK"] + [mine]) if their_ball else 4.0
        if line != "ST":
            # How far off the ball does the line stay? As far as the man on the ball can hurt them behind it. With time and his face to
            # them he plays it over them at once: they have gone back before he does, so that the ball comes down in front of them. With
            # somebody on him, or his back to them, he cannot: they stay closer, or step up. The forwards come down with them, or they are
            # offside. (Tracking data of real matches: 9 m off a ball 27 m from their goal, 16 m at 45, 23 at 62, 29 at 77; 3 m more or
            # less for a man with time and one under pressure.)
            free_ = max(0.0, min(1.0, (look_up - 2.0) / 5.0)) - 0.5
            if their_ball and P[cid]["velocity"][0] * d > 0.12 or cid is None and adv(path[-1]) > ba + 0.035:
                free_ = -0.5        # he turns away, or it is on its way back: nobody can hurt them now
            # A new man on the ball has to look up first, and pressure is there and gone: they judge it over a second, not by the touch.
            CALM[3] = CALM[3] + (0.4 if free_ < CALM[3] and free_ == -0.5 else 0.1) * (free_ - CALM[3])
            free_ = CALM[3]
            comes_down = adv(path[-1]) if cid is None else min(ba, ball_next / W + 0.005)      # a ball in the air counts from where it lands
            safe = max(4.0, 0.42 * comes_down * W - 1.3) + 5.5 * free_ * min(1.0, 2.5 * ba)
            if their_ball:
                safe += 0.12 * (P[cid]["passing"] - 13.0) * (free_ + 0.5)       # how far and how well he can play it
            quick_ones = sorted([-top(o) for o in opps if o["role"] != "GK" and adv(o["position"]) < ba])[:2]
            ours_ = [top(p) for q, p in mates + [(me_id, player_state)] if int(q.split("_")[-1]) < len(shape or S) and (shape or S)[int(q.split("_")[-1])][0] in ("CB", "FB", "WB")]
            if quick_ones and ours_:
                safe += max(-1.5, min(2.5, 14.0 * (-sum(quick_ones) / len(quick_ones) - sum(ours_) / len(ours_))))       # who is faster needs less of a start
            safe -= 4.0 * (told(me_id[:7] + "0", "sweep") - 1.0)      # a keeper who comes out looks after some of the space behind them
            safe -= 14.0 * (T["line"] - 0.55) * min(1.0, 2.0 * ba)       # what the coach wants
            safe -= (3.0 if hunting_ else -2.0 if gave_up else 0.0) * min(1.0, 2.0 * ba)       # they hunt: the line comes up behind them, or there is a hole between the two
            level_ = max(0.055, comes_down - safe / W)
        if back_line:
            # Not deeper than their last man: behind him is nothing to guard. But he does not pull them up beyond what is safe.
            last_ = min([min(adv(o["position"]), adv(o["position"]) + 8.0 * o["velocity"][0] * d / W) for o in opps if o["role"] != "GK"] or [a])
            if ba > 0.2:
                a = min(a, level_)
                a = max(0.055, a + max(0.0, min(last_ - 0.012, level_) - a) * max(0.0, min(1.0, 1.8 * T["line"] + 0.1)))        # a side that is told to stand deep lets him be
            home = at(a, y)
        elif line != "ST" and ba > 0.17:
            # The midfield stays in front of them: behind the line there is nobody whom they do not see better.
            # And they go down with it, so that nobody can turn and shoot in the space between the two.
            a += min(0.0, level_ - back) * min(1.0, 5.0 * (ba - 0.17))
            rear = sorted([adv(p["position"]) for q, p in mates if p["role"] != "GK"])[:2]       # a full-back who is still up does not count
            a = max(a, min(ba, sum(rear) / 2.0 + 0.04 - 0.012 * tied_))
            home = at(a, y)
        thrown = kicker is not None and restart is not None and restart["type"] == "throw_in"
        if back_line and thrown:
            # Nobody is offside from a throw-in: they stand behind whoever waits there.
            a = max(0.05, a - 0.08, min([a] + [adv(o["position"]) - 0.012 for o in opps if o["role"] != "GK" and dist(o["position"], cp) < 32.0]))
            home = at(a, y)
        if back_line and T["man"] == 0.0:
            # They move as one line, and the centre-backs lead it: a full-back who is still up does not lift it, he hurries back to it.
            row = []
            for q, p in mates + [(me_id, player_state)]:
                n = int(q.split("_")[-1])
                if n < len(shape or S) and (shape or S)[n][0] == "CB" and dist(p["position"], cp) > 4.0 and abs(adv(p["position"]) - a) < 0.14:
                    row.append(adv(p["position"]))
            if row:
                level = sum(row) / len(row)
                # and nobody judges the line to the metre, some less than others
                a = max(level - (0.075 if comes_fast else 0.045), min(level + 0.03, a)) + 0.04 * (luck - 0.5) * (0.4 + 0.7 * lapse + 0.04 * (13 - player_state["discipline"]))
                home = at(a, y)
        out_ = int(first.split("_")[-1]) if first is not None and first != me_id else 0
        if back_line and T["man"] == 0.0 and 0 < out_ < len(shape or S) and (shape or S)[out_][0] in ("CB", "FB", "WB") and dist(P[first]["position"], cp) < 7.0:
            # One of the line has gone to the ball: the others close up behind him, the man beside him most, and are a line again.
            his_y = cy - d * H * (shape or S)[out_][1] * wide + (CALM[1] - cy) * slide
            gone_ = max(0.0, min(1.0, max((adv(P[first]["position"]) - a) * W - 2.0, abs(P[first]["position"][1] - his_y) - 4.0) / 5.0))
            beside_ = not [1 for n in range(1, len(shape or S)) if n not in (idx, out_) and (shape or S)[n][0] in ("CB", "FB", "WB") and min(-side, (shape or S)[out_][1]) < (shape or S)[n][1] < max(-side, (shape or S)[out_][1])]
            y += gone_ * max(-6.0, min(6.0, (0.36 if beside_ else 0.2) * (his_y - y)))
            home = at(a, y)
        steps_up = False
        if line != "ST" and not thrown:
            # A pass takes a second, a line that has gone back 5 m does not come up again as quickly. So they do not answer every touch: up
            # they walk, back they go at a jog, and they run only when the ball is played behind them or somebody comes at them with it.
            if tick - PLACE[2] < 4:
                deep_ball = adv(path[-1]) * W < a * W + 8.0 if cid is None else (ba - a) * W < 18.0 and -P[cid]["velocity"][0] * d > 0.35
                # The man on the ball turns round, or it is played back: one calls, and all go up, until somebody can look up again.
                up_now = P[cid]["velocity"][0] * d > 0.12 if cid is not None else adv(path[-1]) > ba + 0.035
                if up_now and cid is None:
                    UP[0] = tick
                # Whoever gets it back there has to take it and look up first: so long they go on.
                steps_up = up_now = back_line and ba > 0.25 and (up_now or tick - UP[0] < 15)
                if steps_up:
                    # from where they are now: nobody goes on running back while the ball goes away
                    stand_ = [adv(p["position"]) for q, p in mates + [(me_id, player_state)] if int(q.split("_")[-1]) < len(shape or S) and (shape or S)[int(q.split("_")[-1])][0] in ("CB", "FB", "WB")]
                    stand_ = min(ba - safe / W, sum(stand_) / len(stand_))
                    a, PLACE[0] = max(a, min(stand_ + 0.02, ba - safe / W)), max(PLACE[0], stand_)
                early_ = free_ > 0.0 and (their_ball and -P[cid]["velocity"][0] * d > 0.12 or cid is None and adv(path[-1]) < ba - 0.03)
                down_, up_ = (0.6 if deep_ball else 0.42 if early_ else 0.3) / W, (0.35 if steps_up else 0.13 if back_line else 0.4) / W
                a = max(PLACE[0] - down_, min(PLACE[0] + up_, a))
                y = max(PLACE[1] - 0.4, min(PLACE[1] + 0.4, y))
            PLACE[0], PLACE[1], PLACE[2] = a, y, tick
            home = at(a, y)
        if T["target"] is not None and not asleep:
            # one opponent of his own: with him wherever he goes, except far up the pitch
            him = opponent(T["target"])
            if him is not None and adv(him["position"]) < 0.72:
                t, v = him["position"], him["velocity"]
                spot = (t[0] + 4.0 * v[0] - d * 1.4, t[1] + 4.0 * v[1] + (gy - t[1]) * 0.06)
                return go(spot, min(1.0, 0.3 + 0.1 * dist(pos, spot)))
        hunt = chase or hunting_ or T["press"] > 0.55 and adv(cp) > 0.45 and not quiet

        def holds(m, t):
            """How well a man at `m` does the job at `t`: 1 on the spot, a half 3.5 m away."""
            return 1.0 / (1.0 + ((m[0] - t[0]) ** 2 + (m[1] - t[1]) ** 2) / 12.0)

        whose = SHARE["who"].get(me_id)

        others = [(p["position"][0] + 4.0 * p["velocity"][0], p["position"][1] + 4.0 * p["velocity"][1]) for q, p in mates if p["role"] != "GK"]
        nearest = min([dist(m, cp) for m in others + [pos]])
        room_ = max(0.0, min(1.0, (nearest - 1.5) / 6.0)) if their_ball else 0.5       # of the man on the ball: 0 somebody is on him, 1 he has time to look up
        backs = sorted([adv(p["position"]) for q, p in mates if int(q.split("_")[-1]) < len(shape or S) and (shape or S)[int(q.split("_")[-1])][0] in ("CB", "FB", "WB")])
        behind_us = backs[len(backs) // 2] if backs else 0.1       # where the back line stands
        jobs = {}
        if their_ball:
            # Behind whoever closes him down: in case he gets past.
            m = dist(cp, (own_x, gy)) + 0.1
            deep_ = min(6.0, 0.5 * m)
            # He covers the gap the man is heading for. How far ahead he sees it is a matter of anticipation.
            c_ = route[min(len(route) - 1, max(0, int(0.25 * player_state.get("anticipation", player_state["skill"]) - 1.0)))]
            t = (c_[0] + (own_x - c_[0]) / m * deep_, c_[1] + (gy - c_[1]) / m * deep_)
            # If nobody stands between the ball and the goal, that comes first.
            shut = [1 for m in others + [pos] if 0.0 < adv(m) < ba and abs((m[1] - cp[1]) - (gy - cp[1]) * (ba - adv(m)) / max(ba, 0.01)) < 5.0]
            for k, t_, v in crossing:
                jobs[k] = (v, t_, 20.0)
            jobs["cover"] = (hurts(t) * (0.3 + 0.03 * max(0.0, P[cid]["dribbling"] - 10.0)) * (1.0 if shut else 2.5), t, 6.0)
        for o in opps:
            t, v = o["position"], o["velocity"]
            if o["role"] == "GK" or o["player_id"] == cid or dist(t, pos) > 32.0 and adv(t) > 0.25:
                continue
            look = 5.0 + 0.5 * sees - max(0.0, min(9.0, 4.0 + 0.45 * (o.get("off_ball", 12) - player_state["positioning"])))
            if crossing and adv(t) < 0.2:
                look = min(look, 6.0)       # in front of the goal he goes with him step by step: a run there turns quickly
            t = (max(0.5, min(W - 0.5, t[0] + look * v[0])), max(0.5, min(H - 0.5, t[1] + look * v[1])))       # where he will be, as far as this man can tell
            way = dist(cp, t)
            comes = (0.35 + 0.65 * room_) * max(0.12, 1.0 - max(0.0, way - 8.0) / 50.0)
            level_ = min(ba, a if back_line else behind_us)
            if adv(t) < level_ - 0.02 and adv(o["position"]) < level_ - 0.01 and not thrown:
                comes *= 0.35 if back_line else 0.15       # he is offside, as long as nobody goes back to him
            if adv(t) < 0.17 and abs(t[1] - gy) < 20.0:
                comes = max(comes, 0.45)        # in front of the goal everybody has his man, wherever the ball is
            elif whose == o["player_id"] and ba < 0.35 and dist(t, (own_x, gy)) < 25.0:
                comes = max(comes, 0.6)     # and at the edge of the area too: from there he shoots
            if T["man"] and (dist(o["position"], pos) < 14.0 or MEM[31] == o["player_id"]):
                comes = max(comes, (0.8 if MEM[31] == o["player_id"] else 0.5) * T["man"])         # told to follow a man: he stays his, wherever the ball is
            runs = -v[0] * d > 0.4 and dist(o["position"], pos) < 6.0        # he starts, and I am with him: I go along
            worth = comes * hurts(t) * (1.0 if not runs else 1.8 if back_line else 1.3) * (1.0 + 0.2 * star(o)) * ((2.6 if chase or hunting_ else 1.6) if hunt and way < 22.0 else 1.0)
            worth *= 1.0 + 1.6 * (T["mark"] - 0.55)      # the coach wants them tight, or off their men
            worth *= 1.0 + (scatter(idx * 104729 + int(o["player_id"].split("_")[-1]) * 7919 + (tick + 3 * idx) // 40) - 0.5) * max(0.0, 1.2 - 0.055 * wise)      # he may misjudge it
            # Close to him in front of the goal; further out near enough to be there when the ball comes, and to see it.
            gap = T["gap"] * (1.0 - 0.35 * T["man"]) * (0.7 if adv(t) < 0.17 else 1.0 if hunt else 1.0 + 1.4 * max(0.0, 1.0 - 1.5 * (T["mark"] - 0.55)) * max(0.0, min(1.0, (adv(t) - 0.2) * 6.0)))
            m, w = dist(t, (own_x, gy)) + 0.1, way + 0.1
            to_goal, to_him = 0.85, 0.35
            if crossing and adv(t) < 0.2:
                to_goal, to_him, gap = 0.6, 0.7, 0.85 * gap      # a cross is coming: at arm's length and on the side of the ball, so that he is at it first
            spot = (t[0] + gap * (to_goal * (own_x - t[0]) / m + to_him * (cp[0] - t[0]) / w), t[1] + gap * (to_goal * (gy - t[1]) / m + to_him * (cp[1] - t[1]) / w))
            if back_line and T["man"] == 0.0 and adv(t) > 0.17 and not thrown:
                # The opponent decides how far to the side he stands, the line how deep. He leaves it for a man who has started, or who can
                # have the ball at his feet in a moment.
                # Within shooting distance he does not wait for that: the ball needs a second to come, and then it is too late to step out.
                near_ball = max(0.0, min(1.0, (17.0 - way) / 7.0), min(1.0, (27.0 - dist(t, (own_x, gy))) / 5.0) * min(1.0, (32.0 - way) / 7.0))
                high = a + (near_ball * max(0.0, min(0.09, adv(spot) - a)) if whose == o["player_id"] else 0.0)
                spot = at(max(a - (0.05 if runs else 0.008), min(high, adv(spot))), spot[1])
            if not back_line and adv(spot) < behind_us - 0.015 and not (runs and MEM[31] == o["player_id"]):
                worth *= 0.12       # who runs behind the back line is theirs: he hands him over
            if line in ("WG", "WM", "AM") and adv(spot) > ba - 0.01 and not hunt and T["man"] == 0.0:
                worth *= 0.35       # who stands level with the ball or behind it hurts nobody yet: from inside he sees both, and the block stays short
            if comes_fast and adv(spot) > adv(pos) + 0.03:
                worth *= 0.5        # not away from the goal while the ball comes at it
            jobs[o["player_id"]] = (worth, spot, way)
        # His own part of the work, and what he sees besides: the danger that the others have in hand counts for nothing.
        open_ = {}
        taken = [x for q, x in SHARE["who"].items() if q != me_id and x is not None]
        idle = [p["position"] for q, p in mates if p["role"] != "GK" and SHARE["who"].get(q) is None] if whose is None else []
        for k in sorted(jobs, key=lambda k: -jobs[k][0])[:2 + wise // 3]:
            # What nobody has been given is for the nearest of those who have nothing to do. If all of them went, they would stand in a heap.
            next_ = whose is None and dist(jobs[k][1], (own_x, gy)) < 28.0 and not [1 for m in idle if dist(m, jobs[k][1]) < dist(pos, jobs[k][1]) - 0.5]
            open_[k] = jobs[k][0] * (1.0 if k == whose else 0.04 if k in taken else 0.35 if next_ else 0.08)
        if whose in jobs and whose not in open_:
            open_[whose] = jobs[whose][0] * 0.7      # he sees him late
        # How much his place in the team counts against that: more for those further forward, less for a side that marks its men.
        zone = 0.013 * (1.0 if back_line or line in ("DM", "CM") else 1.3) * max(0.3, 1.0 - 1.4 * (T["mark"] - 0.55)) * (0.5 if hunt else 1.0) * (1.0 - 0.8 * T["man"])

        def use(p):
            """What it is worth to be at `p`: the danger he takes away there, less what he gives up for it."""
            got = sum([open_[k] * holds(p, jobs[k][1]) for k in open_])
            got -= zone * (dist(p, home) / 10.0) ** 2 + 0.0004 * dist(pos, p)
            if not back_line and ba > 0.2:
                got -= 0.004 * max(0.0, (behind_us - adv(p)) * W - 1.0) ** 2       # behind them he only plays everybody onside
            if back_line:
                deeper = (a - adv(p)) * W
                got -= 0.004 * max(0.0, deeper - 1.0) ** 2 * min(1.0, max(0.0, ba - 0.1) * 8.0) if deeper > 0.0 else 0.0004 * -deeper + 0.00016 * deeper * deeper        # he plays everybody onside, or leaves a gap
            return got

        if tick >= MEM[30] or MEM[32] != cid or MEM[31] != "home" and MEM[31] not in jobs:
            best, bs = "home", use(home) + (0.0015 if MEM[31] == "home" else 0.0)
            for k in open_:
                if k in taken and k != whose:
                    continue        # a colleague has him: two on one man leave another one free. Who is to have two on him is the coach's choice (`pressers`, `mark`)
                u_ = use(jobs[k][1]) + (max(0.0015, 0.35 * open_[k]) if MEM[31] == k else 0.0)      # what he has begun he finishes
                if u_ > bs and not asleep:
                    best, bs = k, u_
            if (T["man"] > 0.5 or T["mark"] > 0.8 and MEM[31] == whose) and whose in P and whose in jobs and not asleep:
                best = whose        # he has been told to stay with his man, or tight with the one he has: then his place in the block does not count
            MEM[30], MEM[31], MEM[32] = tick + 3 + (20 - wise) // 4, best, cid
        job = MEM[31]
        runs_mine = job in P and -P[job]["velocity"][0] * d > 0.4
        # How hard he runs home, one rule for all. He starts back at once, and so a jog is enough. He runs only if it comes at us and he can
        # still matter. The back line is stricter with itself: as long as one of the four is still up there is no line, and the gap
        # next to him is where they play.
        back_to = jobs[job][1] if job in jobs else home
        way_home = (adv(pos) - min(adv(back_to), a if back_line and not runs_mine else 1.0)) * W
        burns = comes_fast and mine < 30.0 and kicker is None
        if back_line:
            hurry_ = min(0.85 if burns or ba < 0.35 else 0.74 if way_home > 8.0 else 0.62, 0.32 + 0.05 * way_home) if way_home > 2.0 else 0.0
        else:
            # In front of the ball a midfielder is of no use: first behind it, at a run, and there he has time again.
            wrong_side = line in ("DM", "CM", "WM") and adv(pos) > ba - 0.035 and ba < 0.62 and mine < 40.0
            hurry_ = min(0.66 if burns or wrong_side else 0.48, (0.4 if wrong_side else 0.38 if burns else 0.3) + 0.013 * way_home) if way_home > 5.0 and not quiet else 0.0
            if way_home > 3.0 and ba < 0.55 and adv(pos) > ba - 0.06:
                # The ball is on its way to our goal and he is not behind it yet: this is the run that costs strength, and he makes it.
                hurry_ = max(hurry_, min(RUNS_BACK, 0.36 + 0.03 * way_home))
        if player_state["sprint_energy"] < 25:
            hurry_ = min(hurry_, 0.6 if back_line else 0.4)
        if gave_up and way_home > 1.5 and mine > 4.0:
            PUSH[0] = max(PUSH[0], 6.0)       # he stops and turns at once, he does not run on
        if (drop or gave_up) and way_home > 1.5:
            hurry_ = max(hurry_, 0.55)      # told to get back first: all of them, at once
        if kicker is not None:
            HASTE[0] = 0.42      # the ball is dead: he has seen it coming and walks or jogs there
            hurry_ = max(0.15, min(HASTE[0], in_good_time(back_to, 3.5 if restart is not None and restart["type"] == "throw_in" else 4.5)))
        HASTE[0] = max(HASTE[0], hurry_)
        if job != "home" and job in jobs and not asleep:
            worth, spot, way = jobs[job]
            # He moves with the block. For the man he looks after he shifts within it, but not for every step of one who cannot have the
            # ball yet: the nearer the ball can be, the closer he watches.
            care_ = max(0.2, 1.0 - 1.8 * (T["mark"] - 0.55) - 0.6 * T["man"])       # tight: he goes with him step by step, loose: he lets him have a few metres
            slack_ = 0.0 if way < 9.0 or runs_mine or adv(spot) < 0.17 else min(3.0, 0.6 + 0.09 * way) * care_
            if ASIDE[2] != job or dist((spot[0] - home[0], spot[1] - home[1]), ASIDE[:2]) > slack_:
                ASIDE[0], ASIDE[1], ASIDE[2] = spot[0] - home[0], spot[1] - home[1], job
            spot = (home[0] + ASIDE[0], home[1] + ASIDE[1])
            if way > 6.0 and adv(spot) > 0.17:
                spot = apart(spot, 5.0)
            m, GOAL[0] = dist(pos, spot), spot
            if m < (2.0 if kicker is not None and adv(spot) > 0.2 else 0.8) or not comes_fast and not runs_mine and worth < 0.03 and m < (2.5 * care_ if worth < 0.012 and way > 12.0 else 0.8 + 0.05 * way * care_):
                return Hold()       # near enough: he watches, and moves when it matters
            # He is there when the ball can be there, no sooner; the more it matters the less he leaves to chance.
            soon_ = max(7.0, (way / 1.4 + 4.0) * (0.6 if all_hunt else 1.0))
            serious = 1.0 if all_hunt and way < 22.0 else min(1.0, worth / 0.03)
            close_, with_him_ = 0.0, 0.0
            if job in P:
                close_ = max(T["man"], min(1.0, max(0.0, 2.5 * (T["mark"] - 0.55))) * max(0.0, min(1.0, (38.0 - way) / 10.0)))      # told to stay with him, or tight, he is there before it matters
                serious, soon_ = max(serious, close_), soon_ * (1.0 - 0.5 * close_)
                HASTE[0], LOOK[0] = max(HASTE[0], 0.75 * close_), max(LOOK[0], 0.75 * close_)       # and he does not stand and look first what happens
                # His man moves: he goes with him at once and as fast, or he is always the same few metres behind.
                v_ = P[job]["velocity"]
                with_him_ = close_ * max(0.0, v_[0] * (spot[0] - pos[0]) + v_[1] * (spot[1] - pos[1])) / m * 10.0 / top(player_state)
            if job in P and adv(spot) < 0.19 and abs(spot[1] - gy) < 18.0 and (crossing or cid is None and adv(path[-1]) < 0.2):
                # It can be in front of our goal in a second. He is with his man before it is kicked, not when it comes down, and first of
                # all between him and the goal: from there he sees both, has an arm on him, and steps in front of him for the ball.
                him_ = P[job]["position"]
                soon_, serious = 4.0 if dist(pos, (own_x, gy)) > dist(him_, (own_x, gy)) - 0.3 else 6.0, 1.0
            if kicker is not None:
                return go(spot, hurry_)
            PUSH[0] = ALL if runs_mine and dist(P[job]["position"], pos) < 6.0 else QUICKLY if way < 7.0 or adv(spot) < 0.19 and way < 30.0 or close_ > 0.3 else 0.0
            needed = mine < 9.0 or adv(spot) < 0.2 or runs_mine and (back_line or dist(P[job]["position"], pos) < 8.0) or mine < (24.0 if back_line else 16.0) and len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba - 0.02]) < 4
            return go(spot, max(0.18, hurry_, min(1.0 if needed else BRISK, serious * (m * 10.0 / soon_ / top(player_state) + 0.07 + with_him_) + (1.0 - serious) * min(0.5, 0.13 + STRIDE * m))))
        # A sprint costs more than it brings when enough others are back, or the ball is too far off for him to matter (issue #378).
        others_back = len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba - 0.02])
        matters = mine < 9.0 or others_back < (5 if back_line else 4) and mine < (24.0 if back_line else 16.0) or ba < 0.3 and adv(pos) > ba + 0.02 and mine < 13.0 or all_hunt and mine < 16.0
        # His place in the team.
        def homeward(speed):
            """Back to his place; two who run home next to each other keep a few metres between them."""
            beside_ = [1 for q, p in mates if p["role"] != "GK" and dist(p["position"], pos) < 3.5]
            if kicker is not None:
                speed = hurry_
            if not matters:
                speed = min(speed, BRISK)
            return run(apart(home), speed) if beside_ else go(apart(home), speed)

        late = (adv(pos) - adv(home)) * W
        if line != "ST" and ba < 0.65 and kicker is None and dist(pos, home) > 3.0:
            PUSH[0] = max(PUSH[0], 2.5)       # the ball has gone to the other side: he sets off with the others
        if comes_fast and mine < 35.0 and (back_line or beaten > 0.0):
            PUSH[0] = max(PUSH[0], QUICKLY)
        if back_line and cid is None and kicker is None and path[-1][0] * d < pos[0] * d + 3.0:
            PUSH[0] = ALL       # it is played behind them: they turn and run
        if beaten > 0.0 and mine > 4.0:
            # Can he still do something about this attack? He sprints only if the ball runs at a thin defence and he is near
            # enough to matter. Otherwise he jogs home, more slowly while nothing happens.
            coming_ = ba * W - ball_next
            thin = len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < ba - 0.02]) < (6 if back_line else 5)
            if all_hunt and mine < 16.0 or coming_ > 2.0 and thin and mine < (24.0 if back_line else 18.0):
                return homeward(min(0.95 if player_state["sprint_energy"] > 20 else 0.72, 0.45 + (0.07 if back_line or mine < 12.0 else 0.035) * beaten))
            if back_line and coming_ > 1.8:
                # The line goes back as fast as the ball comes at it, facing it as long as it can.
                return homeward(max(0.5, min(1.0, (coming_ / 0.6 + 0.5 * beaten) / top(player_state))))
            return homeward(max(hurry_, 0.5 if coming_ > 1.8 or back_line else 0.38))
        if back_line and late > 1.0 and comes_fast:
            return homeward(max(0.3, min(1.0, ((ba * W - ball_next) / 0.6 + 0.6 * (late - 1.0)) / top(player_state))))
        if late > (1.5 if back_line else 3.0 - 1.5 * tied_) and line != "ST":
            return homeward(max(hurry_, min(0.55 + 0.15 * tied_, HURRY + (0.02 + 0.02 * tied_) * late)))
        if steps_up and late < -0.2 and not comes_fast:
            PUSH[0] = max(PUSH[0], QUICKLY)
            return go(at(a + 3.0 / W, home[1]), 0.5)       # up, all of them, until somebody can play it behind them again
        if back_line and late < -0.8 and ba > 0.25 and (P[cid]["velocity"][0] * d > 0.12 if cid is not None else adv(path[-1]) > ba + 0.035):
            return homeward(0.32)          # up, all of them
        if back_line and late < -2.0 and ba > 0.25 and (cid is None or P[cid]["velocity"][0] * d > -0.15):
            return homeward(min(0.75, 0.25 + 0.05 * -late))         # the others have stepped up: he does not stay behind them
        astray = back_line and ba < 0.3 and (adv(pos) < a - 0.025 or abs(pos[1] - home[1]) > 5.0)
        return shift(apart(home), astray or adv(pos) > ba + 0.03 and a < adv(pos) - 0.05)

    # ---------- support in attack ----------
    # He looks, lists what he could do now, and does what brings most that nobody else already brings (docs/thinking.md).
    # Keeping his place, which moves with the ball, is one of the answers and the usual one. Everything is weighed in
    # points of 1/80 goal; roles and the coach's instructions are weights in the choice.
    if tick < MEM[25] and cid != me_id and dist(pos, hub) < 25.0:
        # after his throw-in he steps onto the pitch and stays near the line: whoever got the ball can give it back to him
        return go((pos[0] + 0.15 * (hub[0] - d * 5.0 - pos[0]), 4.0 if pos[1] < cy else H - 4.0), 0.3)
    level = max(off, ba, 0.5)
    late_ = (adv(pos) - level) * W
    if cid != me_id and late_ > 0.5 and (own_ball or ball["velocity"][0] * d < 0.5 or ba > adv(pos)):
        # offside he is of no use to anybody: back at once, in an arc across the line of the defenders
        HASTE[0], MEM[5] = 1.0, 0
        return run(at(level - 0.02, pos[1] + (4.0 if pos[1] < bp[1] else -4.0)), min(0.9, 0.45 + 0.06 * late_))

    # What he sees. The man on the ball: has he time to lift his head, does he look forward?
    calm = near_opp(hub)
    head_up = max(0.0, min(1.0, (calm - 1.2) / 3.5))
    if own_ball:
        head_up *= (0.6 if tick - MEM[12] < 4 else 1.0) * (0.5 if P[cid]["velocity"][0] * d < -0.25 else 1.0)
    pace_ = P[cid]["velocity"][0] * d if own_ball else 0.0
    # The others: where they will be in a moment. The better he reads the game, the further he looks ahead.
    look = 3.0 + 0.4 * player_state.get("anticipation", player_state["skill"])

    def soon(p):
        t, v = p["position"], p["velocity"]
        return (t[0] + look * v[0], t[1] + look * v[1])

    foes = [soon(o) for o in opps]
    eye = max(0.0, min(1.0, (player_state["off_ball"] - 7.0) / 11.0))       # how well he moves without the ball: 0.55 for an ordinary player
    sees_it = 0.2 + 1.45 * eye      # does he choose his place by his marker and the way to him? Who has no eye for it only looks at the ball
    men = [(q, soon(p)) for q, p in mates if q != man and p["role"] != "GK"]
    later = [(p["position"][0] + 20.0 * p["velocity"][0], p["position"][1] + 20.0 * p["velocity"][1]) for q, p in mates if q != man and p["role"] != "GK"]       # where they are going
    asked = sorted([(dist(p["position"], hub) - 7.0 * HUB.get(int(q.split("_")[-1]), 0.0), q) for q, p in mates + [(me_id, player_state)] if q != man and p["role"] != "GK"])
    asked = [q for m, q in asked][:4 if calm < 2.5 else 3]      # the nearest, and who runs the game: he needs them close by
    asked = asked[:asked.index(me_id)] if me_id in asked else None
    # If we lose it now: how many of us are back, and how many of them are waiting for it?
    back_ = len([1 for q, t in men if adv(t) < ba - 0.03])
    waiting = [o for o in opps if o["role"] != "GK" and adv(o["position"]) < ba - 0.04 and o["velocity"][0] * d < 0.3]
    short_ = max(0.0, min(4.0, len(waiting) + 1.0) + 1.5 - 1.4 * T["commit"] - back_)
    # Their lines: against a team that is back in its two rows somebody has to stand between them, where nobody is responsible for him.
    rows = sorted([adv(o["position"]) for o in opps if o["role"] != "GK"], reverse=True)
    last_, mid_ = (sum(rows[:4]) / 4.0, sum(rows[4:8]) / 4.0) if len(rows) > 8 else (off, off)
    two_lines = tick - MEM[22] > 50 and last_ - mid_ > 0.035 and mid_ > ba - 0.12 and not quiet
    # They are not back yet and a team-mate runs at them: whoever can still get there goes with him.
    breaks = pace_ > 0.42 and ba > 0.4 and not quiet and not stands_in and len([1 for x in rows if x > ba]) < 6

    def pins(t):
        """How far a man at `t` keeps their last line busy: 1 on its shoulder, 0 eight metres in front of it."""
        return max(0.0, min(1.0, 2.0 - (off - adv(t)) * W / 4.0))

    # Somebody has to: a man on their shoulder keeps two of the last defenders busy, without him they come out and close
    # everything. It falls to the forward who is nearest to them; the others count on him.
    forwards = [q for q, t in men if P[q]["role"] == "FWD" and adv(t) > adv(pos) + 0.01]
    busy = sum([max(pins(t), 0.5 if q in forwards[:2] else 0.0) for q, t in men])
    # Only those next to him, though: a winger out there does not hold the centre-backs, and then the whole line has nobody to look after.
    beside_me = sum([max(pins(t), 0.5 if q in forwards[:2] else 0.0) for q, t in men if abs(t[1] - pos[1]) < 14.0])
    wide_ball = abs(bp[1] - gy) > 13.0
    far = 1.0 if bp[1] < gy else -1.0
    near_goal = ba > 0.6 and (line in ("ST", "WG", "WM") or line == "AM" and T["commit"] > 0.2 or line == "CM" and T["commit"] > 0.25) and T["forward"] > -0.09
    if near_goal and ba > 0.72:
        PUSH[0] = ALL       # a chance can come from this at any moment: whoever may be at the end of it goes all out

    # How sure is the ball? Just won, or with somebody on top of the man who has it, they stay compact and behind him, for the pass
    # back and in case he loses it. Once it is theirs the whole side goes up: in real matches it stands 12 m higher than without it.
    sure = (1.0 - 0.6 * secure) * max(0.0, min(1.0, (tick - MEM[22] - 8.0) / 30.0)) * (0.5 + 0.5 * max(0.0, min(1.0, (calm - 1.2) / 3.0)))
    if line in ("CB", "FB", "WB", "DM", "CM") and ba < 0.85:
        a += 0.03 * sure - 0.025 * (1.0 - sure)
    # His place. While the ball is far away he keeps a little more distance: the line can step up at any moment.
    edge = off - 0.022 + 0.015 * T["behind"] - 0.05 * max(0.0, min(0.5, off - ba) - 0.15)
    far_up = a + 0.03 + 0.05 * T["behind"] + 0.6 * max(0.0, ba - 0.6)
    if ba > 0.25:
        # The striker plays on the shoulder of the last defender, the wingers just behind. But only as far up as the team
        # can reach them: in real matches the whole side is 33 to 36 m long, and with a deep defence there is room in front of it.
        if line == "ST":
            a = max(a, min(edge, far_up))
        elif line == "WG":
            # (in real matches the second man is 3 m in front of their line, the third 6 m, however deep it stands: they come down with it)
            a = max(a, min(edge - 0.03 + 0.03 * T["behind"] + min(0.0, T["forward"]), far_up + 0.02))
    post_ = FRONT["who"].get(me_id) if ba > 0.3 and not quiet and not stands_in else None
    if post_ is not None:
        far_up = max(far_up, ba + 0.27)
    a = min(a, edge) if line not in ("CB", "DM") else a
    if two_lines and 0.42 < ba < 0.82 and line in ("WG", "WM"):
        a = min(a, max(ba, last_))
    home = at(a, y)
    if wide_ball and ba > 0.72:
        edge = max(edge, min(0.95, off - 0.045))     # level with the last man, not behind him

    def offers(t, spot, reins):
        """What it is worth to stand at `t`: can he be played there, what could he do then, does nobody else do the same?
        `spot`: where this job is done best, and `reins`: what each metre away from it costs."""
        room, away = min(9.0, min([dist(t, o) for o in foes] or [9.0])), dist(t, hub)
        s = 0.4 * sees_it * room + (80.0 if T["runner"] > 0.0 else 50.0) * value(t, player_state) - reins * dist(t, spot) / T["roam"] - 0.2 * dist(t, pos)
        s += sees_it * (10.0 if asked is not None else 5.0) * chance(1.28 + 0.168 * lane(hub, t) - 0.059 * away + 0.079 * room) - 0.8 * max(0.0, 7.0 - away)
        ahead, aside = (t[0] - hub[0]) * d, abs(t[1] - hub[1])
        if 0.0 < ahead < 13.0 and aside < 5.0 and room < 4.0:
            s -= 2.0 * head_up      # he would bring his marker into the way of a man who can run
        alone = abs(t[1] - cy) > 0.33 * H
        for o in later:
            s -= 0.5 * max(0.0, 8.0 - dist(t, o))
        for q, o in men:
            s -= 0.9 * max(0.0, 10.0 - dist(t, o))
            if alone and (o[1] - cy) * (t[1] - cy) > 0.0 and abs(o[1] - cy) > 0.33 * H and adv(o) > adv(t) - 0.12:
                alone = False
            if asked and q in asked and dist(o, t) < min(16.0, dist(pos, t) - 3.0):
                s -= 3.0        # a man he asks before me stands nearer: that is where he will go
            if asked and q in asked and (o[0] - hub[0]) * (t[0] - hub[0]) + (o[1] - hub[1]) * (t[1] - hub[1]) > 0.75 * dist(o, hub) * away:
                s -= 2.0        # not the same way as somebody who is nearer
        if alone and ba > 0.3:
            s += 1.5            # nobody else keeps their line stretched on this side
        s += (4.0 if T["runner"] > 0.0 or line == "ST" else 1.0) * pins(t) * 0.5 ** busy
        if adv(t) > ba - 0.02 > adv(pos):
            s -= 2.5 * short_   # and who is back if we lose it?
        return s

    def best_of(spots, spot, reins, limit):
        """The best of some places within `limit` metres of `spot`, with its worth."""
        best, bs = spot, -99.0
        for t in spots:
            if 1.5 <= t[1] <= H - 1.5 and (dist(t, spot) < 0.1 or dist(t, spot) <= limit * T["roam"] and adv(t) <= max(edge, adv(spot))):
                s = offers(t, spot, reins)
                if s > bs:
                    best, bs = t, s
        # An eye for space: a good one feels where the gap is and drifts into it, a poor one stands on his spot next to his marker.
        step, spare = 1.0 + 4.0 * eye, min([dist(best, o) for o in foes] or [9.0])
        if spare < 7.0 and eye > 0.2:
            finer, most = best, 0.0
            for x, z in RING:
                t = (best[0] + step * x, best[1] + step * z)
                if 1.5 <= t[1] <= H - 1.5 and adv(t) <= max(edge, adv(best)):
                    gain = min(7.0, min([dist(t, o) for o in foes] or [9.0])) - spare + 0.3 * min(0.0, lane(hub, t) - 1.0)
                    if gain > most:
                        finer, most = t, gain
            best = finer
        return bs, best

    # Where their line will be in a second: he does not run after it, he moves with it.
    two_last = sorted([(-adv(o["position"]), o["velocity"][0] * d) for o in opps if o["role"] != "GK"])[:2]
    shoulder = max(ba, min(off - 0.006, edge + 0.6 * look * sum([v for z, v in two_last]) / 2.0 / W)) if len(two_last) > 1 and edge > ba else edge
    shoulder = min(shoulder, max(ba, far_up + (0.05 if line == "ST" else 0.12)))

    # His post up there, if he has one: the shoulder of a centre-back, or the end of their line.
    y_last, called = y, post_ in ("middle", "end")
    if post_ == "middle":
        backs_ = sorted([o["position"][1] for z, o in sorted([(-adv(o["position"]), o) for o in opps if o["role"] != "GK"], key=lambda x: x[0])[:4]])
        if len(backs_) > 3:
            away_ = backs_[1] if abs(backs_[1] - bp[1]) > abs(backs_[2] - bp[1]) else backs_[2]
            y_last = gy + max(-11.0, min(11.0, 0.35 * (backs_[1] + backs_[2]) + 0.3 * away_ - gy))
    elif post_ == "end":
        out_ = 1.0 if pos[1] > cy else -1.0
        y_last = y if line in ("WG", "WM") else cy + out_ * 0.38 * H
    share_ = 0.65       # how near to their last line the space between the lines is looked for

    def moves_with(what):
        """What a place belongs to and moves with: his team, their last line, the gap between their lines."""
        if what in ("place", "stay back"):
            return home
        return at(shoulder, cy) if what == "last line" else at(share_ * last_ + (1.0 - share_) * mid_, cy) if what == "between" else None

    # Time to think again? A new man on the ball, or a while has passed. A run is not given up for that.
    running = MEM[26] in ("behind", "past him", "into the gap", "on", "come short", "third man") and tick < MEM[27]
    if man != MEM[8]:
        MEM[8] = man
        if MEM[26] == "past him" and dist(pos, hub) > 22.0 or MEM[26] == "third man":
            running = False     # the ball has gone elsewhere, and with it the reason for his run
        if not running:
            MEM[5] = min(MEM[5], tick + int(8.0 * luck * lapse) + (3 if asked is None else len(asked)))     # the nearest first
    # The ball is wide near their goal. Who goes where depends on what can come: from the goal line it is pulled back, from
    # further out it comes high. They all see the same, so each works out who does what, and the gaps move the places.
    if not running and ba > (0.68 if T["early"] else 0.74) and abs(bp[1] - gy) > 14 and cid != me_id and not quiet and not stands_in and T["forward"] > -0.09 and T["wider"] < 1.3:
        coming = [(q, p) for q, p in mates + [(me_id, player_state)] if q != cid and p["role"] != "GK" and int(q.split("_")[-1]) < len(shape or S)
                  and (shape or S)[int(q.split("_")[-1])][0] in ("ST", "WG", "WM", "AM", "CM") and adv(p["position"]) > ba - 0.3]
        near_him = sorted([(dist(p["position"], bp), q) for q, p in coming])[:1]
        if near_him and near_him[0][0] < 13.0 and len(coming) > 2:
            coming = [x for x in coming if x[0] != near_him[0][1]]      # he stays close for a short pass
        pulled = max(0.0, min(1.0, (ba - 0.86) / 0.07))
        moment_ = 8.0 if near_opp(bp) < 3.0 else 20.0       # how long he has until it comes, in ticks
        line_ = max(off, ba) - 0.004
        jobs_ = []
        for name, deep, across, worth in (("near post", 0.945, -3.4, 5.0), ("far post", 0.935, 5.6, 4.6 - 1.2 * pulled), ("spot", 0.89, 0.8, 3.6 + 1.2 * pulled), ("edge", 0.835, -5.0, 4.0 + 1.2 * pulled)):
            # where in this part of the box is nobody?
            t = max([at(deep - x, gy + far * (across + z)) for x in (0.0, 0.02) for z in (-2.0, 0.0, 2.0)], key=lambda t: min(5.0, near_opp(t)) - 0.4 * dist(t, at(deep, gy + far * across)))
            jobs_.append((worth + 0.3 * min(5.0, near_opp(t)), name, t))
        men_in = (4 if T["commit"] > 0.7 else 3 if T["commit"] > 0.25 else 2) - (1 if short_ > 1.0 else 0)        # somebody has to be back if it goes wrong
        for worth, name, t in sorted(jobs_, reverse=True)[:men_in]:
            if not coming:
                break
            post = name in ("near post", "far post")

            def fits(x):
                """How badly this job suits a man: the way there, whether he is in time, and what he is good at."""
                p = x[1]
                m = dist(p["position"], t)
                m += 8.0 * (m > 6.0 + 0.75 * moment_) - (5.0 if post and p["role"] == "FWD" else 0.0)
                return m - (0.4 * (p.get("heading", 12) - 12) * (1.0 - pulled) if post else 0.3 * (p["shooting"] - 12)), x[0]

            who = min(coming, key=fits)
            coming = [x for x in coming if x[0] != who[0]]
            if who[0] == me_id:
                inside = abs(bp[1] + 12.0 * bv[1] - gy) < abs(bp[1] - gy) - 4.0
                k = {"near post": 0, "far post": 1, "spot": 2, "edge": 3}[name]
                now_ = inside if cid is None else own_ball and (T["early"] or near_opp(bp) < 4.0 or ba > 0.9 or tick - MEM[12] > 9 + 5 * k)
                # He holds his run a few metres out, where he has a start on his marker, until it can be played.
                wait = at(min(adv(t) - (0.07 if post else 0.04), line_), t[1] + (far * 3.0 if k == 1 else 0.0))
                if name == "spot":
                    # The one for the ball pulled back comes last. Those at the posts take the line of the defenders with them to the goal; he stays at the
                    # edge of the box, where nobody looks at him, and runs into the room they leave when the ball gets to the goal line. Who reads the
                    # game badly starts late.
                    wait = at(0.84, gy + far * 2.0)
                    now_ = now_ and (ba > 0.885 - 0.002 * (player_state.get("anticipation", player_state["skill"]) - 13) or inside and cid is None)
                HASTE[0], MEM[26], MEM[28], MEM[5], PUSH[0] = 1.0, name, wait, 0, ALL
                if now_:
                    t = t if inside and cid is None else at(min(adv(t), line_), t[1])
                    if dist(pos, t) > 1.0:
                        return go(t, 1.0 if post else 0.8)
                elif dist(pos, wait) > 1.5:
                    return go(wait, (0.9 if breaks or pace_ > 0.4 else 0.85 if ba > 0.79 else 0.6) if dist(pos, wait) > 6.0 else 0.4)
                return Hold()
    if tick >= MEM[5] and not running:
        could = {}      # what he could do: its worth, and where
        reins = 0.12 if asked is not None else 0.25
        spots = [home, (home[0], home[1] + 5.0), (home[0], home[1] - 5.0)]
        if line != "CB" or asked is not None:       # a centre-back keeps the team together instead of dropping off to where he is all alone
            spots += [(home[0] - 4.0 * d, home[1]), (home[0] + 4.0 * d, home[1])]
        if T["roam"] > 1.2:
            spots += [(home[0] + 11.0 * x, home[1] + 11.0 * z) for x, z in RING]
        if dist(pos, home) < 4.0:
            spots.append(pos)       # or where he is: he does not walk about for nothing
        stay, place = best_of(spots, home, reins, 12.0)
        could["place"] = (stay, place)
        if short_ > 0.0 and adv(home) > ba - 0.03 and player_state["role"] != "FWD" and line != "CB" and adv(pos) < ba + 0.05:
            # His place is up with the attack, but too few of them are back: he may stay behind the ball, in front of the last two
            # and not on top of them.
            last_two = sum(sorted([adv(t) for q, t in men])[:2]) / 2.0
            spot = at(max(ba - 0.25, min(ba - 0.07, max(last_two + 0.07, adv(pos)))), home[1] + 0.3 * (gy - home[1]))
            could["stay back"] = (offers(spot, spot, 0.0) + 1.5 * short_, spot)
        tired = 0.0 if player_state["sprint_energy"] > 60 else (60.0 - player_state["sprint_energy"]) / 10.0
        fresh = max(0.0, min(1.0, 1.0 - (MEM[2] - tick) / max(1.0, T["rest"])))       # how far he has got over his last run
        if (stands_in or quiet) and asked is None:
            pass        # he holds the fort, or gets his breath back
        else:
            if called or (T["runner"] > 0.0 or line in ("ST", "WG")) and T["forward"] > -0.05 and ba > 0.12 and post_ is None:
                # On the shoulder of the last man, in the gap between two of them, where he is in both their eyes and in neither's arms.
                if T["under"] and abs(hub[1] - cy) > 0.27 * H and side * d * (hub[1] - cy) > 0.0:
                    y_last = hub[1] - (11.0 if hub[1] > cy else -11.0)       # the winger has the line: he goes up inside him
                spots = [at(shoulder, pos[1] + k) for k in (-10.0, -5.0, 0.0, 5.0, 10.0)] + [at(shoulder, y_last)]
                worth, t = best_of([t for t in spots if abs(t[1] - y_last) < (7.0 if post_ == "middle" else 14.0 * T["roam"])], at(shoulder, y_last), 0.4 if called else 0.2, 14.0)
                t = at(max(adv(t), shoulder - 0.014), t[1])       # the gap he looks for is beside them: whoever drops off to find one holds nobody
                could["last line"] = (worth + (4.0 + 4.0 * T["behind"]) * {"ST": 1.0, "WG": 0.8, "AM": 0.3}.get(line, 0.5) * 0.5 ** beside_me - 1.0 + (7.0 if called else 0.0), t)
            if asked is not None and not (near_goal and ba > 0.72) and not (breaks and calm > 2.0):
                # Show for the ball: close to him, each at another angle, or a few steps towards him, away from the marker.
                by, m = T["near"] + (2.0 if ba < 0.35 else 0.0), dist(pos, hub) + 0.1
                spots = [(hub[0] + r * x, hub[1] + r * z) for r in (by, by + 5.0) for x, z in RING]
                spots += [(pos[0] + (hub[0] - pos[0]) * k / m - z * (hub[1] - pos[1]) * k / m, pos[1] + (hub[1] - pos[1]) * k / m + z * (hub[0] - pos[0]) * k / m)
                          for k in (4.0, 8.0) for z in (-0.5, 0.0, 0.5) if m > k + 6.0]
                could["show"] = best_of(spots, home, reins, 16.0)
            m = dist(pos, hub) + 0.1
            if line != "CB" and ba < 0.84 and 12.0 < m < 34.0 and adv(pos) > adv(hub) + 0.05 and not breaks and near_opp(pos) < 6.0:
                # Marked where he is: he comes short, towards the ball or across into a gap between two of them. If his man goes
                # with him he leaves a hole for somebody else. One comes, not two.
                spots = [(pos[0] + ((hub[0] - pos[0]) - z * (hub[1] - pos[1])) * k / m, pos[1] + ((hub[1] - pos[1]) + z * (hub[0] - pos[0])) * k / m) for k in (8.0, 12.0) for z in (-1.2, -0.5, 0.0, 0.5, 1.2)]
                worth, t = best_of(spots, pos, 0.0, 16.0)
                coming_ = [1 for q, p in mates if q != man and p["velocity"][0] * (hub[0] - p["position"][0]) + p["velocity"][1] * (hub[1] - p["position"][1]) > 0.28 * dist(p["position"], hub) and adv(p["position"]) > adv(hub) + 0.05]
                worth += 1.2 + 2.5 * head_up - 0.15 * dist(t, home) - 4.0 * len(coming_) - 6.0 * (1.0 - fresh) - 2.0 * T["direct"]
                if post_ == "middle" and FRONT["next"] is None:
                    worth -= 6.0        # who would keep the centre-backs busy then?
                if worth > could.get("show", (-99.0, None))[0]:
                    could["come short"] = (worth, t)
            if two_lines and 0.2 < ba < 0.82 and mid_ + 0.02 > ba - 0.1:
                # Between their lines. While the attack is still being built one man is enough: the playmaker, or the midfielder on
                # the far side; the one on the side of the ball helps there.
                settled_, eager = ba > 0.42, 0.0
                if line == "AM":
                    eager, across = 10.0, gy + (bp[1] - gy) * 0.35 + d * H * side * 0.8
                elif line == "CM" and not [1 for x in (shape or S) if x[0] == "AM"] and T["forward"] > -0.05 and (settled_ or side * d * (bp[1] - cy) < 0):
                    eager, across = 6.0 * min(1.0, T["commit"] / 0.6), gy + d * H * side * (1.0 if settled_ else 0.6)
                elif settled_ and line in ("WG", "WM") and (T["inside"] > 0 or T["wider"] < 0.95):
                    eager, across = 5.0, gy + d * H * side * 0.42       # he comes inside, the full-back has the wing
                elif settled_ and line == "ST" and T["forward"] < -0.05:
                    eager, across = 6.0, gy + (bp[1] - gy) * 0.3
                if post_ == "hole":
                    eager, across = 10.0, across if eager > 0.0 else gy + (bp[1] - gy) * 0.3 if line == "ST" else gy + d * H * side * 0.6
                if eager > 0.0 and not called and (post_ == "hole" or not FRONT["who"]):
                    spot = at(share_ * last_ + (1.0 - share_) * mid_, across)
                    worth, t = best_of([spot] + [(spot[0] + x * d, spot[1] + z) for x in (-2.0, 1.5) for z in (-8.0, -4.0, 0.0, 4.0, 8.0)], spot, 0.12, 12.0)
                    there = len([1 for q, o in men if mid_ - 0.01 < adv(o) < last_ and dist(o, t) < 18.0])
                    could["between"] = (worth + eager - 1.5 * there, t)
            if near_goal and not two_lines or near_goal and ba > 0.72:
                # The ball is near their goal: into the box, each at his own place, and one for the second ball.
                if line == "ST":
                    spot = at(min(edge, max(ba, 0.93 if wide_ball else 0.9)), gy - far * (4.0 if wide_ball else 0.0) + side * 8.0)
                elif line in ("WG", "WM"):
                    spot = at(min(edge, 0.93), gy + far * 6.0) if side * d * (bp[1] - cy) < 0 and wide_ball and T["wider"] < 1.15 else None
                elif line == "AM":
                    spot = at(min(edge, 0.88 if wide_ball else 0.84), gy + far * 1.0)
                else:
                    spot = at(min(edge, 0.875) if ba > 0.84 and wide_ball and side * d * (bp[1] - cy) <= 0 else 0.81, gy + far * 5.0)
                if spot is not None:
                    worth, t = best_of([spot, (spot[0], spot[1] + 4.0), (spot[0], spot[1] - 4.0), (spot[0] - 4.0 * d, spot[1])], spot, 0.12, 12.0)
                    could["arrive"] = (worth + 2.0, t)
            elif line == "DM" and ba > 0.8 and wide_ball and T["commit"] > 0.25 and T["forward"] > -0.05:
                spot = at(max(a, 0.785), gy + (bp[1] - gy) * 0.15)      # a cross is coming: at the edge of the box for the second ball and the cut-back
                could["arrive"] = (offers(spot, spot, 0.12) + 2.0, spot)
            if waiting and line in ("CB", "DM", "FB", "WB"):
                # Cover: if we lose it now, who is with the man they will look for?
                for o in waiting:
                    t = soon(o)
                    m = dist(t, (own_x, gy)) + 0.1
                    off_him = 1.5 if adv(t) < 0.5 else 4.0      # in our half a step behind him is enough: any deeper keeps him onside
                    spot = (t[0] + (own_x - t[0]) / m * off_him, t[1] + (gy - t[1]) / m * off_him)
                    free_ = 1.0
                    for q, s in men:
                        free_ *= 1.0 - 1.0 / (1.0 + ((s[0] - spot[0]) ** 2 + (s[1] - spot[1]) ** 2) / 30.0)
                    if adv(spot) > max(adv(home), adv(pos)) + 0.04:
                        continue
                    worth = stay - reins * dist(spot, home) - 0.1 * dist(spot, pos) + 7.0 * free_ * (1.0 - 0.5 * head_up)
                    if worth > could.get("cover", (-99.0, None))[0]:
                        could["cover"] = (worth, spot)
            if line == "CB" and ba > 0.7 and adv(pos) > 0.8 and abs(pos[1] - gy) < 20.0:
                # Up for a corner or a free kick that is not over: he stays for the second ball if enough of them are back. Of
                # two it is the one who is better in the air.
                taller = len([1 for q, p in mates if p["role"] == "DEF" and adv(p["position"]) > 0.8 and (-p.get("heading", 10), q) < (-player_state.get("heading", 10), me_id)])
                could["stay up"] = (offers(pos, pos, 0.0) - 2.5 * short_ - 4.0 * taller, pos)
            if T["runner"] > 0.0 and 0.25 < ba < 0.8 and off < 0.9 and off - ba < 0.36 and off - T["runner"] - 0.06 * T["direct"] - 0.03 < adv(pos) < off + 0.01:
                # Run in behind, into the widest gap, when the man on the ball can play it. If the pass does not come he has at
                # least pushed their line back.
                gap, y_ = -9.0, pos[1]
                for k in (0.0, 5.0, -5.0, 10.0, -10.0):
                    t = at(off + 0.05, pos[1] + k)
                    s = min(8.0, near_opp(t)) + 0.5 * min(4.0, lane(hub, t)) - 0.2 * abs(k)
                    if s > gap:
                        gap, y_ = s, t[1]
                t = at(off + 0.08, y_)
                able = head_up * max(0.0, min(1.0, (gap - 1.0) / 6.0)) * (0.1 + 0.012 * (P[man]["passing"] if man in P else 12.0))
                worth = able * (0.6 + 0.73 * eye) * (80.0 * max(0.0, value(t) - value(hub)) + 4.0) * (0.4 + 1.1 * T["behind"]) - 1.8 - tired - 8.0 * (1.0 - fresh) ** 0.7
                for q, p in mates:
                    if p["velocity"][0] * d > 0.4 and adv(p["position"]) > off - 0.14:
                        worth -= 3.0        # somebody is on his way already
                    if dist(p["position"], t) < dist(pos, t) and p["velocity"][0] * d > -0.1 and dist(p["position"], at(adv(p["position"]), t[1])) < 9.0 and adv(p["position"]) > off - 0.12:
                        worth -= 5.0        # or stands nearer: it is his run
                could["behind"] = (max(stay, could.get("last line", (stay, None))[0]) + worth, t)      # it does all that waiting on their shoulder does, and more
            if (line in ("FB", "WB") and T["overlap"] > 0.2 or line in ("CM", "AM", "WM") and T["commit"] > 0.4 and T["forward"] > -0.05) and man in P \
                    and 0.42 < adv(hub) < 0.84 and dist(pos, hub) < 26.0 and -0.2 < adv(pos) - adv(hub) < 0.03 and abs(hub[1] - cy) > 8.0:
                # Past the man on the ball: outside him along the line, or inside him into the channel. Two against one, and if he
                # is not played he takes a man with him.
                out_ = 1.0 if hub[1] > cy else -1.0
                back_line = line in ("FB", "WB")
                outside = (pos[1] - hub[1]) * out_ > -4.0 and back_line and not (T["under"] and abs(hub[1] - cy) > 0.27 * H)      # inside him, if the coach wants that
                t = at(min(adv(hub) + 0.16, off - 0.006), cy + out_ * 0.45 * H if outside else hub[1] - out_ * 11.0)
                if (abs(hub[1] - cy) < 0.4 * H if outside else abs(hub[1] - cy) > 0.27 * H) and adv(t) > adv(hub) + 0.05:
                    around = len([1 for o in foes if dist(o, hub) < 9.0])
                    worth = (0.3 + 0.7 * head_up) * min(1.0, min([dist(t, o) for o in foes] or [9.0]) / 7.0) * 80.0 * max(0.0, value(t) - value(hub))
                    worth = (worth + (2.5 if 0 < around < 3 else 0.0)) * (T["overlap"] / 0.55 if back_line else 0.8 * T["commit"])
                    worth -= 0.1 * dist(pos, t) + 1.5 + tired + 2.5 * short_ + 3.0 * (1.0 - fresh) + 6.0 * len([1 for (q, o), z in zip(men, later) if min(dist(o, t), dist(z, t)) < 9.0])      # nobody makes a run that somebody else is making
                    could["past him"] = (stay + worth, t)
            if ba < 0.84 and T["forward"] > -0.09 and line != "CB":
                # Somebody comes short and takes his marker along: into the place he leaves.
                for q, p in mates:
                    t, v = p["position"], p["velocity"]
                    m = dist(t, hub)
                    if q == man or p["role"] == "GK" or m < 8.0 or adv(t) < adv(hub) + 0.03 or v[0] * (hub[0] - t[0]) + v[1] * (hub[1] - t[1]) < 0.28 * m or v[0] * d > 0.0 or near_opp(t) > 4.5:
                        continue
                    spot = at(min(adv(t) + 0.08, off - 0.008), t[1])
                    if dist(pos, t) < 22.0 and adv(pos) > adv(t) - 0.09 and dist(spot, pos) > 4.0:
                        worth = 1.5 + 80.0 * max(0.0, value(spot) - value(pos)) - 0.15 * dist(spot, pos) - tired - 3.0 * (1.0 - fresh) - 5.0 * len([1 for z, o in men if z != q and dist(o, spot) < max(8.0, 0.8 * dist(pos, spot))]) - 2.5 * short_ * (adv(pos) < ba)
                        if stay + worth > could.get("into the gap", (-99.0, None))[0]:
                            could["into the gap"] = (stay + worth, spot)
            gave = MEM[9] if cid is None else MEM[10]
            if line != "CB" and T["forward"] > -0.05 and man in P and gave in P and gave != me_id and gave != man and P[gave]["team"] == team and 0.42 < adv(hub) < 0.9 and (cid is None and bv[0] * d > 0.2 or own_ball and tick - MEM[12] < 7) \
                    and 5.0 < dist(pos, hub) < 20.0 and -0.17 < adv(pos) - adv(hub) < 0.0 and (pos[0] - P[gave]["position"][0]) * d > -12.0 \
                    and scatter(MEM[12] * 7919 + idx * 104729 + 5) < trio * (0.025 * (player_state.get("teamwork", 13) + player_state.get("anticipation", player_state["skill"])) + 0.05):
                # It is played to a team-mate with a man at his back. He cannot turn, but I see the goal: I come past him at full speed, and he only has
                # to lay it into my way. I start while the ball is still on its way to him.
                could_ = [(dist(p["position"], hub), q) for q, p in mates + [(me_id, player_state)] if q not in (man, gave) and p["role"] != "GK" and (shape or S)[int(q.split("_")[-1])][0] != "CB" and -0.17 < adv(p["position"]) - adv(hub) < 0.0]
                at_him = [o for o in opps if o["role"] != "GK" and dist(o["position"], hub) < 5.5 and adv(o["position"]) > adv(hub) - 0.01]
                out_ = 1.0 if pos[1] > hub[1] else -1.0
                ways_ = [(min([dist(t, o) for o in foes] or [9.0]) - 0.15 * dist(pos, t), t) for t in [at(min(adv(hub) + 0.065, off - 0.005), hub[1] + out_ * k) for k in (5.0, 8.0, 11.0)]] if at_him and min(could_)[1] == me_id else []      # one comes, not three: who is nearest
                if ways_ and max(ways_)[0] > 1.0 and adv(max(ways_)[1]) > adv(hub) + 0.02:
                    t = max(ways_)[1]
                    worth = 5.5 + 80.0 * max(0.0, value(t) - value(hub)) - 0.1 * dist(pos, t) - tired - 2.5 * short_ - 2.0 * (1.0 - fresh)
                    worth -= 6.0 * len([1 for o, z in zip([x[1] for x in men], later) if min(dist(o, t), dist(z, t)) < 7.0])
                    could["third man"] = (stay + worth, t)
            if tick < MEM[23] and (own_ball or cid is None) and adv(pos) < off + 0.01:      # at once, not when the other has it
                # He has just played it: on, past his man, for the return pass.
                could["on"] = (stay + 11.0 - tired - 2.5 * short_, ROUND[0])
        # He does not see everything, and misjudges what he sees: the less, the better his eye without the ball.
        # He sticks to what he has begun, unless something is clearly better.
        best, bs, n = "place", stay + (2.0 if MEM[26] == "place" else 0.0), 0
        if called and "last line" in could:
            best, bs = "last line", could["last line"][0] + 2.0      # somebody has to, and it is him
        for k in sorted(could):
            n += 1
            draw = scatter((tick // 30) * 7919 + idx * 104729 + n * 1299709)
            if k == "place" or draw < 0.7 * lapse and k != MEM[26] and k != {"ST": "last line", "WG": "last line", "AM": "between"}.get(line):
                continue        # what his role is there for he never forgets
            s = could[k][0] + (2.5 if k == MEM[26] else 0.0) + (2.0 + 6.0 * lapse) * (scatter(int(1e6 * draw)) - 0.5)
            if s > bs and not (asleep and k != MEM[26]):
                best, bs = k, s
        MEM[26], MEM[28], MEM[29] = best, could[best][1], moves_with(best)
        MEM[5] = tick + 8 + int(8.0 * luck)      # how soon he looks around again
        MEM[27] = tick + {"behind": RUN, "past him": 36, "into the gap": 26, "on": 20, "come short": 22, "third man": 22}.get(best, 0)
        if best in ("behind", "past him", "into the gap", "come short", "third man"):
            MEM[2] = MEM[27] + T["rest"] * (1.4 - 0.73 * eye) * (1.0 if line == "ST" else 0.8) * min(1.0, 0.1 + tempo)
        if best == "behind":
            MEM[3] = MEM[28][1]
    does, spot = MEM[26], MEM[28] or home
    then, now_ = MEM[29], moves_with(does)
    if then and now_:
        spot = at(adv(spot) + adv(now_) - adv(then), spot[1] + now_[1] - then[1])

    # A marked man gets away before the ball can come: a quick step or two, now to this side, now to that. That is what a good eye without
    # the ball is for; a poor one waits next to his marker and is not played.
    if own_ball and does in ("place", "between", "last line", "show") and head_up > 0.5 and near_opp(pos) < 3.2 and 6.0 < dist(pos, hub) < 28.0 and dist(pos, spot) < 6.0:
        beat = tick // 12
        if scatter(beat * 7919 + idx * 104729) < 1.1 * eye - 0.3:
            close = min(opos, key=lambda o: dist(o, pos))
            m = dist(close, pos) + 0.1
            ux, uy = (pos[0] - close[0]) / m, (pos[1] - close[1]) / m
            turn = 0.7 if scatter(beat * 31 + idx) < 0.5 else -0.7
            t = (pos[0] + 5.0 * (ux - turn * uy), max(1.5, min(H - 1.5, pos[1] + 5.0 * (uy + turn * ux))))
            if adv(t) < level - 0.004:
                HASTE[0], PUSH[0] = max(HASTE[0], 0.62), ALL
                return go(t, 0.62)
    # He does it, with the pace it needs.
    if does == "behind" and tick < MEM[27]:
        HASTE[0], PUSH[0] = 1.0, ALL
        if own_ball and adv(pos) > off + 0.012 or adv(pos) > ba + 0.42 or adv(pos) > max(0.92, ba):
            MEM[27] = MEM[5] = 0      # the pass has not come: back onside
        elif not (cid is None and bv[0] * d > 0.5) and adv(pos) + (2.8 + 4.0 * eye) * player_state["velocity"][0] * d / W > off - 0.004:       # a poor one goes a step too soon and is offside
            # The pass is not on its way yet: he bends his run along the line of the defenders, and goes when it is played.
            return go(at(off - 0.012, pos[1] + (7.0 if MEM[3] > pos[1] or MEM[3] == pos[1] and pos[1] < gy else -7.0)), 0.75)
        else:
            return go(at(max(off, adv(pos)) + 0.08, MEM[3]), 1.1)
    if does == "on" and tick - PLAYED[0] > 7 and ROUND[1] in P and own_ball and dist(P[ROUND[1]]["position"], pos) < 2.2 and adv(P[ROUND[1]]["position"]) > adv(pos) + 0.008:
        MEM[23] = MEM[27] = MEM[5] = 0      # his man has gone with him and is on the right side: no use, he stops and offers himself again
    if does in ("past him", "into the gap", "on", "third man") and tick < MEM[27]:
        HASTE[0], PUSH[0] = 1.0, ALL
        if does == "past him" and adv(spot) < adv(hub) + 0.1:
            spot = at(min(adv(hub) + 0.16, off - 0.006), spot[1])       # the man with the ball moves on as well
        spot = (own_x + d * W * min(adv(spot), off + (0.03 if does == "on" else -0.006)), spot[1])
        if dist(pos, spot) > 1.5:
            # flat out while it can be played to him now; until the other lifts his head he only gets going
            return go(spot, 0.8 if does == "into the gap" else 1.1 if does in ("on", "third man") or head_up > 0.3 and dist(pos, hub) < 38.0 else 0.85)
        MEM[27] = MEM[5] = 0        # he is there
    m, late = dist(pos, spot), adv(spot) - adv(pos)
    if does in ("show", "come short") and m > 1.5:
        # there when the man on the ball can play it: at once if he is in trouble, or if his own marker must be shaken off
        HASTE[0], PUSH[0] = max(HASTE[0], 0.8), ALL if calm < 2.5 or does == "come short" else PUSH[0]
        if does == "show" and late > 0.02 and calm > 2.5:
            HASTE[0] = 0.5      # behind the ball he is free anyway: there is no hurry
        return run(spot, max(0.3 if calm < 2.5 or does == "come short" else 0.2, min(0.72, m / (1.6 if calm < 2.5 or does == "come short" else 4.5) / top(player_state) + (0.12 if does == "come short" else 0.0))))
    if does in ("last line", "between") and not (breaks and late > 0.0) and (abs(late) > 0.022 or abs(late) > 0.012 and sum([v for z, v in two_last]) > 0.3) and not quiet:
        # He moves with their line, and hurries when nobody else is there: they step out if he is late.
        HASTE[0] = max(0.66, min(0.85, 0.5 + 3.5 * late)) if post_ == "middle" and player_state["sprint_energy"] > 35 else 0.66 if not forwards and busy <= 0.5 or called else 0.47
        with_ = len(two_last) > 1 and sum([v for z, v in two_last]) > 0.3 and late > 0.0      # they drop: he goes with them, so that they have him in their back
        if with_:
            HASTE[0] = max(HASTE[0], 0.6)
        return run(spot, min(HASTE[0], (0.42 if with_ else 0.24) + (4.5 if post_ == "middle" else 3.2) * abs(late)))
    if player_state["sprint_energy"] > 20 and late > 0.0:
        if breaks and adv(pos) < min(edge, ba + 0.1) and (line in ("ST", "WG", "WM", "AM") or line == "CM" and T["commit"] > 0.25 and T["forward"] > -0.05 or line in ("FB", "WB") and T["overlap"] > 0.5 and side * d * (bp[1] - cy) > 0):
            return go(spot, 0.95 if adv(pos) > ba - 0.03 else BRISK)      # who is far behind will not catch up: he follows for the second ball
        # Whoever stands behind the last two of his side guards nothing there.
        lost_ = len([1 for q, p in mates if p["role"] != "GK" and adv(p["position"]) < adv(pos) + 0.02]) == 0
        if does != "cover" and late > 0.028 and not quiet and (sure > 0.6 or line == "CB" or lost_):
            # They come up with the ball, all of them: a jog in good time, not a run after it. That keeps the side short.
            HASTE[0] = max(HASTE[0], 0.47)
            return run(spot, min(0.45, 0.14 + 1.6 * late))
        if late > (0.04 if line in ("DM", "CM") else 0.025 if line in ("ST", "WG", "AM") else 0.05) and not quiet:
            # the attack must not leave him behind
            soon_ = ba > 0.8 or pace_ > 0.4
            return run(spot, min((1.0 if T["runner"] > 0.0 else 0.9) if soon_ and near_goal and late > 0.08 and (breaks or wide_ball) else 0.47, 0.3 + 1.3 * late))
    if does == "arrive" and near_opp(pos) < 2.5 and m > 1.5:
        return go(spot, 0.7)     # a quick step away from his marker
    if m < 1.2 and near_opp(pos) > 2.5:
        return Hold()       # he waits
    return shift(spot, does == "arrive" and ba > 0.72)


def decide(game_state, player_state, history):
    """He thinks, and then he runs like a man who has made up his mind: he does not answer every step of the others with one of his own.

    A run is carried through until it has brought him there, something happens (somebody else has the ball, it is his turn), or for a while
    something else would clearly have been better. And he pushes off as hard as it takes: only who has to be somewhere at once
    starts, stops and turns with all he has. Near the ball all of this is quicker.
    """
    before, GOAL[0], PUSH[0] = GOAL[0], None, 0.0
    act = think(game_state, player_state)
    if isinstance(act, Pass) and player_state["has_ball"]:
        PLAYED[0] = game_state["tick"]
    me, tick, ball, pos = game_state["my_player_id"], game_state["tick"], game_state["ball"], player_state["position"]
    away = ((ball["position"][0] - pos[0]) ** 2 + (ball["position"][1] - pos[1]) ** 2) ** 0.5
    if player_state["has_ball"] or game_state["restart_kicker"] is not None or not isinstance(act, (Move, Hold)) or MEET[0] == tick or player_state["role"] == "GK" and away < 32.0:
        COURSE["seen"] = -9        # with the ball, on his way to it, and while they take their places for a kick every step counts
        return act
    most = 5.5 + 0.225 * player_state["speed"]
    vx, vy = 10.0 * player_state["velocity"][0], 10.0 * player_state["velocity"][1]
    wx, wy = 0.0, 0.0
    if isinstance(act, Move):
        m = (act.dx * act.dx + act.dy * act.dy) ** 0.5 + 1e-9
        wx, wy = act.dx / m * min(1.0, act.speed) * most, act.dy / m * min(1.0, act.speed) * most
    if COURSE["seen"] < tick - 1:
        COURSE.update({"seen": tick, "x": wx, "y": wy, "until": tick + 4, "since": None, "who": ball["carrier_id"]})
        GOAL[1] = GOAL[2] = 0.0
        return act
    x, y = COURSE["x"], COURSE["y"]
    runs, pace = (x * x + y * y) ** 0.5, (wx * wx + wy * wy) ** 0.5
    reach_ = 22.0 if MEM[0] else 30.0       # without the ball everybody has to be quicker
    close = max(0.0, min(1.0, (reach_ - away) / (reach_ - 8.0)))       # 1 within 8 m of the ball, 0 far away from it
    if COURSE["who"] != ball["carrier_id"]:
        # The ball has been played, or somebody has got it: that is when everybody thinks again, some sooner than others.
        COURSE["until"] = min(COURSE["until"], tick + int(max(0.0, 20.0 - player_state.get("anticipation", player_state["skill"])) * 0.5 * MEM[6]))
        COURSE["who"] = ball["carrier_id"]
    there = False       # he is there, or nearly: he lets his run come to its end
    if GOAL[0] is not None:
        gx, gy = GOAL[0][0] - pos[0], GOAL[0][1] - pos[1]
        m = (gx * gx + gy * gy) ** 0.5
        if before is not None:
            dx, dy = 10.0 * (GOAL[0][0] - before[0]), 10.0 * (GOAL[0][1] - before[1])
            k = 0.12 if dx * dx + dy * dy < 100.0 else 0.0      # a new place is not one that moves
            GOAL[1], GOAL[2] = GOAL[1] + k * (dx - GOAL[1]), GOAL[2] + k * (dy - GOAL[2])
        goes = (GOAL[1] * GOAL[1] + GOAL[2] * GOAL[2]) ** 0.5
        if PUSH[0]:
            pass
        elif m < runs * runs / 3.0 + 0.5 and pace <= runs or pace < 0.01:
            there = True
            if goes > 0.7 and runs > 0.5:
                # The place moves on: he goes along with it instead of stopping and starting again.
                wx, wy = GOAL[1] + 0.5 * gx, GOAL[2] + 0.5 * gy
                k = min(1.0, (goes + 0.3) / ((wx * wx + wy * wy) ** 0.5 + 0.01))
                wx, wy = k * wx, k * wy
                there = False
        elif goes > 0.5 and m > 1.5:
            # He sees where the others are going, and runs to where his place will be in a moment.
            gx, gy = gx + 0.8 * GOAL[1], gy + 0.8 * GOAL[2]
            m = (gx * gx + gy * gy) ** 0.5 + 0.01
            wx, wy = pace * gx / m, pace * gy / m
    elif pace < 0.01:
        there = True
    other = ((wx - x) ** 2 + (wy - y) ** 2) ** 0.5
    # A little to the side he corrects sooner than a little faster or slower: people walk, jog or run, and keep to that.
    gear = ((wx - x) * x + (wy - y) * y) / runs if runs > 0.5 else other
    aside = max(0.0, other * other - gear * gear) ** 0.5
    if there:
        x, y = wx, wy
        if pace < 0.01 and runs > 0.5:
            COURSE["until"] = tick + int(9.0 - 6.0 * close)
    elif (gear if gear > 0.0 else -1.6 * gear) > (0.9 - 0.4 * close) + (0.2 - 0.1 * close) * runs or aside > 0.4 + (0.14 - 0.06 * close) * runs:
        COURSE["since"] = tick if COURSE["since"] is None else COURSE["since"]
        if PUSH[0] or pace > 0.8 * most or tick >= COURSE["until"] or other > 3.0 and tick - COURSE["since"] > 2:
            x, y = wx, wy
            COURSE["since"], COURSE["until"] = None, tick + int(26.0 - 20.0 * close)
    else:
        COURSE["since"] = None
    COURSE["x"], COURSE["y"], COURSE["seen"] = x, y, tick
    # How hard he pushes off, brakes or turns, in metres a second every second.
    runs = max((x * x + y * y) ** 0.5, (vx * vx + vy * vy) ** 0.5)
    hard = 2.0 + 0.8 * close + 3.0 * max(0.0, min(1.0, (runs / most - 0.55) / 0.3))
    dx, dy = x - vx, y - vy
    m = (dx * dx + dy * dy) ** 0.5
    hard = max(PUSH[0], min(hard, max(1.0, m) * (1.0 + 0.8 * close)))       # a change he has time for takes him a second, near the ball half of that
    if m > 0.1 * hard:
        x, y = vx + 0.1 * hard * dx / m, vy + 0.1 * hard * dy / m
    m = (x * x + y * y) ** 0.5
    return Move(dx=x / m, dy=y / m, speed=min(1.0, m / most)) if m > 0.05 else Hold()

"""
Game Configuration model for Agent Pitch Config UI.

Defines the GameConfig Pydantic model that represents the subset of
simulation parameters that can be tuned through the Game tab interface.
This is a projection of the existing MatchParams and SimulationConfig models,
exposing only the fields that researchers commonly tune.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class GameConfig(BaseModel):
    """
    Game configuration model for Config UI Game tab.

    This is a subset projection of MatchParams + SimulationConfig that exposes
    only the commonly-tuned simulation parameters. Field constraints mirror
    those in the parent models to maintain validation consistency.
    """

    model_config = ConfigDict(frozen=True, strict=True)

    # ── A. Match defaults ──
    # Source: MatchParams.tick_rate. Default 10 matches every real config in
    # the codebase + SimulationConfig.action_cooldown_ticks=10 (designed as
    # "1 second of cooldown at tick_rate=10"). The previous scaffold default
    # of 30 was inconsistent with engine reality.
    tick_rate: int = Field(default=10, ge=1, le=60, description="Simulation ticks per second")

    # Source: MatchParams.duration_minutes
    duration_minutes: int = Field(default=18, ge=1, le=120, description="Match duration in minutes")

    # Source: MatchParams.field_width
    field_width: float = Field(default=100.0, gt=0, le=200, description="Field width in game units")

    # Source: MatchParams.field_height
    field_height: float = Field(default=60.0, gt=0, le=120, description="Field height in game units")

    # Source: MatchParams.goal_height
    goal_height: float = Field(default=7.32, gt=0, le=12, description="Distance between the goal posts in game units")

    # Source: MatchParams.seed (mapped to default_seed for clarity in Config UI)
    default_seed: int = Field(default=42, description="Default random seed for matches")

    # ── B. Action mechanics ──
    # Source: SimulationConfig.action_cooldown_ticks
    action_cooldown_ticks: int = Field(default=10, ge=0, le=100, description="Cooldown ticks after actions")

    # Source: SimulationConfig.pickup_cooldown_ticks
    pickup_cooldown_ticks: int = Field(default=4, ge=0, le=100, description="Ticks a player needs for the first touch")

    # Source: SimulationConfig.pass_max_deviation
    pass_max_deviation: float = Field(default=8.0, ge=0.0, le=30.0, description="Maximum pass deviation at skill=1")

    # Source: SimulationConfig.shot_max_angle
    shot_max_angle: float = Field(default=0.25, ge=0.0, le=1.0, description="Maximum shot angle deviation (radians)")

    # Source: SimulationConfig.duel_contrast
    duel_contrast: float = Field(default=2.5, ge=0.0, le=8.0, description="How strongly the better player wins a duel (1 = plain ratio)")

    # Source: SimulationConfig.tackle_clean_share
    tackle_clean_share: float = Field(default=0.55, ge=0.0, le=1.0, description="Fraction of successful tackles that are clean")

    # Source: SimulationConfig.tackle_blocked_floor
    tackle_blocked_floor: float = Field(default=0.15, ge=0.0, le=1.0, description="Minimum deflection probability on failed tackles")

    # Source: SimulationConfig.tackle_block_speed_min
    tackle_block_speed_min: float = Field(default=1.0, ge=0.0, le=10.0, description="Minimum deflection speed on blocked tackles")

    # Source: SimulationConfig.tackle_block_speed_max
    tackle_block_speed_max: float = Field(default=3.0, ge=0.0, le=10.0, description="Maximum deflection speed on blocked tackles")

    # Source: SimulationConfig.tackle_range
    tackle_range: float = Field(default=2.0, ge=0.0, le=10.0, description="Maximum tackle reach distance")

    # Source: SimulationConfig.tackle_settle_grace_ticks
    tackle_settle_grace_ticks: int = Field(default=3, ge=0, le=30, description="Grace period ticks after ball actions")

    # ── C. Goalkeeper / ball physics ──
    # Source: SimulationConfig.gk_caught_share
    gk_caught_share: float = Field(default=0.60, ge=0.0, le=1.0, description="Fraction of successful GK saves that are catches")

    # Source: SimulationConfig.gk_block_speed_factor
    gk_block_speed_factor: float = Field(default=0.4, ge=0.0, le=1.0, description="Speed multiplier for GK parries")

    # Source: SimulationConfig.ball_control_range_gk
    ball_control_range_gk: float = Field(default=1.5, ge=0.0, le=5.0, description="Ball control range for goalkeepers")

    # Source: SimulationConfig.ball_control_range_outfield
    ball_control_range_outfield: float = Field(default=1.0, ge=0.0, le=5.0, description="Ball control range for outfield players")

    # Source: SimulationConfig.shot_deflection_min_speed
    shot_deflection_min_speed: float = Field(default=2.0, ge=0.0, le=10.0, description="Minimum speed for shot deflections")

    # Source: SimulationConfig.shot_deflection_speed_factor_min
    shot_deflection_speed_factor_min: float = Field(default=0.3, ge=0.0, le=1.0, description="Minimum speed multiplier for deflections")

    # Source: SimulationConfig.shot_deflection_speed_factor_max
    shot_deflection_speed_factor_max: float = Field(default=0.5, ge=0.0, le=1.0, description="Maximum speed multiplier for deflections")

    # ── D. Stamina / health ──
    # Source: SimulationConfig.health_max
    health_max: float = Field(default=100.0, gt=0.0, le=1000.0, description="Maximum player health/stamina")

    # Source: SimulationConfig.health_drain_factor
    health_drain_factor: float = Field(default=1.0, ge=0.0, le=10.0, description="Global multiplier for health drain")

    # Source: SimulationConfig.health_floor
    health_floor: float = Field(default=0.6, ge=0.0, le=1.0, description="Minimum effectiveness when exhausted")

    # ── E. Match-flow timing ──
    # Source: SimulationConfig.goal_reset_ticks
    goal_reset_ticks: int = Field(default=30, ge=0, le=300, description="Ticks to pause after goals")

    # Source: SimulationConfig.half_time_pause_ticks
    half_time_pause_ticks: int = Field(default=60, ge=0, le=300, description="Ticks to pause at half-time")
    reference_minutes: float = Field(default=18.0, ge=0.0, le=120.0, description="Match length that stands for 90 minutes without scaling tiredness, injuries and fouls (0 = never scale)")

    # Source: SimulationConfig.min_player_separation
    min_player_separation: float = Field(default=1.0, ge=0.0, le=5.0, description="Minimum distance between players")

    # ── F. Formation system (ADR-0022 amendment d) ──
    # Source: SimulationConfig.formation_snap_enabled
    # Default flipped to False on 2026-04-25 — strategies fully own
    # positioning out of the box. Turn on to enable the soft snap toward
    # each player's dynamic phase-aware anchor (system-assisted helper).
    formation_snap_enabled: bool = Field(
        default=False,
        description="Enable soft snap toward dynamic formation anchor (ADR-0022)"
    )

    # ── G. Match rules ──
    # Source: SimulationConfig.offside_enabled (issue #31, IFAB Law 11)
    # Default flipped to True on 2026-06-11 in lockstep with SimulationConfig.
    offside_enabled: bool = Field(
        default=True,
        description="Enforce IFAB Law 11 offside (free-kick restart on offence)"
    )
    # Source: SimulationConfig.fouls_enabled … foul_red_share (issue #145)
    fouls_enabled: bool = Field(default=True, description="Challenges can be fouls, with free kicks, penalties and cards")
    tackle_foul_base: float = Field(default=0.44, ge=0.0, le=1.0, description="Chance that a tackle is a foul, for a player with offensive 10")
    beaten_foul_base: float = Field(default=0.32, ge=0.0, le=1.0, description="Chance that a defender who was dribbled past fouls the carrier")
    foul_box_caution: float = Field(default=0.25, ge=0.0, le=1.0, description="Foul chance multiplier in a player's own penalty area")
    foul_yellow_share: float = Field(default=0.18, ge=0.0, le=1.0, description="Share of fouls punished with a yellow card")
    foul_red_share: float = Field(default=0.006, ge=0.0, le=1.0, description="Share of fouls punished with a straight red card")

    # ── H. Realism (issue #30) ──
    # Source: SimulationConfig.defensive_shape_enabled / _strength
    defensive_shape_enabled: bool = Field(
        default=True,
        description="Pull out-of-position players goal-side when out of possession"
    )
    defensive_shape_strength: float = Field(default=0.8, ge=0.0, le=1.0, description="Share of the motion the defensive shape may take over")

    # Source: SimulationConfig.restart_walk_in_enabled
    restart_walk_in_enabled: bool = Field(
        default=True,
        description="Restart takers run to the ball instead of teleporting"
    )

    # Source: SimulationConfig.long_shot_save_bonus
    long_shot_save_bonus: float = Field(default=0.5, ge=0.0, le=3.0, description="Extra keeper skill against long shots")

    # Source: SimulationConfig.keeper_positioning_enabled (issue #41)
    keeper_positioning_enabled: bool = Field(default=True, description="Keep goalkeepers off their posts, on the line between ball and goal")

    # Source: SimulationConfig.physics_3d_enabled (issue #129)
    physics_3d_enabled: bool = Field(default=True, description="Simulate ball height, flight, bounce and player momentum; off = flat model")

    # Source: SimulationConfig.crossbar_height / ball_bounce / ball_rolling_resistance / headers_enabled (issue #131)
    crossbar_height: float = Field(default=2.44, ge=1.5, le=4.0, description="Height of the crossbar above the grass in metres")
    ball_bounce: float = Field(default=0.62, ge=0.0, le=0.95, description="Share of its vertical speed the ball keeps in a bounce")
    ball_rolling_resistance: float = Field(default=0.9, ge=0.1, le=5.0, description="Deceleration of a rolling ball in m/s²")
    headers_enabled: bool = Field(default=True, description="Outfield players may head high balls")
    # Source: SimulationConfig.carry_slowdown … running_kick_error (issues #153, #154)
    carry_slowdown: float = Field(default=1.0, ge=0.0, le=2.0, description="How much the ball slows a carrier down")
    carry_risk: float = Field(default=1.0, ge=0.0, le=2.0, description="How much weaker a carrier is in duels at speed")
    heavy_touch_rate: float = Field(default=0.03, ge=0.0, le=1.0, description="Chance per tick of pushing the ball too far at 8 m/s")
    kick_setup_ticks: int = Field(default=5, ge=0, le=20, description="Longest time a player takes to stop before a pass or shot")
    ball_out_ticks: int = Field(default=15, ge=0, le=100, description="Shortest time between the ball going out and the restart")
    sprint_seconds: float = Field(default=9.0, ge=0.0, le=600.0, description="How long a player of stamina 10 can sprint; 0 = no limit")
    running_kick_error: float = Field(default=1.0, ge=0.0, le=3.0, description="How much running spoils passes and shots")

    # ── I. Substitutions (issue #101, IFAB Law 3) ──
    substitutions_enabled: bool = Field(default=True, description="Allow teams with a bench to make substitutions")
    max_substitutions: int = Field(default=5, ge=0, le=15, description="Substitutions per team")
    substitution_windows: int = Field(default=3, ge=0, le=15, description="Stoppages in which a team may substitute (half-time is free)")
    extra_time_extra_substitution: bool = Field(default=True, description="One extra substitution and window in extra time")
    sub_health_threshold: float = Field(default=50.0, ge=0.0, le=1000.0, description="Health below which a player is taken off")

    # ── J. Injuries (issue #102) ──
    injuries_enabled: bool = Field(default=True, description="Players can get injured during a match")
    injury_tackle_prob: float = Field(default=0.02, ge=0.0, le=1.0, description="Chance that a fair challenge hurts a fresh, average player")
    injury_base_rate: float = Field(default=0.00002, ge=0.0, le=1.0, description="Chance per tick of a non-contact injury while sprinting")
    injury_minor_share: float = Field(default=0.27, ge=0.0, le=1.0, description="Share of injuries that last for the match")
    injury_major_share: float = Field(default=0.10, ge=0.0, le=1.0, description="Share of injuries that force the player off")
    injury_knock_ticks: int = Field(default=150, ge=1, le=10000, description="Ticks until a knock wears off")
    injury_knock_factor: float = Field(default=0.90, ge=0.0, le=1.0, description="Performance with a knock")
    injury_minor_factor: float = Field(default=0.75, ge=0.0, le=1.0, description="Performance with a minor injury")
    injury_major_factor: float = Field(default=0.45, ge=0.0, le=1.0, description="Performance with a major injury")

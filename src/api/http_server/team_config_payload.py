"""Pydantic models for team-config HTTP validation.

API-layer-local; mirrors src/foundation/config_models TeamConfig constraints
but lives independently here per ADR-0006.
"""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from src.api.http_server.entrant_payload import STRATEGY


class PlayerLookPayload(BaseModel):
    """How a player is drawn in the 3D view; what is left out is up to chance."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    skin: Optional[int] = Field(default=None, ge=1, le=6)      # 1 the lightest, 6 the darkest
    hair: Optional[Literal["black", "dark_brown", "brown", "blond", "red", "grey", "none"]] = None
    beard: Optional[bool] = None
    build: Optional[Literal["slim", "normal", "strong"]] = None


class TeamPlayerPayload(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)
    name: Optional[str] = Field(default=None, max_length=64)
    role: Literal["GK", "DEF", "MID", "FWD"]
    speed: Optional[int] = Field(default=None, ge=1, le=20)
    skill: Optional[int] = Field(default=None, ge=1, le=20)
    strength: Optional[int] = Field(default=None, ge=1, le=20)
    discipline: Optional[int] = Field(default=None, ge=1, le=20)
    dribbling: Optional[int] = Field(default=None, ge=1, le=20)
    save: Optional[int] = Field(
        default=None, ge=0, le=20,
        validation_alias=AliasChoices("save", "save_reach"),
    )
    passing: Optional[int] = Field(default=None, ge=1, le=20)
    shooting: Optional[int] = Field(default=None, ge=1, le=20)
    stamina: Optional[int] = Field(default=None, ge=1, le=20)
    number: Optional[int] = Field(default=None, ge=0, le=99)
    # Issue #38 (IFAB Law 12/14): aggression + penalty-conversion ratings.
    offensive: Optional[int] = Field(default=None, ge=1, le=20)
    penalty: Optional[int] = Field(default=None, ge=1, le=20)
    foot: Optional[Literal["left", "right", "both"]] = None
    # Issue #131: play in the air.
    height_cm: Optional[int] = Field(default=None, ge=150, le=215)
    jumping: Optional[int] = Field(default=None, ge=1, le=20)
    heading: Optional[int] = Field(default=None, ge=1, le=20)
    vision: Optional[int] = Field(default=None, ge=1, le=20)
    decisions: Optional[int] = Field(default=None, ge=1, le=20)
    composure: Optional[int] = Field(default=None, ge=1, le=20)
    anticipation: Optional[int] = Field(default=None, ge=1, le=20)
    off_ball: Optional[int] = Field(default=None, ge=1, le=20)
    positioning: Optional[int] = Field(default=None, ge=1, le=20)
    flair: Optional[int] = Field(default=None, ge=1, le=20)
    teamwork: Optional[int] = Field(default=None, ge=1, le=20)
    temperament: Optional[int] = Field(default=None, ge=1, le=20)
    look: Optional[PlayerLookPayload] = None


class TeamConfigPayload(BaseModel):
    """Root payload for PUT /api/config/teams/<slug>."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    team_id: str = Field(pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=64)
    players: list[TeamPlayerPayload] = Field(min_length=5, max_length=11)
    # Issue #41: shirt colours for the viewers.
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    away_color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    # Issue #101: substitutes. None (omitted) keeps the saved YAML free of an
    # empty key for teams without a bench.
    bench: Optional[list[TeamPlayerPayload]] = Field(default=None, max_length=15)
    # Issue #239: the strategy this team plays.
    strategy: Optional[str] = Field(default=None, pattern=STRATEGY)


class TeamStrategyPayload(BaseModel):
    """Payload for PUT /api/config/teams/<slug>/strategy. None = no tactics of its own."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    strategy: Optional[str] = Field(pattern=STRATEGY)

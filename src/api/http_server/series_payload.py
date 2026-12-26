"""Pydantic model for POST /api/arena request body validation."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from src.api.http_server.entrant_payload import STRATEGY, TEAM


class StartSeriesPayload(BaseModel):
    """Two teams play a series of matches. Their strategies do not change in between."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    config_name: str = Field(pattern=STRATEGY)
    """Name of a saved match config (without .yaml extension), e.g. 'match_11v11'."""

    format: Literal["3-match", "5-match"]
    """Series length."""

    team_a: Optional[str] = Field(None, pattern=TEAM)
    team_b: Optional[str] = Field(None, pattern=TEAM)
    """Teams in the library. None = the teams of the config."""

    strategy_a: Optional[str] = Field(None, pattern=STRATEGY)
    strategy_b: Optional[str] = Field(None, pattern=STRATEGY)
    """Strategies in the library. None = the team's own."""

    seed_override: Optional[int] = Field(None, ge=0, le=2147483000)
    """Seed of the first match; the next ones use the numbers after it. None = the config's seed."""

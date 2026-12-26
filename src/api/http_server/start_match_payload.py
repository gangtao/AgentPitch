"""Pydantic model for POST /api/matches request body validation."""
from __future__ import annotations
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional

from src.api.http_server.entrant_payload import STRATEGY, TEAM


class StartMatchPayload(BaseModel):
    """Validates the request body for POST /api/matches endpoint.

    All fields validated according to the Matches Start sub-view
    requirements from design/ux/match.md.
    """
    model_config = ConfigDict(frozen=True)

    config_name: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]{1,64}$",
        description="Name of the match configuration file (without .yaml extension)"
    )
    team_a: Optional[str] = Field(None, pattern=TEAM, description="Team A. None = the team of the config")
    team_b: Optional[str] = Field(None, pattern=TEAM, description="Team B. None = the team of the config")
    strategy_a: Optional[str] = Field(None, pattern=STRATEGY, description="Strategy of team A. None = the team's own")
    strategy_b: Optional[str] = Field(None, pattern=STRATEGY, description="Strategy of team B. None = the team's own")
    match_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]{1,128}$",
        description="Unique identifier for this match run"
    )
    seed_override: Optional[int] = Field(
        None,
        ge=0,
        le=2147483647,
        description="Optional seed override; if None, uses config's seed"
    )
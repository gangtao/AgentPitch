"""Pydantic model for POST /api/leagues request body validation."""
from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.api.http_server.entrant_payload import EntrantPayload


class StartLeaguePayload(BaseModel):
    """Validates the request body for POST /api/leagues endpoint.

    Starts a new Strategy League tournament by running a round-robin
    schedule of N teams (even count, 2-16). Each match uses the specified
    config; every team brings its own squad and tactics.
    """
    model_config = ConfigDict(frozen=True, strict=True)

    name: str
    """Display name for the league. Max 64 chars."""

    config_name: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]{1,64}$",
    )
    """Name of a saved match config (without .yaml extension)."""

    num_rounds: int = 1
    """1 = single round-robin, 2 = double round-robin."""

    entrants: tuple[EntrantPayload, ...] = Field(default=(), strict=False)
    """Who takes part: teams, or strategies that share the squads of the config."""

    @model_validator(mode="before")
    @classmethod
    def _strategies_are_entrants(cls, data):
        """`strategies`, a list of names, was the only way before issue #239."""
        if isinstance(data, dict) and "strategies" in data and "entrants" not in data:
            names = data["strategies"]
            if not isinstance(names, list):
                raise ValueError("strategies must be a list")
            data = {**{k: v for k, v in data.items() if k != "strategies"}, "entrants": [{"strategy": name} for name in names]}
        return data

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v: str) -> str:
        if not v or len(v) > 64:
            raise ValueError("name must be 1-64 characters")
        return v

    @field_validator("num_rounds")
    @classmethod
    def _validate_num_rounds(cls, v: int) -> int:
        if v not in (1, 2):
            raise ValueError("num_rounds must be 1 or 2")
        return v

    @model_validator(mode="after")
    def _check_strategy_constraints(self) -> "StartLeaguePayload":
        n = len(self.entrants)
        if n < 2 or n > 32:
            raise ValueError("a league has 2-32 entrants")
        if n % 2 != 0:
            raise ValueError("League requires an even number of teams")
        return self

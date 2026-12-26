"""Pydantic model for POST /api/arena request body validation."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

NAME = r"^[A-Za-z0-9_-]{1,64}$"


class StartSeriesPayload(BaseModel):
    """Two saved strategies play a series of matches. They do not change in between."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    config_name: str = Field(pattern=NAME)
    """Name of a saved match config (without .yaml extension), e.g. 'match_11v11'."""

    format: Literal["3-match", "5-match"]
    """Series length."""

    strategy_a: str = Field(pattern=NAME)
    """Team A's strategy in the library."""

    strategy_b: str = Field(pattern=NAME)
    """Team B's strategy in the library."""

    seed_override: Optional[int] = Field(None, ge=0, le=2147483000)
    """Seed of the first match; the next ones use the numbers after it. None = the config's seed."""

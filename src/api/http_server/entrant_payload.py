"""Who takes part in a match, series, cup or league (issue #239)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.languages import say

STRATEGY = r"^[A-Za-z0-9_-]{1,64}$"
TEAM = r"^[a-z0-9_-]{1,64}$"


class EntrantPayload(BaseModel):
    """A team with its tactics, a team with another strategy, or a strategy alone.

    A strategy alone plays with the squad that the match config gives its side.
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    team: Optional[str] = Field(None, pattern=TEAM)
    strategy: Optional[str] = Field(None, pattern=STRATEGY)

    @model_validator(mode="after")
    def _somebody(self) -> "EntrantPayload":
        if not self.team and not self.strategy:
            raise ValueError(say("entrant.none", "Choose a team or a strategy"))
        return self

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ScoutFilter(BaseModel):
    team: str = Field(min_length=1)
    map: str | None = None
    players: list[str] = Field(default_factory=list)
    agents: list[str] = Field(default_factory=list)
    comp: str | None = None
    patch: list[str] = Field(default_factory=list)
    side: Literal["atk", "def"] | None = None
    weapon: str | None = None
    abilities: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    t_from: int = Field(default=0, ge=0)
    t_to: int = Field(default=100, ge=0)
    estimate_landing: bool = False

    @model_validator(mode="after")
    def time_window_is_ordered(self) -> ScoutFilter:
        if self.t_to < self.t_from:
            raise ValueError("t_to must be greater than or equal to t_from")
        return self


class OperatorFilter(ScoutFilter):
    weapon: Literal["Operator", "Odin"] = "Operator"


class Evidence(BaseModel):
    rounds: int
    total_rounds: int
    matches: int
    pct: float
    confidence: Literal["low", "medium", "high"]
    date_range: tuple[str, str]
    patch_range: tuple[str, str] = ("", "")


class BinAbility(BaseModel):
    ability: str
    agent: str | None
    casts: int


class HeatBin(BaseModel):
    abilities: list[BinAbility]
    radius: float
    points: list[tuple[float, float]]
    u: float
    v: float
    count: int
    rounds: int
    map: str | None = None


class Tendency(BaseModel):
    casts: int
    median_time_s: float | None
    id: str
    text: str
    callout: str
    u: float
    v: float
    evidence: Evidence
    map: str | None = None
    ability: str | None = None
    agent: str | None = None
    category: str | None = None
    estimated: bool = False


class UtilityResponse(BaseModel):
    bins: list[HeatBin]
    tendencies: list[Tendency]
    evidence: Evidence

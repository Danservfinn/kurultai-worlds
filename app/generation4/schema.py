"""Versioned, data-only simulation recipes. All rates in the input are illustrative."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION = "g4.0"


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Profile:
    name: str
    unit: str
    price: int
    cost: int
    leads: int
    hours: float
    repeat: float
    season: float
    collection: int
    acquisition: int


PROFILES = {
    "hvac": Profile("Raleigh HVAC", "visit", 420, 165, 108, 2.1, 0.14, 0.36, 12, 48),
    "fleet": Profile(
        "Pantheo · fleet", "rental day", 142, 44, 84, 0.6, 0.09, 0.17, 5, 26
    ),
    "studio": Profile(
        "Kurultai LLC · services", "engagement", 2400, 610, 14, 15, 0.28, 0.08, 35, 235
    ),
    "saas": Profile(
        "Parse Agents · subscription",
        "account month",
        115,
        17,
        65,
        0.36,
        0.87,
        0.05,
        2,
        64,
    ),
    "media": Profile(
        "Parse Media · sponsorships", "placement", 900, 240, 22, 4, 0.24, 0.15, 28, 95
    ),
    "agency": Profile(
        "rocketscience.ing · agency", "project", 1800, 460, 22, 12, 0.21, 0.1, 24, 122
    ),
    "audience": Profile(
        "AgentSurvivor · memberships",
        "member month",
        22,
        4,
        145,
        0.12,
        0.64,
        0.13,
        2,
        12,
    ),
    "custom": Profile("Custom business", "sale", 300, 95, 80, 1.4, 0.15, 0.1, 10, 40),
}
SHOCKS = {
    "billing": "Unbilled work",
    "feed": "Stale dispatch feed",
    "supplier": "Parts delay",
    "exit": "Staff departure",
    "collections": "Late collections",
    "competition": "Competitor discount",
    "weather": "Demand spike",
    "downturn": "Lost customer group",
    "ad_cost": "Ad price surge",
    "outage": "Offline period",
    "owner": "Owner unavailable",
    "conflict": "Staff reschedule",
    "quality": "Rework surge",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class Spec(Strict):
    segment: Literal[
        "base",
        "emergency",
        "replacement",
        "maintenance",
        "commercial",
        "property",
        "construction",
        "premium",
    ] = "base"
    business: str = "hvac"
    months: int = Field(12, ge=1, le=36)
    seed: int = Field(910, ge=0, le=2147483647)
    marketing: int = Field(0, ge=0, le=20000)
    base_ads: int = Field(0, ge=0, le=20000)
    price_change: int = Field(0, ge=-40, le=60)
    hires: int = Field(0, ge=0, le=5)
    automation: bool = False
    negotiate: bool = False
    staff: int = Field(2, ge=1, le=30)
    cash: int = Field(40000, ge=0, le=100000000)
    overhead: int = Field(4200, ge=0, le=500000)
    wage: int = Field(32, ge=0, le=1000)
    reserve: int = Field(7500, ge=0, le=10000000)
    elasticity: float = Field(1.7, ge=0.2, le=5)
    price: int | None = Field(None, ge=1, le=100000)
    cost: int | None = Field(None, ge=0, le=100000)
    leads: int | None = Field(None, ge=1, le=400)
    hours: float | None = Field(None, ge=0.05, le=80)
    collection: int | None = Field(None, ge=0, le=120)
    repeat: float | None = Field(None, ge=0, le=0.95)
    acquisition: int | None = Field(None, ge=1, le=10000)
    stress: list[str] = Field(default_factory=list, max_length=len(SHOCKS))
    parent: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    # Synthetic historical monthly inquiries. No PII or arbitrary files.
    history: list[int] = Field(default_factory=list, max_length=72)

    @model_validator(mode="after")
    def check(self):
        if (
            self.business not in PROFILES
            or set(self.stress) - SHOCKS.keys()
            or len(set(self.stress)) != len(self.stress)
        ):
            raise ValueError("invalid recipe")
        if self.history and (
            len(self.history) < 6 or not all(0 <= v <= 400 for v in self.history)
        ):
            raise ValueError("history needs 6–72 monthly counts from 0 through 400")
        return self

    def profile(self):
        import dataclasses

        p = PROFILES[self.business]
        return dataclasses.replace(
            p,
            **{
                k: v
                for k, v in self.model_dump().items()
                if k in vars(p) and v is not None
            },
        )


class Plan(Strict):
    segment: Literal[
        "base",
        "emergency",
        "replacement",
        "maintenance",
        "commercial",
        "property",
        "construction",
        "premium",
    ] = "base"
    ads: int = Field(0, ge=0, le=40000)
    price: int = Field(100, ge=60, le=160)
    hires: int = Field(0, ge=0, le=5)
    automate: bool = False
    negotiate: bool = False
    control: bool = False
    reconcile: bool = False
    substitute: bool = False
    respect_schedule: bool = False
    verify: bool = False
    repair: Literal["billing", "feed", "both", "none"] = "none"

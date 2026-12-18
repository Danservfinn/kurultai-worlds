"""Shared operator messages for trusted local clients and the wire bridge."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class Intent:
    operation: str
    object_id: str
    params: Mapping[str, Any] = field(default_factory=dict)
    amount_minor: int = 0
    effect_key: str = ""
    reason: str = ""
    scope: str = "company"


@dataclass(frozen=True)
class Response:
    text: str = ""
    intents: tuple[Intent, ...] = ()
    finished: bool = False


@dataclass(frozen=True)
class Observation:
    turn: int
    at: int
    role: str
    scope: str
    view: Mapping[str, Any]
    budget: Mapping[str, Any]
    digest: str = ""


class Responder(Protocol):
    name: str

    def respond(self, observation: Observation) -> Response: ...

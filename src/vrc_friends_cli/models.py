from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class User:
    id: str
    display_name: str
    requires_two_factor: tuple[str, ...]

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> User:
        requires = payload.get("requiresTwoFactorAuth", [])
        if not isinstance(requires, Sequence):
            requires = []
        methods = tuple(str(method) for method in requires)
        return cls(
            id=str(payload.get("id", "")),
            display_name=str(payload.get("displayName", "")),
            requires_two_factor=methods,
        )


@dataclass(frozen=True)
class Friend:
    id: str
    display_name: str
    username: str | None
    status: str | None
    status_description: str | None
    bio_links: tuple[str, ...]

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> Friend:
        bio_links = payload.get("bioLinks", [])
        if not isinstance(bio_links, Sequence):
            bio_links = []
        username = payload.get("username")
        if username is not None:
            username = str(username)
        status = payload.get("status")
        if status is not None:
            status = str(status)
        status_description = payload.get("statusDescription")
        if status_description is not None:
            status_description = str(status_description)
        return cls(
            id=str(payload.get("id", "")),
            display_name=str(payload.get("displayName", "")),
            username=username,
            status=status,
            status_description=status_description,
            bio_links=tuple(str(link) for link in bio_links),
        )

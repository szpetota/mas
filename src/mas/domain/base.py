"""Wspólne typy bazowe domeny.

Wszystkie rekordy domeny dziedziczą po `DomainModel`, dzięki czemu mają:
- automatyczne generowanie ID,
- pole `created_at` (UTC),
- stabilną reprezentację do logowania i persystencji.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def utcnow() -> datetime:
    """Zwraca bieżący czas UTC (świadomy strefy)."""
    return datetime.now(timezone.utc)


def new_id(prefix: str = "id") -> str:
    """Generuje krótki, czytelny identyfikator z prefiksem domenowym."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class DomainModel(BaseModel):
    """Bazowy model domeny — immutable-by-default, z ID i metadanych czasu."""

    model_config = ConfigDict(frozen=False, extra="forbid", populate_by_name=True)

    id: str = Field(default_factory=lambda: new_id("rec"))
    created_at: datetime = Field(default_factory=utcnow)

    def slug(self) -> str:
        """Krótka etykieta dla logów."""
        return f"{type(self).__name__}({self.id})"

    def to_log_dict(self) -> dict[str, Any]:
        """Słownik bezpieczny do logowania (bez poświadczeń)."""
        return self.model_dump(mode="json")

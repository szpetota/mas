"""Wspólne fixture dla testów."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import AsyncIterator

import pytest

from mas.events.bus import EventBus
from mas.memory.system import MemorySystem


@pytest.fixture
def tmp_storage(tmp_path: Path) -> Path:
    """Katalog tymczasowy na pamięć systemu."""
    return tmp_path / "storage"


@pytest.fixture
def event_bus() -> EventBus:
    return EventBus()


@pytest.fixture
def memory(tmp_storage: Path, event_bus: EventBus) -> MemorySystem:
    return MemorySystem(base_dir=tmp_storage, event_bus=event_bus, top_k=3)

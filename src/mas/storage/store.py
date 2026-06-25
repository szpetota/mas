"""Warstwa persystencji — proste, atomowe magazyny JSONL.

Wybór JSONL (a nie bazy) jest celowy dla tej wersji systemu:
- zero zewnętrznych zależności,
- łatwe debugowanie (każdy rekord to linia JSON),
- naturalna append-only semantyka dla episodic/failure memory,
- łatwa wymiana na SQLite/Vector DB bez zmiany kontraktu repozytoriów.

Magazyny są thread-safe na poziomie procesu (asyncio.Lock).
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Generic, Iterable, Type, TypeVar

from pydantic import BaseModel

from mas.domain.base import DomainModel

T = TypeVar("T", bound=BaseModel)


class JsonlStore(Generic[T]):
    """Append-only / load-all magazyn JSONL dla modeli Pydantic."""

    def __init__(self, path: str | os.PathLike[str], model: Type[T]) -> None:
        self._path = Path(path)
        self._model = model
        self._lock = asyncio.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.touch(exist_ok=True)

    async def append(self, item: T) -> None:
        """Atomowo dopisuje rekord do pliku."""
        line = item.model_dump_json()
        async with self._lock:
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    async def append_many(self, items: Iterable[T]) -> None:
        lines = [it.model_dump_json() for it in items]
        async with self._lock:
            with self._path.open("a", encoding="utf-8") as fh:
                for line in lines:
                    fh.write(line + "\n")

    def load_all(self) -> list[T]:
        """Synchronicznie wczytuje wszystkie rekordy (używane przy starcie)."""
        records: list[T] = []
        if not self._path.exists():
            return records
        with self._path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(self._model.model_validate_json(line))
                except Exception:  # noqa: BLE001 - omijamy uszkodzone linie
                    continue
        return records

    async def rewrite(self, items: Iterable[T]) -> None:
        """Nadpisuje cały plik nową zawartością (dla strategii/reguł)."""
        lines = [it.model_dump_json() for it in items]
        async with self._lock:
            tmp = self._path.with_suffix(self._path.suffix + ".tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                for line in lines:
                    fh.write(line + "\n")
            os.replace(tmp, self._path)

    def __len__(self) -> int:
        if not self._path.exists():
            return 0
        return sum(1 for line in self._path.read_text(encoding="utf-8").splitlines() if line.strip())


__all__ = ["JsonlStore"]

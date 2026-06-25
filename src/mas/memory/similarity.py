"""Funkcje podobieństwa tekstowego dla retrievalu pamięci.

Implementacja jest celowo prosta (token overlap / Jaccard), aby system działał
bez zewnętrznych modeli embeddingowych. Kontrakt `score(a, b) -> float w [0,1]`
pozwala wprodukcji podmienić to na cosine similarity bez zmian wywołań.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)

# Słowa eliminowane jako no-signal.
_STOPWORDS: frozenset[str] = frozenset(
    {
        "i", "w", "na", "z", "do", "o", "po", "the", "a", "an", "of", "to",
        "and", "or", "for", "is", "are", "be", "in", "on", "się", "nie",
        "który", "tego", "dla", "jak", "co", "że", "od", "tu", "tam",
    }
)


def tokenize(text: str) -> list[str]:
    """Tokenizacja + lowercasing + usunięcie stop-words."""
    return [t for t in (m.group(0).lower() for m in _TOKEN_RE.finditer(text)) if t not in _STOPWORDS]


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    """Indeks Jaccarda pomiędzy zbiorami tokenów."""
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    union = sa | sb
    if not union:
        return 0.0
    return len(sa & sb) / len(union)


def counter_cosine(a: Iterable[str], b: Iterable[str]) -> float:
    """Cosine similarity na wektorach częstości tokenów."""
    ca, cb = Counter(a), Counter(b)
    if not ca or not cb:
        return 0.0
    common = set(ca) & set(cb)
    dot = sum(ca[t] * cb[t] for t in common)
    na = sum(v * v for v in ca.values()) ** 0.5
    nb = sum(v * v for v in cb.values()) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def score(query: str, candidate: str) -> float:
    """Łączony score podobieństwa (max z Jaccard i cosine)."""
    qt, ct = tokenize(query), tokenize(candidate)
    return max(jaccard(qt, ct), counter_cosine(qt, ct))


__all__ = ["tokenize", "jaccard", "counter_cosine", "score"]

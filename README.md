# 🧠 Autonomous Multi-Agent System (MAS)

Autonomiczny, samodoskonalący się system wieloagentowy napisany w Pythonie 3.12+.
Modularna, event-driven, asynchroniczna architektura gotowa do dalszego rozwoju w kierunku enterprise.

---

## 📐 Architektura

```
Task
 ↓
Planner ──── Memory Retrieval (Episodic + Semantic + Strategy + Failure)
 ↓              ↓
Worker ──── Tool Calling (ReAct)
 ↓
Verifier ──── Worker Evaluation + Planner Meta-Evaluation + Root Cause Analysis
 ↓
Accepted?
 ├── TAK → Learning Engine → Memory Update → Lepsze decyzje w przyszłości
 └── NIE → Feedback → Planner (nowa strategia) → Worker (ponownie)
             └── do sukcesu lub limitu iteracji (Reflection Loop)
```

Każde zadanie zwiększa skuteczność systemu. Każda porażka dostarcza informacje do poprawy.

---

## 🧩 Komponenty

### Agenci

| Agent | Rola | Kluczowe odpowiedzialności |
|---|---|---|
| **Planner** | Centralny decydent | Analiza zadania, dekompozycja, wybór strategii z historii, Memory Retrieval Pipeline, autorefleksja, Self-Improvement Mode |
| **Worker** | Wykonawca | Realizacja planu krok po kroku, ReAct (Reason→Act→Observe), Tool Calling, zapis śladu wykonania |
| **Verifier** | Kontrola jakości | 6-kryterialna ocena Workera + 5-wymiarowa meta-weryfikacja Plannera + Root Cause Analysis |
| **Learning Engine** | Samodoskonalenie | Jedyny komponent z prawem zapisu wiedzy trwałej, Memory Consolidation, promocja reguł semantycznych |

### Pamięć (5 typów)

| Typ | Pytanie | Trwałość |
|---|---|---|
| **Working Memory** | Aktualny stan zadania | RAM (per zadanie) |
| **Episodic Memory** | Co wydarzyło się wcześniej? | JSONL (persystentna) |
| **Semantic Memory** | Czego nauczyliśmy się ogólnie? | JSONL (tylko Learning Engine) |
| **Strategy Memory** | Która strategia jest najlepsza? | JSONL (ranking skuteczności) |
| **Failure Memory** | Czego nie robić? | JSONL (wzorce błędów) |

> **Krytyczna zasada**: Planner, Worker i Verifier nie mogą modyfikować wiedzy trwałej. Tylko Learning Engine.

### Narzędzia (Tools)

| Narzędzie | Status |
|---|---|
| Calculator | ✅ Działające (bezpieczne AST, bez eval) |
| Code Execution | ✅ Sandbox (whitelist funkcji) |
| Web Search | Mock (gotowy do podpięcia API) |
| File System | ✅ Scoped read-only (path traversal guard) |
| RAG / Vector DB / SQL / Browser | 🔌 Gotowe do integracji |

### Strategie

`direct_execution` · `decompose_and_solve` · `iterative_refinement` · `research_then_act` · `tree_search`

---

## 🚀 Szybki start

```bash
cd C:\Users\User\ZCodeProject\mas

# Instalacja
pip install -e ".[dev]"

# Demo (pełna pętla + Reflection Loop + samodoskonalenie)
python examples\demo.py

# Testy (50 testów jednostkowych + integracyjnych)
python -m pytest -q
```

---

## 📂 Struktura projektu

```
mas/
├── config.yaml                    # Konfiguracja YAML
├── pyproject.toml                 # Packaging (setuptools)
├── README.md                      # Ten plik
├── examples/
│   └── demo.py                    # Przykładowy przebieg
├── storage/                       # Persystentna pamięć (JSONL)
├── src/mas/
│   ├── __init__.py
│   ├── api/                       # Publiczna fasada
│   │   ├── config.py              # SystemConfig (YAML → dataclass)
│   │   └── system.py              # MultiAgentSystem + TaskOutcome
│   ├── agents/                    # Agenci
│   │   ├── base.py                 # Agent + AgentContext (DI)
│   │   ├── planner.py             # Planner + Reflection + Self-Improvement
│   │   ├── worker.py              # Worker (ReAct + Tool Calling)
│   │   ├── verifier.py            # Verifier + RCA + Meta-Evaluation
│   │   └── learning.py            # Learning Engine (jedyny pisarz wiedzy)
│   ├── domain/                    # Modele domenowe (Pydantic)
│   │   ├── base.py                 # DomainModel (ID, timestamp)
│   │   ├── enums.py                # TaskStatus, Outcome, FailureSourceKind…
│   │   ├── task.py                 # Task, Plan, PlanStep, WorkingMemory
│   │   ├── execution.py            # WorkerResult, VerificationResult,
│   │   │                           # PlannerEvaluation, FailureSource…
│   │   └── memory.py               # Episode, Rule, StrategyStats,
│   │                               # FailurePattern, Experience, Reflection…
│   ├── events/                    # Event Bus (pub/sub)
│   │   ├── base.py                 # Event, EventHandler, EVENT_TYPES
│   │   ├── bus.py                  # EventBus (async, wildcard, izolacja)
│   │   └── domain_events.py        # 14 konkretnych zdarzeń domenowych
│   ├── llm/                       # Klient LLM
│   │   ├── client.py               # LLMClient, DeterministicLLMClient, StubLLMClient
│   │   └── eval.py                 # Bezpieczna ewaluacja wyrażeń
│   ├── memory/                    # Warstwa pamięci
│   │   ├── similarity.py           # Jaccard + cosine similarity (lexical)
│   │   └── system.py               # MemorySystem (5 typów + protokół dostępu)
│   ├── strategies/                # Biblioteka strategii
│   │   └── base.py                 # Strategy + StrategyLibrary
│   ├── tools/                     # Narzędzia
│   │   └── base.py                 # Tool, Calculator, CodeExecution,
│   │                               # FileSystem, WebSearch, ToolRegistry
│   └── storage/                   # Persystencja
│       └── store.py                 # JsonlStore (append-only, rewrite)
└── tests/
    ├── conftest.py                 # Fixture (tmp_storage, event_bus, memory)
    ├── test_models.py              # 11 testów — modele domenowe
    ├── test_events.py              # 5 testów — Event Bus
    ├── test_memory.py              # 10 testów — pamięć + similarity
    ├── test_tools.py               # 7 testów — narzędzia + strategie
    ├── test_agents.py              # 7 testów — Planner, Worker, Verifier, Learning
    ├── test_integration.py         # 4 testy — pełna pętla MultiAgentSystem
    └── test_config.py              # 3 testów — YAML/DICT konfiguracja
```

**Łącznie**: ~40 plików źródłowych · 50 testów · 0 zewnętrznych zależności runtime

---

## 📊 Modele danych (kluczowe)

```python
# Wejście
Task(description, requirements, constraints)

# Plan
Plan(strategy_name, reasoning_mode, steps[], confidence, memory_context)

# Wynik Workera
WorkerResult(result, execution_log, reasoning, tools_used, execution_time)

# Weryfikacja
VerificationResult(status="accepted"|"rejected", score, feedback, detected_problems)
PlannerEvaluation(understanding_score, strategy_score, decomposition_score,
                  memory_usage_score, efficiency_score, comments)
FailureSource(source="planner"|"worker"|"memory"|"tool"|"mixed", confidence, explanation)

# Pamięć
Episode(task_type, strategy_used, outcome, score, lesson)
Rule(description, confidence, support_count)
StrategyStats(strategy_name, total_uses, success_count, average_score)
FailurePattern(task_type, failed_strategy, root_cause, lesson)

# Nauka
Experience(task_description, strategy_used, verifier_score, planner_score, lessons_learned)
PlanReflection(what_worked, what_failed, alternative_strategies, confidence_adjustment)
```

---

## 🔄 Reflection Loop — przykład z demo

```
ZADANIE 3: Zadanie złożone (próg akceptacji = 0.999)
─────────────────────────────────────────────────────
Iteracja 1 → strategia: direct_execution     → ODRZUCONE (score=0.92 < 0.999)
Iteracja 2 → strategia: decompose_and_solve  → ODRZUCONE (score=0.92 < 0.999)
Iteracja 3 → strategia: iterative_refinement  → ODRZUCONE → FINALNA PORAZKA
              ↓
Learning Engine zapisuje do:
  - Episodic Memory (epizod porażki)
  - Strategy Memory (aktualizuje statystyki 3 strategii)
  - Failure Memory (wzorzec błędu)
```

---

## 🛠️ Technologia

- **Python 3.12+** — type hints, match/case, asyncio
- **Pydantic v2** — walidacja, serializacja, immutable models
- **Asyncio** — asynchroniczny Event Bus, async agenty
- **YAML** — konfiguracja bez zmian w kodzie
- **JSONL** — persystencja bez zależności (łatwa wymiana na SQLite/Postgres)
- **Dependency Injection** — AgentContext wstrzykiwany do każdego agenta
- **Clean Architecture / DDD** — domena, aplikacja, infrastruktura oddzielone

---

## 🔮 Przyszłe rozszerzenia

Architektura jest gotowa na:

- **Supervisor** — okresowa optymalizacja Plannera, tworzenie strategii, analiza globalna
- **Wielu Workerów / Verifierów** — specjalizacje, routing, ensemble reasoning, głosowanie
- **Prawdziwy LLM** — podpięcie OpenAI / Anthropic / lokalnego serwera (interfejs gotowy)
- **Vector Database** — semantyczny retrieval (zamień lexical similarity na cosine embeddings)
- **RAG / Web Search / Browser Automation** — gotowe sloty w ToolRegistry
- **API REST / WebSocket** — fasada gotowa do owinięcia w FastAPI

---

## 📋 Licencja

MIT

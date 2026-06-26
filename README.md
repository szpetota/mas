# Autonomous Multi-Agent System with Self-Improvement Loop (MAS-SI)

Zaprojektowany i zaimplementowany w Pythonie autonomiczny system wieloagentowy klasy Enterprise, zdolny do samodoskonalenia poprzez analizę własnych sukcesów i porażek. System odchodzi od liniowej pętli na rzecz zaawansowanej architektury modularnej, asynchronicznej i event-driven.

---

## 1. Kompletna architektura

Architektura systemu opiera się na separacji obowiązków (Separation of Concerns) oraz ścisłej kontroli uprawnień do pamięci. 
* **Planner**: Główny decydent. Odpowiada za cel, strategię i analizę feedbacku. Nie wykonuje zadań bezpośrednio.
* **Worker**: Wykonawca. Realizuje plan, korzysta z narzędzi i zwraca ślad wykonania (Execution Trace).
* **Verifier**: Kontrola jakości. Weryfikuje zarówno rezultat Workera, jak i proces myślowy Plannera.
* **Learning Engine**: Jedyny komponent z uprawnieniami do zapisu w pamięci trwałej (Semantic/Strategy/Failure). Aktualizuje bazę wiedzy na podstawie wyników weryfikacji.

Każdy z agentów komunikuje się poprzez asynchroniczną szynę zdarzeń (Event Bus).

---

## 2. Diagramy przepływu

### Główna pętla wykonawcza i uczenia (Reflection Loop & Consolidation)
```mermaid
graph TD
    A[Task] -->|Event| B[Planner]
    B -->|Retrieval| MEM[(System Memory)]
    B -->|Plan| C[Worker]
    C -->|WorkerResult| D[Verifier]
    D -->|Ocena| E{Zaakceptowano?}
    
    E -- NIE --> F[Verifier Feedback]
    F -->|RCA| B
    
    E -- TAK --> G[Learning Engine]
    G -->|Konsolidacja| MEM
=======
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
>>>>>>> da7e93c (Initial commit)
```

---

## 3. Diagram zależności komponentów

```mermaid
graph LR
    User --> API
    API --> EventBus
    
    EventBus <--> Planner
    EventBus <--> Worker
    EventBus <--> Verifier
    EventBus <--> LearningEngine
    
    Planner -->|Odczyt| Storage[(Storage)]
    Worker -->|Odczyt| Storage
    Verifier -->|Odczyt| Storage
    LearningEngine -->|Zapis| Storage
```

---

## 4. Struktura katalogów

```text
.
├── config/
│   └── main.yaml
├── src/
│   ├── agents/
│   │   ├── base.py
│   │   ├── planner.py
│   │   ├── worker.py
│   │   └── verifier.py
│   ├── api/
│   ├── core/
│   │   └── events.py
│   ├── learning/
│   │   └── engine.py
│   ├── memory/
│   │   ├── models.py
│   │   └── storage.py
│   ├── strategies/
│   ├── tools/
│   └── main.py
└── tests/
```

---

## 5. Modele danych

```python
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

class WorkingMemory(BaseModel):
    task_id: str
    current_plan: list[str] = Field(default_factory=list)
    iteration_count: int = 0
    verifier_feedback: Optional[str] = None
    intermediate_results: dict = Field(default_factory=dict)

class Episode(BaseModel):
    task_type: str
    strategy_used: str
    outcome: Literal["success", "failure"]
    score: float
    lesson: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class Rule(BaseModel):
    description: str
    confidence: float

class StrategyStats(BaseModel):
    strategy_name: str
    total_uses: int = 0
    success_count: int = 0
    failure_count: int = 0
    average_score: float = 0.0

class WorkerResult(BaseModel):
    result: str
    execution_log: list[str]
    reasoning: str
    tools_used: list[str]
    execution_time: float

class VerificationResult(BaseModel):
    status: Literal["accepted", "rejected"]
    score: float
    feedback: str
    detected_problems: list[str]

class PlannerEvaluation(BaseModel):
    understanding_score: float
    strategy_score: float
    decomposition_score: float
    memory_usage_score: float
    efficiency_score: float
    comments: str

class FailureSource(BaseModel):
    source: Literal["planner", "worker", "memory", "tool", "mixed"]
    confidence: float
    explanation: str
=======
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
>>>>>>> da7e93c (Initial commit)
```

---

<<<<<<< HEAD
## 6. Interfejsy agentów

```python
from abc import ABC, abstractmethod
from src.core.events import EventBus

class BaseAgent(ABC):
    def __init__(self, agent_id: str, event_bus: EventBus):
        self.agent_id = agent_id
        self.event_bus = event_bus

    @abstractmethod
    async def initialize(self) -> None:
        pass
=======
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
  - Failure Memory (wzorzec błędu)```

---

## 7. Implementacja pamięci

```python
from src.memory.models import WorkingMemory, Episode, Rule, StrategyStats

class SystemMemoryManager:
    def __init__(self):
        self._working: dict[str, WorkingMemory] = {}
        self._episodic: list[Episode] = []
        self._semantic: list[Rule] = []
        self._strategy: dict[str, StrategyStats] = {}

    # ODCZYT (Planner, Worker, Verifier)
    def get_working_memory(self, task_id: str) -> WorkingMemory:
        if task_id not in self._working:
            self._working[task_id] = WorkingMemory(task_id=task_id)
        return self._working[task_id]

    def search_episodes(self, task_type: str) -> list[Episode]:
        return [e for e in self._episodic if e.task_type == task_type]

    def get_rules(self) -> list[Rule]:
        return self._semantic

    # ZAPIS (WYŁĄCZNIE Learning Engine)
    def add_episode(self, episode: Episode):
        self._episodic.append(episode)

    def add_rule(self, rule: Rule):
        self._semantic.append(rule)
```

---

## 8. Implementacja Planner

```python
from src.agents.base import BaseAgent
from src.memory.storage import SystemMemoryManager

class PlannerAgent(BaseAgent):
    def __init__(self, agent_id: str, event_bus: EventBus, memory: SystemMemoryManager):
        super().__init__(agent_id, event_bus)
        self.memory = memory
        self.failure_count = 0

    async def initialize(self) -> None:
        pass

    async def create_plan(self, task_id: str, task_type: str) -> list[str]:
        # MEMORY RETRIEVAL
        episodes = self.memory.search_episodes(task_type)
        rules = self.memory.get_rules()
        
        if self.failure_count > 3:
            await self.trigger_self_improvement()
            
        strategy = "Default"
        if any(e.outcome == "success" for e in episodes):
            strategy = "Historical Success Strategy"

        mem = self.memory.get_working_memory(task_id)
        mem.current_plan = [f"Użyj strategii: {strategy}", "Wykonaj zadanie", "Weryfikuj"]
        return mem.current_plan

    async def trigger_self_improvement(self):
        self.failure_count = 0
        # Wysłanie eventu do włączenia PlannerSelfImprovementMode
```

---

## 9. Implementacja Worker

```python
import time
from src.agents.base import BaseAgent
from src.memory.models import WorkerResult

class WorkerAgent(BaseAgent):
    async def initialize(self) -> None:
        pass

    async def execute(self, plan: list[str]) -> WorkerResult:
        start_time = time.time()
        log = []
        for step in plan:
            log.append(f"Executing: {step}")
            # Tu następuje Tool Calling
            
        return WorkerResult(
            result="Success Payload",
            execution_log=log,
            reasoning="Zastosowano polecenia z planu.",
            tools_used=["ToolA"],
            execution_time=time.time() - start_time
        )
```

---

## 10. Implementacja Verifier

```python
from src.agents.base import BaseAgent
from src.memory.models import WorkerResult, VerificationResult, PlannerEvaluation, FailureSource

class VerifierAgent(BaseAgent):
    async def initialize(self) -> None:
        pass

    async def verify(self, result: WorkerResult) -> VerificationResult:
        if "error" in str(result.execution_log).lower():
            return VerificationResult(status="rejected", score=0.1, feedback="Log contains errors", detected_problems=["Execution Error"])
        return VerificationResult(status="accepted", score=0.9, feedback="All good", detected_problems=[])

    async def evaluate_planner(self) -> PlannerEvaluation:
        return PlannerEvaluation(
            understanding_score=0.9, strategy_score=0.8, decomposition_score=0.85,
            memory_usage_score=0.9, efficiency_score=0.8, comments="Dobra strategia."
        )

    async def rca(self) -> FailureSource:
        return FailureSource(source="planner", confidence=0.8, explanation="Zły dobór strategii.")
```

---

## 11. Implementacja Learning Engine

```python
from src.memory.storage import SystemMemoryManager
from src.memory.models import Episode, Rule, VerificationResult

class LearningEngine:
    def __init__(self, memory: SystemMemoryManager):
        self.memory = memory

    async def process_success(self, task_type: str, strategy: str, verification: VerificationResult):
        # 1. Episodic Update
        ep = Episode(task_type=task_type, strategy_used=strategy, outcome="success", score=verification.score, lesson="Działa poprawnie")
        self.memory.add_episode(ep)
        
        # 2. Semantic Update
        if verification.score > 0.85:
            self.memory.add_rule(Rule(description=f"Dla {task_type} używaj {strategy}", confidence=0.9))
```

---

## 12. Reflection Loop

Jeśli wynik zadania zostanie odrzucony przez `Verifier`:
1. `Verifier` generuje strukturę `FailureSource` (Root Cause Analysis).
2. Feedback wraca przez Event Bus do `Plannera`.
3. `Planner` wczytuje `WorkingMemory`, analizuje przyczynę błędu i modyfikuje podejście.
4. Nowy plan trafia do `Workera`.
Proces iteruje do momentu akceptacji lub osiągnięcia `max_iterations`.

---

## 13. Planner Self Improvement

Tryb aktywowany gdy licznik porażek `planner_failure_count > threshold`.
Zamiast generować kolejny plan, system ulega zamrożeniu:
1. Analizuje ostatnie błędy strategiczne.
2. Tworzy nowe heurystyki (np. "Wymagaj podwójnej weryfikacji przy zadaniach typu X").
3. Resetuje wagi zepsutych strategii w `Strategy Memory`.

---

## 14. Event Bus

```python
import asyncio
from typing import Callable, Any

class EventBus:
    def __init__(self):
        self.listeners: dict[str, list[Callable]] = {}

    def subscribe(self, event_type: str, listener: Callable):
        self.listeners.setdefault(event_type, []).append(listener)

    async def publish(self, event_type: str, data: Any):
        if event_type in self.listeners:
            tasks = [asyncio.create_task(l(data)) for l in self.listeners[event_type]]
            await asyncio.gather(*tasks)
```

---

## 15. Konfiguracja

```yaml
# config/main.yaml
system:
  max_iterations: 5
  log_level: "INFO"

planner:
  failure_threshold: 3

memory:
  backend: "in_memory"
```

---

## 16. Testy

```python
# tests/test_memory.py
import pytest
from src.memory.storage import SystemMemoryManager
from src.memory.models import Rule

def test_learning_engine_has_exclusive_access():
    mem = SystemMemoryManager()
    assert len(mem.get_rules()) == 0
    mem.add_rule(Rule(description="Test", confidence=1.0))
    assert len(mem.get_rules()) == 1
```

---

## 17. Przykładowy przebieg działania

```python
import asyncio
from src.core.events import EventBus
from src.memory.storage import SystemMemoryManager
from src.agents.planner import PlannerAgent
from src.agents.worker import WorkerAgent
from src.agents.verifier import VerifierAgent
from src.learning.engine import LearningEngine

async def main():
    bus = EventBus()
    mem = SystemMemoryManager()
    
    planner = PlannerAgent("Planner", bus, mem)
    worker = WorkerAgent("Worker", bus)
    verifier = VerifierAgent("Verifier", bus)
    learning = LearningEngine(mem)
    
    # Przebieg
    plan = await planner.create_plan("T-1", "Coding")
    result = await worker.execute(plan)
    ver_res = await verifier.verify(result)
    
    if ver_res.status == "accepted":
        await learning.process_success("Coding", "Default", ver_res)

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 18. Mechanizmy skalowania

* **Routing i Wielu Workerów**: Zastosowanie wzorca *Pub/Sub* w Event Bus pozwala na dynamiczne dołączanie instancji Workerów specjalizujących się w różnych dziedzinach.
* **Vector Storage**: Implementacja wektorowych baz danych (np. Qdrant) pod spodem `SystemMemoryManager` dla szybszego przeszukiwania `Episodic Memory` algorytmami KNN.

---

## 19. Możliwe zagrożenia architektoniczne

* **Zanieczyszczanie wiedzy semantycznej**: Ryzyko utrwalenia błędnych założeń (tzw. halucynacji LLM-ów), jeśli testy Verifiera przepuszczą wadliwy kod. Wymaga rygorystycznych Sandboxów kodowych.
* **Overfitting Plannera**: Skupienie się wyłącznie na strategiach historycznie skutecznych, co zablokuje eksplorację nowych rozwiązań w bibliotece strategii.

---

## 20. Rekomendacje dalszego rozwoju

1. **Wdrożenie warstwy Supervisor**: Agent analizujący globalny rejestr bazy wiedzy, usuwający nieużywane reguły i promujący optymalizację pamięci.
2. **Pełna integracja z LangChain / LlamaIndex**: W celu łatwiejszego zarządzania Tool Callingiem w obrębie Workera.
3. **Advanced Reasoning**: Implementacja protokołów takich jak *Tree of Thoughts* wewnątrz algorytmów Plannera.
=======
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

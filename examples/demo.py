"""Przykładowy przebieg działania systemu wieloagentowego.

Uruchom:

    python examples/demo.py

Demonstracja pokazuje:
1. Pełną pętlę: Task -> Planner -> Worker -> Verifier -> Learning.
2. Reflection Loop przy odrzuceniu (obniżony próg akceptacji).
3. Samodoskonalenie: drugie podobne zadanie korzysta z pamięci.
4. Stan pamięci po zadaniach (epizody, reguły, ranking strategii).
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from mas.api import MultiAgentSystem, SystemConfig
from mas.domain import Task


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )


def banner(text: str) -> None:
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


async def main() -> None:
    configure_logging()

    # Pamięć trwała — w katalogu projektu, nie w temp.
    project_root = Path(__file__).resolve().parent.parent
    storage_dir = project_root / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    cfg = SystemConfig(memory_base_dir=str(storage_dir))
    cfg.max_iterations = 3
    cfg.acceptance_score = 0.5  # obniżone, by deterministyczny LLM przechodził
    cfg.rule_promotion_count = 2
    system = MultiAgentSystem(cfg)

    banner("ZADANIE 1: proste obliczenie (oczekiwany sukces od razu)")
    t1 = Task(description="Oblicz: 2*(3+4)")
    o1 = await system.run(t1)
    print(o1.summary())
    print(f"  wynik: {o1.final_result}")

    banner("ZADANIE 2: podobne obliczenie (system korzysta z pamięci)")
    t2 = Task(description="Oblicz: 5+5")
    o2 = await system.run(t2)
    print(o2.summary())
    print(f"  wynik: {o2.final_result}")

    banner("ZADANIE 3: wymuszenie Reflection Loop (bardzo wysoki próg)")
    hard_cfg = SystemConfig(memory_base_dir=str(system.memory.base_dir))
    hard_cfg.acceptance_score = 0.999  # wszystko zostanie odrzucone
    hard_cfg.max_iterations = 3
    hard_system = MultiAgentSystem(hard_cfg, memory=system.memory)  # współdzielona pamięć
    t3 = Task(description="Zadanie złożone wymagające dekompozycji")
    o3 = await hard_system.run(t3)
    print(o3.summary())
    print(f"  spróbowane strategie: {o3.plan_history}")

    banner("STAN PAMIĘCI PO WSZYSTKICH ZADANIACH")
    stats = system.memory.stats()
    print(f"  Episodic Memory : {stats['episodic']} epizodów")
    print(f"  Semantic Memory : {stats['semantic']} reguł")
    print(f"  Strategy Memory : {stats['strategy']} strategii")
    print(f"  Failure Memory  : {stats['failure']} wzorców błędów")

    print("\n  Ranking strategii (skuteczność historyczna):")
    for s in system.memory.strategy_ranking():
        print(
            f"    - {s.strategy_name:<25} użyć={s.total_uses} "
            f"sukces={s.success_count} avg_score={s.average_score:.2f}"
        )

    banner("HISTORIA ZDARZEŃ (ostatnie 15)")
    for e in system.event_bus.history()[-15:]:
        print(f"  {e.timestamp:%H:%M:%S} | {e.type_name():<35} task={e.task_id}")

    print(f"\n  Pamięć zapisana w: {storage_dir}")


if __name__ == "__main__":
    asyncio.run(main())

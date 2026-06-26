r"""Demo: generowanie kodu Java przez prawdziwy LLM.

Rozwiązywane zadanie programistyczne:
    "Napisz klasę IntStack w Javie — stos liczb całkowitych."

Wymagania (Verifier sprawdzi, czy każde występuje w wyniku):
    - klasa IntStack
    - metoda push(int)
    - metoda pop()
    - metoda peek()
    - metoda isEmpty()

Użycie:

    # 1. Zdobądź darmowy klucz API z https://console.groq.com
    # 2. Ustaw zmienną środowiskową:
    set MAS_LLM_API_KEY=gsk_twoj_klucz...

    # 3. Uruchom:
    python examples\demo_llm.py

    # (opcjonalnie) inny model:
    set MAS_LLM_MODEL=llama-3.3-70b-versatile
"""
from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from mas.api import MultiAgentSystem, SystemConfig
from mas.domain import Task
from mas.llm import OpenAILikeClient, OpenAILikeConfig

<<<<<<< HEAD
# UWAGA: nie umieszczaj klucza API w pliku. Pobieraj go ze zmiennej
# środowiskowej MAS_LLM_API_KEY (patrz .gitignore i docstring tego pliku).
=======
# Domyślny klucz API (Groq free tier). Można nadpisać zmienną środowiskową
# MAS_LLM_API_KEY. UWAGA: nie commituj tego pliku z prawdziwym kluczem do repo.
_DEFAULT_API_KEY = "gsk_...."
>>>>>>> 92d92a0 (Twój opis zmian)


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )


def banner(text: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {text}")
    print("=" * 72)


def build_java_task() -> Task:
    """Zadanie programistyczne z jawnymi wymaganiami dla Verifiera."""
    return Task(
        description=(
            "Napisz klasę IntStack w Javie — stos liczb całkowitych oparty o tablicę. "
            "Klasa ma zawierać metody push(int), pop(), peek() oraz isEmpty(). "
            "Zwróć kompletny, skompilowany kod klasy."
        ),
        requirements=[
            "IntStack",
            "push",
            "pop",
            "peek",
            "isEmpty",
        ],
        constraints=[
            "kod musi być w języku Java",
            "brak zewnętrznych bibliotek",
        ],
        context={"language": "java", "kind": "code_generation"},
    )


async def run_with_real_llm() -> None:
    """Uruchamia system z prawdziwym LLM przez Groq/Ollama/etc."""
    configure_logging()

    # Konfiguracja systemu z realnym LLM.
    storage_dir = Path(__file__).resolve().parent.parent / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    cfg = SystemConfig(memory_base_dir=str(storage_dir))
    cfg.max_iterations = 2
    cfg.acceptance_score = 0.6  # niższy próg, bo code-gen rzadko ma 0.92
    cfg.rule_promotion_count = 2

<<<<<<< HEAD
    # Klucz API wymagany — pobierany wyłącznie ze zmiennej środowiskowej.
    api_key = os.getenv("MAS_LLM_API_KEY")
    if not api_key:
        banner("BRAK KLUCZA API")
        print("Ustaw zmienną środowiskową przed uruchomieniem:\n")
        print("    set MAS_LLM_API_KEY=gsk_twoj_klucz_groq\n")
        print("Klucz (darmowy): https://console.groq.com  ->  API Keys")
        return
=======
    # Klucz: zmienna środowiskowa ma pierwszeństwo, potem domyślny.
    api_key = os.getenv("MAS_LLM_API_KEY", _DEFAULT_API_KEY)
>>>>>>> 92d92a0 (Twój opis zmian)
    llm_config = OpenAILikeConfig(
        base_url=os.getenv("MAS_LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        api_key=api_key,
        model=os.getenv("MAS_LLM_MODEL", "llama-3.1-8b-instant"),
    )
    banner(f"Konfiguracja LLM: {llm_config.base_url}")
    print(f"  model  : {llm_config.model}")
    print(f"  serwer : {llm_config.base_url}")
    print(f"  klucz  : {llm_config.api_key[:8]}...{llm_config.api_key[-4:]}")

    llm = OpenAILikeClient(llm_config)
    system = MultiAgentSystem(cfg, llm=llm)

    try:
        task = build_java_task()
        banner("ZADANIE: Generowanie kodu Java (IntStack)")
        print(f"  Opis       : {task.description[:80]}...")
        print(f"  Wymagania  : {task.requirements}")
        print(f"  Ograniczenia: {task.constraints}")

        outcome = await system.run(task)

        banner("WYNIK")
        print(outcome.summary())
        print(f"  iteracje         : {outcome.iterations}")
        print(f"  spróbowane strategie: {outcome.plan_history}")
        print(f"  lekcja           : {outcome.lesson}")

        banner("WYGENEROWANY KOD")
        result = outcome.final_result
        # Wynik może być zagnieżdżony (Worker zwraca dict z 'value').
        code = _extract_code(result)
        print(code)

        banner("STAN PAMIĘCI")
        stats = system.memory.stats()
        print(f"  Episodic: {stats['episodic']} | Semantic: {stats['semantic']} | "
              f"Strategy: {stats['strategy']} | Failure: {stats['failure']}")
        print(f"  Pamięć: {storage_dir}")
    finally:
        await llm.close()


def _extract_code(result) -> str:
    """Wyciąga tekst kodu z wyniku Workera (może być dict/string)."""
    if result is None:
        return "(brak wyniku)"
    # Worker może zwracać {"value": {...}, ...}
    if isinstance(result, dict):
        if "value" in result:
            return _extract_code(result["value"])
        if "result" in result:
            return _extract_code(result["result"])
        return str(result)
    return str(result)


if __name__ == "__main__":
    asyncio.run(run_with_real_llm())

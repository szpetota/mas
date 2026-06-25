"""Worker — realizuje plan otrzymany od Plannera.

Odpowiedzialności (zgodnie ze specyfikacją):
- wykonanie zadania (krok po kroku),
- korzystanie z narzędzi (Tool Calling / ReAct),
- generowanie rezultatów,
- raportowanie przebiegu (ExecutionTrace).

WORKER MEMORY BEHAVIOUR:
- Odczyt: plan, podobne wykonania z Episodic Memory, reguły z Semantic Memory.
  NIE analizuje pełnej historii systemu — działa lokalnie.
- Zapis: WYŁĄCZNIE ślad wykonania (ExecutionTrace). NIE zapisuje wiedzy trwałej.

Zwraca `WorkerResult(result, execution_log, reasoning, tools_used, execution_time)`.
"""
from __future__ import annotations

import time
from typing import Any

from mas.agents.base import Agent, AgentContext
from mas.domain.enums import AgentRole
from mas.domain.execution import ExecutionTrace, WorkerResult
from mas.domain.task import Plan, Task
from mas.events.domain_events import WorkerCompleted, WorkerFailed, WorkerStarted
from mas.tools.base import ToolRegistry


class Worker(Agent):
    """Agent wykonawczy. Implementuje ReAct + Tool Calling."""

    role = AgentRole.WORKER

    def __init__(self, ctx: AgentContext, tools: ToolRegistry | None = None) -> None:
        super().__init__(ctx)
        self.tools = tools or ToolRegistry.default()

    async def execute(self, task: Task, plan: Plan) -> WorkerResult:
        """Wykonuje plan krok po kroku, agregując wyniki pośrednie."""
        start = time.perf_counter()
        self.logger.info("Worker start: plan=%s strategia=%s", plan.id, plan.strategy_name)
        await self._publish(WorkerStarted(task_id=task.id, plan_id=plan.id))

        log: list[str] = []
        reasoning_parts: list[str] = []
        tools_used: set[str] = set()
        intermediate: list[Any] = []

        # Lokalny odczyt pamięci (Worker działa lokalnie).
        similar = self.ctx.memory.search_episodic(task.description, top_k=2)
        if similar:
            log.append(f"Wczytano {len(similar)} podobnych epizodów jako kontekst.")

        try:
            for step in plan.ordered_steps():
                self.logger.debug("Krok %d: %s", step.order, step.description)
                step_result, used = await self._execute_step(task, plan, step, intermediate)
                intermediate.append(step_result)
                tools_used.update(used)
                log.append(f"Krok {step.order} ({step.id}): zakończony.")
                reasoning_parts.append(step_result.get("reasoning", "") if isinstance(step_result, dict) else "")

            final = intermediate[-1] if intermediate else None
            elapsed = time.perf_counter() - start
            result = WorkerResult(
                result=final,
                execution_log=log,
                reasoning=" | ".join(r for r in reasoning_parts if r),
                tools_used=sorted(tools_used),
                execution_time=elapsed,
            )

            # Zapis śladu wykonania (NIE wiedza trwała — tylko metadane).
            await self.ctx.memory.record_execution_trace(
                ExecutionTrace(
                    task_id=task.id,
                    plan_id=plan.id,
                    actions=[s.description for s in plan.ordered_steps()],
                    tools_used=sorted(tools_used),
                    execution_time=elapsed,
                    observations=log,
                )
            )
            await self._publish(
                WorkerCompleted(
                    task_id=task.id,
                    result_preview=str(final)[:120],
                    tools_used=sorted(tools_used),
                    execution_time=elapsed,
                )
            )
            return result

        except Exception as exc:  # noqa: BLE001
            elapsed = time.perf_counter() - start
            self.logger.exception("Worker nie powiódł się: %s", exc)
            await self._publish(WorkerFailed(task_id=task.id, error=str(exc)))
            return WorkerResult(
                result=None,
                execution_log=log + [f"BŁĄD: {exc}"],
                reasoning=f"Awaria wykonania: {exc}",
                tools_used=sorted(tools_used),
                execution_time=elapsed,
            )

    # ------------------------------------------------------------------
    # WYKONANIE POJEDYNCZEGO KROKU (ReAct: Reason + Act + Observe)
    # ------------------------------------------------------------------

    async def _execute_step(
        self, task: Task, plan: Plan, step: Any, intermediate: list[Any]
    ) -> tuple[dict[str, Any], list[str]]:
        """Wykonuje krok: planuje akcję (LLM), wywołuje narzędzia, obserwuje."""
        used: list[str] = []

        # 1) REASON — zapytaj LLM, co zrobić w tym kroku.
        prompt = self._build_step_prompt(task, plan, step, intermediate)
        llm_resp = await self.ctx.llm.complete(prompt, system=self._system_prompt())

        # 2) ACT — czy w opisie kroku / odpowiedzi LLM widać potrzebę narzędzia?
        action_result = await self._maybe_call_tool(step, llm_resp, used)

        # 3) OBSERVE — połącz odpowiedź LLM z wynikiem narzędzia.
        reasoning = llm_resp.text
        value: Any = llm_resp.extract_json() if self._looks_like_json(llm_resp.text) else llm_resp.text
        if action_result is not None:
            value = action_result

        return {"value": value, "reasoning": reasoning, "tools": list(used)}, used

    def _build_step_prompt(
        self, task: Task, plan: Plan, step: Any, intermediate: list[Any]
    ) -> str:
        prev = ""
        if intermediate:
            last = intermediate[-1]
            prev = f"Wynik poprzedniego kroku: {str(last.get('value'))[:200]}"
        return (
            f"Zadanie: {task.description}\n"
            f"Strategia: {plan.strategy_name}\n"
            f"Krok {step.order}: {step.description}\n"
            f"{prev}\n"
            f"Wykonaj ten krok i zwróć wynik (JSON z polem 'result')."
        )

    def _system_prompt(self) -> str:
        return (
            "Jesteś Workeraem w systemie wieloagentowym. Wykonujesz dokładnie jeden krok planu. "
            "Zwracaj zwięzłe, ustrukturyzowane odpowiedzi."
        )

    async def _maybe_call_tool(self, step: Any, llm_resp: Any, used: list[str]) -> Any:
        """Jeśli krok sugeruje narzędzie lub odpowiedź wymaga obliczeń — wywołaj je."""
        # 1) Tool hints z planu.
        for hint in getattr(step, "tool_hints", []) or []:
            tool = self.tools.get(hint)
            if tool is None:
                continue
            # Wyciągnij argument z opisu kroku (uproszczone).
            arg = self._extract_tool_arg(step.description)
            if arg is not None:
                res = await tool.run(**arg)
                used.append(tool.name)
                if res.ok:
                    return res.value
        return None

    def _extract_tool_arg(self, text: str) -> dict[str, str] | None:
        """Heurystyka: szuka wyrażenia liczbowego lub cytatu dla narzędzia."""
        import re

        # Liczby i operatory → calculator / code_execution.
        m = re.search(r"[\d\(\)][\d\+\-\*/\(\)\.\s]+[\d\)\)]", text)
        if m and any(c in m.group(0) for c in "+-*/"):
            expr = m.group(0).strip()
            return {"expression": expr} if "calc" in text.lower() else {"code": expr}
        # Cudzysłowy → filesystem / web_search.
        m = re.search(r'[\"\']([\w\.\-/]+)[\"\']', text)
        if m:
            return {"path": m.group(1)}
        return None

    @staticmethod
    def _looks_like_json(text: str) -> bool:
        t = text.strip()
        return (t.startswith("{") and t.endswith("}")) or (t.startswith("[") and t.endswith("]"))


__all__ = ["Worker"]

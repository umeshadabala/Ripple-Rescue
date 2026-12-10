"""Base agent interface and structured telemetry helper."""

import time
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, List, Tuple

from backend.app.models.domain import AgentExecutionReport, AgentStatus, AgentTimelineEvent


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def execute_agent_step(
    agent_id: str,
    agent_name: str,
    stage_code: str,
    responsibility: str,
    inputs_summary: Dict[str, Any],
    coro: Coroutine[Any, Any, Tuple[Dict[str, Any], float, str, str, List[str], Any]],
) -> Tuple[AgentExecutionReport, AgentTimelineEvent, Any]:
    """Run an agent computation coroutine and capture timing, status, and explanation."""
    started_at = utc_now_iso()
    t0 = time.perf_counter()
    try:
        outputs_summary, confidence, source, explanation, warnings, payload = await coro
        status = AgentStatus.DEGRADED if warnings else AgentStatus.COMPLETED
    except Exception as exc:
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        completed_at = utc_now_iso()
        err_msg = f"{type(exc).__name__}: {exc}"
        report = AgentExecutionReport(
            agent_id=agent_id,
            agent_name=agent_name,
            stage_code=stage_code,
            responsibility=responsibility,
            status=AgentStatus.FAILED,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            inputs_summary=inputs_summary,
            outputs_summary={"error": err_msg},
            confidence=0.0,
            source="internal-error",
            explanation=f"Agent execution failed safely: {err_msg}",
            warnings=[err_msg],
        )
        event = AgentTimelineEvent(
            event_id=f"EVT-{stage_code}-{int(time.time() * 1000)}",
            timestamp=completed_at,
            stage=stage_code,
            agent_id=agent_id,
            agent_name=agent_name,
            status=AgentStatus.FAILED,
            duration_ms=duration_ms,
            summary=f"Failed safely: {err_msg}",
        )
        return report, event, None

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    completed_at = utc_now_iso()
    report = AgentExecutionReport(
        agent_id=agent_id,
        agent_name=agent_name,
        stage_code=stage_code,
        responsibility=responsibility,
        status=status,
        started_at=started_at,
        completed_at=completed_at,
        duration_ms=duration_ms,
        inputs_summary=inputs_summary,
        outputs_summary=outputs_summary,
        confidence=confidence,
        source=source,
        explanation=explanation,
        warnings=warnings,
    )
    event = AgentTimelineEvent(
        event_id=f"EVT-{stage_code}-{int(time.time() * 1000)}",
        timestamp=completed_at,
        stage=stage_code,
        agent_id=agent_id,
        agent_name=agent_name,
        status=status,
        duration_ms=duration_ms,
        summary=explanation,
    )
    return report, event, payload

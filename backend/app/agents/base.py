"""Base agent execution helper with retry support, telemetry, and real-time event broadcasting."""

import time
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple

from backend.app.models.domain import AgentExecutionReport, AgentStatus, AgentTimelineEvent
from backend.app.services.event_bus import EventBus


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


AgentStepPayload = Tuple[
    Dict[str, Any],  # outputs_summary
    float,  # confidence
    str,  # source
    str,  # explanation
    List[str],  # warnings
    List[str],  # data_sources_used
    Any,  # typed result payload
]


async def execute_agent_step(
    agent_id: str,
    agent_name: str,
    stage_code: str,
    responsibility: str,
    inputs_summary: Dict[str, Any],
    coro_factory: Callable[[], Coroutine[Any, Any, AgentStepPayload]],
    event_bus: Optional[EventBus] = None,
    max_retries: int = 0,
) -> Tuple[AgentExecutionReport, AgentTimelineEvent, Any]:
    """Execute an agent coroutine with bounded retries, timing, and event publishing."""
    started_at = utc_now_iso()
    t0 = time.perf_counter()
    if event_bus is not None:
        await event_bus.publish(
            "agent.progress",
            {
                "agent_id": agent_id,
                "agent_name": agent_name,
                "stage_code": stage_code,
                "status": AgentStatus.RUNNING.value,
            },
        )

    attempts = 0
    last_exc: Optional[Exception] = None
    while attempts <= max_retries:
        attempts += 1
        try:
            (
                outputs_summary,
                confidence,
                source,
                explanation,
                warnings,
                data_sources,
                payload,
            ) = await coro_factory()
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            completed_at = utc_now_iso()
            status = AgentStatus.DEGRADED if warnings else AgentStatus.COMPLETED

            report = AgentExecutionReport(
                agent_id=agent_id,
                agent_name=agent_name,
                stage_code=stage_code,
                responsibility=responsibility,
                status=status,
                last_execution_time=completed_at,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                attempts=attempts,
                inputs_summary=inputs_summary,
                outputs_summary=outputs_summary,
                errors=[],
                warnings=warnings,
                data_sources_used=data_sources,
                confidence=confidence,
                source=source,
                explanation=explanation,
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
            if event_bus is not None:
                await event_bus.publish(
                    "agent.progress",
                    {
                        "agent_id": agent_id,
                        "agent_name": agent_name,
                        "stage_code": stage_code,
                        "status": status.value,
                        "duration_ms": duration_ms,
                        "explanation": explanation,
                    },
                )
            return report, event, payload
        except Exception as exc:
            last_exc = exc

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    completed_at = utc_now_iso()
    err_msg = f"{type(last_exc).__name__}: {last_exc}" if last_exc else "Unknown failure"
    report = AgentExecutionReport(
        agent_id=agent_id,
        agent_name=agent_name,
        stage_code=stage_code,
        responsibility=responsibility,
        status=AgentStatus.FAILED,
        last_execution_time=completed_at,
        started_at=started_at,
        completed_at=completed_at,
        duration_ms=duration_ms,
        attempts=attempts,
        inputs_summary=inputs_summary,
        outputs_summary={"error": err_msg},
        errors=[err_msg],
        warnings=[err_msg],
        data_sources_used=["internal-error"],
        confidence=0.0,
        source="internal-error",
        explanation=f"Agent execution failed after {attempts} attempt(s): {err_msg}",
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
    if event_bus is not None:
        await event_bus.publish(
            "agent.progress",
            {
                "agent_id": agent_id,
                "agent_name": agent_name,
                "stage_code": stage_code,
                "status": AgentStatus.FAILED.value,
                "duration_ms": duration_ms,
                "error": err_msg,
            },
        )
    return report, event, None

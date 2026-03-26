"""API for visual scenarios and execution history.

Stores and retrieves scenario runs with their step-by-step execution,
enabling the visual graph view and history of runs.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ScenarioRun, ScenarioStep, ApiEndpoint, ActionConfirmation
from app.db.session import get_db
from app.services.orchestration import OrchestrationService

logger = logging.getLogger(__name__)
router = APIRouter()


class ScenarioCreateRequest(BaseModel):
    query: str = Field(..., min_length=1)
    swagger_source_ids: list[int] | None = None


class ScenarioSaveRequest(BaseModel):
    """Save an already-executed scenario with its steps and result."""
    query: str = Field(..., min_length=1)
    steps: list[dict[str, Any]] = Field(default_factory=list)
    result: dict[str, Any] | None = None
    reasoning: str | None = None


class ScenarioResponse(BaseModel):
    id: int
    correlation_id: str
    query: str
    status: str
    graph_nodes: list[dict[str, Any]] | None
    graph_edges: list[dict[str, Any]] | None
    summary: dict[str, Any] | None
    created_at: str
    finished_at: str | None

    model_config = {"from_attributes": True}


class StepResponse(BaseModel):
    id: int
    step_number: int
    action: str
    description: str
    status: str
    endpoint_id: int | None
    endpoint_method: str | None
    endpoint_path: str | None
    request_payload: dict[str, Any] | None
    response_data: dict[str, Any] | None
    reasoning: str | None
    alternatives: list[dict[str, Any]] | None
    started_at: str | None
    finished_at: str | None
    duration_ms: int | None
    error_message: str | None
    confirmation_status: str | None  # pending/approved/rejected if mutating

    model_config = {"from_attributes": True}


@router.post("/scenarios", response_model=ScenarioResponse, status_code=201)
async def create_scenario(
    request: ScenarioCreateRequest,
    db: AsyncSession = Depends(get_db),
) -> ScenarioResponse:
    """Start a new scenario execution.

    This creates the scenario record and initiates orchestration,
    storing the execution plan for visual display.
    """
    import uuid
    # Create scenario record
    scenario = ScenarioRun(
        correlation_id=str(uuid.uuid4())[:8],
        query=request.query,
        status="running",
        graph_nodes=[],
        graph_edges=[],
        summary={"total_steps": 0, "completed": 0},
    )
    db.add(scenario)
    await db.flush()

    # Run orchestration and capture result
    from datetime import datetime, timezone
    service = OrchestrationService(db)
    try:
        result = await service.execute(
            query=request.query,
            swagger_source_ids=request.swagger_source_ids,
        )

        # Build graph from result metadata
        steps_info = result.metadata.get("steps", []) if result.metadata else []
        nodes = []
        edges = []
        for i, s in enumerate(steps_info):
            node_id = f"step_{i+1}"
            nodes.append({"id": node_id, "action": s.get("action", "unknown"), "label": s.get("description", f"Step {i+1}")})
            if i > 0:
                edges.append({"id": f"edge_step_{i}_{node_id}", "source": f"step_{i}", "target": node_id})

        scenario.status = "completed" if result.metadata and result.metadata.get("status") != "error" else "error"
        scenario.graph_nodes = nodes or [{"id": "step_1", "action": "orchestrate", "label": request.query}]
        scenario.graph_edges = edges
        scenario.summary = {
            "total_steps": result.metadata.get("steps_total", len(nodes)) if result.metadata else len(nodes),
            "completed": result.metadata.get("steps_completed", len(nodes)) if result.metadata else len(nodes),
            "result_type": result.type,
        }
        scenario.finished_at = datetime.now(timezone.utc)
    except Exception as exc:
        logger.error("Scenario execution failed: %s", exc)
        scenario.status = "error"
        scenario.summary = {"error": str(exc)}
        scenario.finished_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(scenario)

    return ScenarioResponse(
        id=scenario.id,
        correlation_id=scenario.correlation_id,
        query=scenario.query,
        status=scenario.status,
        graph_nodes=scenario.graph_nodes,
        graph_edges=scenario.graph_edges,
        summary=scenario.summary,
        created_at=str(scenario.created_at),
        finished_at=str(scenario.finished_at) if scenario.finished_at else None,
    )


@router.post("/scenarios/save", response_model=ScenarioResponse, status_code=201)
async def save_scenario(
    request: ScenarioSaveRequest,
    db: AsyncSession = Depends(get_db),
) -> ScenarioResponse:
    """Save an already-executed scenario from the chat WebSocket flow.

    This stores the scenario with its steps for the Scenarios view,
    without re-executing the orchestration.
    """
    import uuid
    from datetime import datetime, timezone

    # Build graph nodes and edges from steps
    nodes = []
    edges = []
    completed = 0
    errored = 0
    for i, s in enumerate(request.steps):
        node_id = f"step_{i + 1}"
        status = s.get("status", "completed")
        if status == "completed":
            completed += 1
        elif status == "error":
            errored += 1
        nodes.append({
            "id": node_id,
            "type": s.get("action", "unknown"),
            "label": s.get("description", f"Step {i + 1}")[:80],
            "status": status,
            "step_number": i + 1,
        })
        if i > 0:
            edges.append({
                "id": f"edge_step_{i}_{node_id}",
                "from": f"step_{i}",
                "to": node_id,
                "type": "sequence",
            })

    result_type = ""
    if request.result:
        result_type = request.result.get("type", "")

    scenario = ScenarioRun(
        correlation_id=str(uuid.uuid4())[:8],
        query=request.query,
        status="completed" if errored == 0 else "error",
        graph_nodes=nodes,
        graph_edges=edges,
        summary={
            "total_steps": len(request.steps),
            "completed": completed,
            "result_type": result_type,
        },
        finished_at=datetime.now(timezone.utc),
    )
    db.add(scenario)
    await db.flush()

    # Save individual steps
    for i, s in enumerate(request.steps):
        step = ScenarioStep(
            scenario_id=scenario.id,
            step_number=i + 1,
            action=s.get("action", "unknown"),
            description=s.get("description", ""),
            status=s.get("status", "completed"),
            request_payload=s.get("parameters"),
            response_data=s.get("result"),
            reasoning=request.reasoning if i == 0 else None,
        )
        db.add(step)

    await db.commit()
    await db.refresh(scenario)

    return ScenarioResponse(
        id=scenario.id,
        correlation_id=scenario.correlation_id,
        query=scenario.query,
        status=scenario.status,
        graph_nodes=scenario.graph_nodes,
        graph_edges=scenario.graph_edges,
        summary=scenario.summary,
        created_at=str(scenario.created_at),
        finished_at=str(scenario.finished_at) if scenario.finished_at else None,
    )


@router.get("/scenarios", response_model=list[ScenarioResponse])
async def list_scenarios(
    status: str | None = Query(None, pattern="^(running|completed|error|cancelled)$"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[ScenarioResponse]:
    """List scenario execution history."""
    stmt = select(ScenarioRun).order_by(ScenarioRun.created_at.desc())
    if status:
        stmt = stmt.where(ScenarioRun.status == status)
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    scenarios = result.scalars().all()

    return [
        ScenarioResponse(
            id=s.id,
            correlation_id=s.correlation_id,
            query=s.query,
            status=s.status,
            graph_nodes=s.graph_nodes,
            graph_edges=s.graph_edges,
            summary=s.summary,
            created_at=str(s.created_at),
            finished_at=str(s.finished_at) if s.finished_at else None,
        )
        for s in scenarios
    ]


@router.get("/scenarios/{scenario_id}", response_model=ScenarioResponse)
async def get_scenario(
    scenario_id: int,
    db: AsyncSession = Depends(get_db),
) -> ScenarioResponse:
    """Get scenario details including graph structure."""
    scenario = await db.get(ScenarioRun, scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    return ScenarioResponse(
        id=scenario.id,
        correlation_id=scenario.correlation_id,
        query=scenario.query,
        status=scenario.status,
        graph_nodes=scenario.graph_nodes,
        graph_edges=scenario.graph_edges,
        summary=scenario.summary,
        created_at=str(scenario.created_at),
        finished_at=str(scenario.finished_at) if scenario.finished_at else None,
    )


@router.get("/scenarios/{scenario_id}/steps", response_model=list[StepResponse])
async def get_scenario_steps(
    scenario_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[StepResponse]:
    """Get detailed steps of a scenario with reasoning chain.

    This powers the UI block showing:
    - Which steps were chosen
    - Why they were chosen
    - Which alternatives were rejected
    """
    scenario = await db.get(ScenarioRun, scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    result = await db.execute(
        select(ScenarioStep)
        .where(ScenarioStep.scenario_id == scenario_id)
        .order_by(ScenarioStep.step_number)
    )
    steps = result.scalars().all()

    # Batch-load ApiEndpoints for all steps that have an endpoint_id
    endpoint_ids = [s.endpoint_id for s in steps if s.endpoint_id]
    endpoints_map: dict[int, ApiEndpoint] = {}
    if endpoint_ids:
        ep_result = await db.execute(
            select(ApiEndpoint).where(ApiEndpoint.id.in_(endpoint_ids))
        )
        endpoints_map = {ep.id: ep for ep in ep_result.scalars().all()}

    # Batch-load ActionConfirmations for steps that may need them
    confirmable_step_ids = [
        s.id for s in steps if s.action in ("api_call", "mutating_action")
    ]
    confirmations_map: dict[int, str] = {}
    if confirmable_step_ids:
        conf_result = await db.execute(
            select(ActionConfirmation).where(
                ActionConfirmation.scenario_step_id.in_(confirmable_step_ids)
            )
        )
        confirmations_map = {
            c.scenario_step_id: c.status
            for c in conf_result.scalars().all()
        }

    # Build responses from pre-loaded data
    responses = []
    for step in steps:
        endpoint_method = None
        endpoint_path = None
        if step.endpoint_id:
            endpoint = endpoints_map.get(step.endpoint_id)
            if endpoint:
                endpoint_method = endpoint.method
                endpoint_path = endpoint.path

        confirmation_status = confirmations_map.get(step.id)

        responses.append(StepResponse(
            id=step.id,
            step_number=step.step_number,
            action=step.action,
            description=step.description,
            status=step.status,
            endpoint_id=step.endpoint_id,
            endpoint_method=endpoint_method,
            endpoint_path=endpoint_path,
            request_payload=step.request_payload,
            response_data=step.response_data,
            reasoning=step.reasoning,
            alternatives=step.alternatives,
            started_at=str(step.started_at) if step.started_at else None,
            finished_at=str(step.finished_at) if step.finished_at else None,
            duration_ms=step.duration_ms,
            error_message=step.error_message,
            confirmation_status=confirmation_status,
        ))

    return responses


@router.post("/scenarios/{scenario_id}/cancel")
async def cancel_scenario(
    scenario_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Cancel a running scenario."""
    scenario = await db.get(ScenarioRun, scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")
    if scenario.status not in ("running", "pending"):
        raise HTTPException(status_code=409, detail=f"Cannot cancel {scenario.status} scenario")

    scenario.status = "cancelled"
    # Mark pending steps as skipped
    for step in scenario.steps:
        if step.status in ("pending", "running"):
            step.status = "skipped"

    return {"message": "Scenario cancelled", "id": scenario_id}


@router.get("/scenarios/{scenario_id}/graph")
async def get_scenario_graph(
    scenario_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get the visual graph representation of a scenario.

    Returns nodes and edges formatted for graph visualization libraries.
    """
    scenario = await db.get(ScenarioRun, scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    # Build graph from stored nodes/edges or generate from steps
    nodes = scenario.graph_nodes or []
    edges = scenario.graph_edges or []

    # If no stored graph, generate from steps
    if not nodes and scenario.steps:
        nodes = []
        edges = []
        prev_node_id = None

        for step in scenario.steps:
            node_id = f"step_{step.id}"
            node = {
                "id": node_id,
                "type": step.action,  # api_call, transform, decision
                "label": step.description[:50],
                "status": step.status,
                "step_number": step.step_number,
            }
            if step.endpoint_id:
                endpoint = await db.get(ApiEndpoint, step.endpoint_id)
                if endpoint:
                    node["endpoint"] = f"{endpoint.method} {endpoint.path}"
                    node["api_source"] = endpoint.swagger_source.name if endpoint.swagger_source else None

            nodes.append(node)

            if prev_node_id:
                edges.append({
                    "id": f"edge_{prev_node_id}_{node_id}",
                    "source": prev_node_id,
                    "target": node_id,
                    "label": "sequence",
                })
            prev_node_id = node_id

    return {
        "nodes": nodes,
        "edges": edges,
        "layout": "dagre",  # Suggested layout algorithm
        "direction": "TB",  # Top to bottom
    }


@router.post("/scenarios/{scenario_id}/confirm/{step_id}")
async def confirm_scenario_step(
    scenario_id: int,
    step_id: int,
    resolver: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Confirm a mutating step in a scenario.

    Triggers execution of the confirmed step and continues the scenario.
    """
    scenario = await db.get(ScenarioRun, scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    step = await db.get(ScenarioStep, step_id)
    if not step or step.scenario_id != scenario_id:
        raise HTTPException(status_code=404, detail="Step not found")

    # Find the confirmation record
    result = await db.execute(
        select(ActionConfirmation).where(
            ActionConfirmation.scenario_step_id == step_id
        )
    )
    confirmation = result.scalar_one_or_none()

    if not confirmation:
        raise HTTPException(status_code=404, detail="No confirmation required for this step")

    if confirmation.status != "pending":
        raise HTTPException(status_code=409, detail=f"Step already {confirmation.status}")

    # Update confirmation
    from datetime import datetime, timezone
    confirmation.status = "approved"
    confirmation.resolved_at = datetime.now(timezone.utc)
    confirmation.resolved_by = resolver

    # Resume scenario execution
    service = OrchestrationService(db)
    await service.execute(query=scenario.query)

    return {"message": "Step confirmed and scenario resumed", "step_id": step_id}

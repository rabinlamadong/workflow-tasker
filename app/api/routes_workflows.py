from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from app.api import deps
from app.schemas.workflows import (
    CreateWorkflowRequest,
    CreateWorkflowResponse,
    TriggerWorkflowRequest,
    WorkflowExecutionResponse,
    WorkflowResultsResponse,
)
from app.services.workflow_service import WorkflowService
from app.services.orchestrator_service import OrchestratorService


router = APIRouter()


@router.post("/workflow", response_model=CreateWorkflowResponse)
def create_workflow(
    payload: CreateWorkflowRequest,
    svc: WorkflowService = Depends(deps.get_workflow_service),
) -> CreateWorkflowResponse:
    try:
        execution_id = svc.create_workflow_and_execution(payload)
        return CreateWorkflowResponse(execution_id=str(execution_id))
    except ValueError as e:  # validation errors from domain layer
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/workflow/trigger/{execution_id}")
def trigger_workflow(
    execution_id: str,
    body: Optional[TriggerWorkflowRequest] = None,
    orchestrator: OrchestratorService = Depends(deps.get_orchestrator_service),
) -> JSONResponse:
    params: Dict[str, Dict[str, Any]] = body.node_params if body else {}
    orchestrator.start_workflow(execution_id, node_params=params)
    return JSONResponse({"status": "triggered", "execution_id": execution_id})


@router.get("/workflows/{execution_id}", response_model=WorkflowExecutionResponse)
def get_workflow_status(
    execution_id: str,
    svc: WorkflowService = Depends(deps.get_workflow_service),
) -> WorkflowExecutionResponse:
    data = svc.get_execution_status(execution_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return data


@router.get("/workflows/{execution_id}/results", response_model=WorkflowResultsResponse)
def get_workflow_results(
    execution_id: str,
    svc: WorkflowService = Depends(deps.get_workflow_service),
) -> WorkflowResultsResponse:
    results = svc.get_execution_results(execution_id)
    if results is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return results

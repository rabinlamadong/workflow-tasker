from __future__ import annotations

from typing import Any, Dict, Optional

from app.domain.workflows import build_graph, compute_remaining_dependencies
from app.infrastructure.db.repositories import Repositories
from app.schemas.common import ExecStatus
from app.schemas.workflows import (
    CreateWorkflowRequest,
    WorkflowExecutionResponse,
    WorkflowResultsResponse,
)


class WorkflowService:
    def __init__(self, repos: Repositories) -> None:
        self.repos = repos

    def create_workflow_and_execution(self, payload: CreateWorkflowRequest) -> str:
        # Validate DAG and build graph
        graph = build_graph(payload.dag)
        remaining = compute_remaining_dependencies(graph)

        # Persist definition and node definitions
        def_id = self.repos.create_workflow_definition(
            name=payload.name,
            raw_dag=payload.model_dump()["dag"],
            nodes=[n.model_dump() for n in payload.dag.nodes],
        )

        # Create execution and node executions
        exe_id = self.repos.create_execution(def_id, remaining)
        return exe_id

    def get_execution_status(self, execution_id: str) -> Optional[WorkflowExecutionResponse]:
        exe = self.repos.get_execution(execution_id)
        if exe is None:
            return None
        return WorkflowExecutionResponse(
            id=exe.id,
            workflow_definition_id=exe.workflow_definition_id,
            status=exe.status,
        )

    def get_execution_results(self, execution_id: str) -> Optional[WorkflowResultsResponse]:
        exe = self.repos.get_execution(execution_id)
        if exe is None:
            return None
        # Return aggregated results for all nodes (status, output, error)
        results = self.repos.get_all_node_results(execution_id)
        return WorkflowResultsResponse(id=exe.id, results=results)

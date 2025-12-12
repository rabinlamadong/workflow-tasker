from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from .common import ExecStatus


AllowedHandler = Literal["input", "call_external_service", "output", "llm"]


class NodeSchema(BaseModel):
    id: str
    handler: AllowedHandler
    dependencies: List[str] = Field(default_factory=list)
    config: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def v_id(cls, v: str) -> str:
        if not v:
            raise ValueError("node id required")
        return v


class DAGSchema(BaseModel):
    nodes: List[NodeSchema]


class CreateWorkflowRequest(BaseModel):
    name: str
    dag: DAGSchema


class CreateWorkflowResponse(BaseModel):
    execution_id: str


class TriggerWorkflowRequest(BaseModel):
    node_params: Dict[str, Dict[str, Any]] = Field(default_factory=dict)


class WorkflowExecutionResponse(BaseModel):
    id: str
    workflow_definition_id: str
    status: ExecStatus


class WorkflowResultsResponse(BaseModel):
    id: str
    results: Dict[str, Any]

from __future__ import annotations

import uuid
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import and_, func, select, update
from sqlalchemy.orm import Session

from app.schemas.common import ExecStatus
from .models import NodeDefinition, NodeExecution, WorkflowDefinition, WorkflowExecution


class Repositories:
    def __init__(self, db: Session) -> None:
        self.db = db

    # Definitions
    def create_workflow_definition(self, name: str, raw_dag: Dict[str, Any], nodes: List[Dict[str, Any]]) -> str:
        def_id = str(uuid.uuid4())
        wf = WorkflowDefinition(id=def_id, name=name, raw_dag_json=raw_dag)
        self.db.add(wf)
        self.db.flush()
        for n in nodes:
            nd = NodeDefinition(
                workflow_definition_id=def_id,
                node_id=n["id"],
                handler=n["handler"],
                dependencies=n.get("dependencies", []),
                config=n.get("config", {}),
            )
            self.db.add(nd)
        self.db.commit()
        return def_id

    def get_definition(self, def_id: str) -> Optional[WorkflowDefinition]:
        return self.db.get(WorkflowDefinition, def_id)

    def list_node_definitions(self, def_id: str) -> List[NodeDefinition]:
        stmt = select(NodeDefinition).where(NodeDefinition.workflow_definition_id == def_id)
        return list(self.db.execute(stmt).scalars().all())

    # Executions
    def create_execution(self, def_id: str, remaining_map: Dict[str, int]) -> str:
        exe_id = str(uuid.uuid4())
        exe = WorkflowExecution(id=exe_id, workflow_definition_id=def_id, status=ExecStatus.PENDING)
        self.db.add(exe)
        self.db.flush()
        for node_id, rem in remaining_map.items():
            self.db.add(
                NodeExecution(
                    execution_id=exe_id,
                    node_id=node_id,
                    status=ExecStatus.PENDING,
                    remaining_dependencies=rem,
                )
            )
        self.db.commit()
        return exe_id

    def get_execution(self, exe_id: str) -> Optional[WorkflowExecution]:
        return self.db.get(WorkflowExecution, exe_id)

    def set_workflow_status(self, exe_id: str, status: ExecStatus) -> None:
        exe = self.get_execution(exe_id)
        if exe is None:
            return
        exe.status = status
        self.db.commit()

    def list_node_executions(self, exe_id: str) -> List[NodeExecution]:
        stmt = select(NodeExecution).where(NodeExecution.execution_id == exe_id)
        return list(self.db.execute(stmt).scalars().all())

    def get_node_execution(self, exe_id: str, node_id: str) -> Optional[NodeExecution]:
        stmt = select(NodeExecution).where(
            and_(NodeExecution.execution_id == exe_id, NodeExecution.node_id == node_id)
        )
        return self.db.execute(stmt).scalars().first()

    def atomic_update_node_status(
        self, exe_id: str, node_id: str, expected: ExecStatus, new_status: ExecStatus
    ) -> bool:
        stmt = (
            update(NodeExecution)
            .where(
                and_(
                    NodeExecution.execution_id == exe_id,
                    NodeExecution.node_id == node_id,
                    NodeExecution.status == expected,
                )
            )
            .values(status=new_status)
        )
        res = self.db.execute(stmt)
        self.db.commit()
        return res.rowcount and res.rowcount > 0  # type: ignore[no-any-return]

    def mark_node_completed(self, exe_id: str, node_id: str, output: Dict[str, Any]) -> bool:
        ne = self.get_node_execution(exe_id, node_id)
        if ne is None:
            return False
        if ne.status == ExecStatus.COMPLETED:
            return False
        ne.status = ExecStatus.COMPLETED
        ne.output = output
        self.db.commit()
        return True

    def mark_node_failed(self, exe_id: str, node_id: str, error: str) -> None:
        ne = self.get_node_execution(exe_id, node_id)
        if ne is None:
            return
        ne.status = ExecStatus.FAILED
        ne.error = error
        self.db.commit()

    def decrement_remaining_dependency(self, exe_id: str, node_id: str) -> int:
        ne = self.get_node_execution(exe_id, node_id)
        if ne is None:
            return -1
        if ne.remaining_dependencies > 0:
            ne.remaining_dependencies -= 1
        self.db.commit()
        return ne.remaining_dependencies

    def all_nodes_completed(self, exe_id: str) -> bool:
        stmt = select(func.count()).select_from(NodeExecution).where(
            and_(NodeExecution.execution_id == exe_id, NodeExecution.status != ExecStatus.COMPLETED)
        )
        remaining = self.db.execute(stmt).scalar_one()
        return remaining == 0

    def get_results_map(self, exe_id: str) -> Dict[str, Any]:
        rows = self.list_node_executions(exe_id)
        return {r.node_id: r.output for r in rows if r.output is not None}

    def get_all_node_results(self, exe_id: str) -> Dict[str, Any]:
        """Aggregate results for all nodes, including those without output yet.

        Returns a map: node_id -> { status, output, error }
        """
        results: Dict[str, Any] = {}
        for ne in self.list_node_executions(exe_id):
            results[ne.node_id] = {
                "status": ne.status.value if hasattr(ne.status, "value") else str(ne.status),
                "output": ne.output if ne.output is not None else None,
                "error": ne.error if ne.error is not None else None,
            }
        return results

    # Graph helpers using definitions
    def get_children(self, def_id: str, node_id: str) -> List[str]:
        nodes = self.list_node_definitions(def_id)
        result: List[str] = []
        for n in nodes:
            if node_id in (n.dependencies or []):
                result.append(n.node_id)
        return result

    def get_parents(self, def_id: str, node_id: str) -> List[str]:
        nodes = self.list_node_definitions(def_id)
        for n in nodes:
            if n.node_id == node_id:
                return n.dependencies or []
        return []

    def get_node_definition(self, def_id: str, node_id: str) -> Optional[NodeDefinition]:
        stmt = select(NodeDefinition).where(
            and_(NodeDefinition.workflow_definition_id == def_id, NodeDefinition.node_id == node_id)
        )
        return self.db.execute(stmt).scalars().first()

    def save_node_output(self, exe_id: str, node_id: str, output: Dict[str, Any]) -> None:
        ne = self.get_node_execution(exe_id, node_id)
        if ne is None:
            return
        ne.output = output
        self.db.commit()

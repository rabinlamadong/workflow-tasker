from __future__ import annotations

import logging
from typing import Any, Dict, List

from app.infrastructure.broker.base import WORKER_TASKS_CHANNEL, WORKFLOW_EVENTS_CHANNEL
from app.infrastructure.broker.base import Broker
from app.infrastructure.db.repositories import Repositories
from app.schemas.common import ExecStatus
from app.services.template_resolver import TemplateResolver, TemplateResolutionError


class OrchestratorService:
    def __init__(self, repos: Repositories, broker: Broker, resolver: TemplateResolver) -> None:
        self.repos = repos
        self.broker = broker
        self.resolver = resolver
        self._log = logging.getLogger("orchestrator")
        # execution_id -> { node_id -> params }
        self._exec_node_params: dict[str, dict[str, dict[str, Any]]] = {}

    def start_workflow(self, execution_id: str, node_params: Dict[str, Dict[str, Any]] | None = None) -> None:
        node_params = node_params or {}
        exe = self.repos.get_execution(execution_id)
        if exe is None:
            self._log.warning("Execution not found: %s", execution_id)
            return
        def_id = exe.workflow_definition_id

        # Mark workflow Running
        self.repos.set_workflow_status(execution_id, ExecStatus.RUNNING)
        self._log.info("Workflow started: exe=%s", execution_id)

        # Store provided params for this execution (apply to any node when scheduled)
        self._exec_node_params[execution_id] = node_params

        # Schedule all roots (remaining_dependencies == 0 and still PENDING)
        for ne in self.repos.list_node_executions(execution_id):
            if ne.remaining_dependencies == 0 and ne.status == ExecStatus.PENDING:
                per_node_params = self._exec_node_params.get(execution_id, {}).get(ne.node_id, {})
                self._emit_task(execution_id, def_id, ne.node_id, per_node_params)
                self._log.info("Root node scheduled: exe=%s node=%s", execution_id, ne.node_id)

    def handle_node_completed(self, execution_id: str, node_id: str, output: Dict[str, Any]) -> None:
        exe = self.repos.get_execution(execution_id)
        if exe is None:
            self._log.warning("Execution not found for NodeCompleted: exe=%s node=%s", execution_id, node_id)
            return
        def_id = exe.workflow_definition_id

        # Idempotently persist output and completed status
        changed = self.repos.mark_node_completed(execution_id, node_id, output)
        if not changed:
            self._log.info("Duplicate NodeCompleted ignored: exe=%s node=%s", execution_id, node_id)
            return
        self._log.info("NodeCompleted persisted: exe=%s node=%s", execution_id, node_id)

        # Fan-in: decrement remaining on children and schedule those reaching 0
        children = self.repos.get_children(def_id, node_id)
        for child in children:
            rem = self.repos.decrement_remaining_dependency(execution_id, child)
            if rem == 0:
                # schedule child if still PENDING
                ne = self.repos.get_node_execution(execution_id, child)
                if ne and ne.status == ExecStatus.PENDING:
                    per_node_params = self._exec_node_params.get(execution_id, {}).get(child, {})
                    self._emit_task(execution_id, def_id, child, per_node_params)
                    self._log.info("Child scheduled: exe=%s node=%s", execution_id, child)

        # If all nodes completed -> mark workflow completed
        if self.repos.all_nodes_completed(execution_id):
            self.repos.set_workflow_status(execution_id, ExecStatus.COMPLETED)
            self._log.info("Workflow completed: exe=%s", execution_id)
            # Clear cached params for this execution
            self._exec_node_params.pop(execution_id, None)

    def handle_node_failed(self, execution_id: str, node_id: str, error: str) -> None:
        # Extension state: mark workflow failed
        self.repos.mark_node_failed(execution_id, node_id, error)
        self.repos.set_workflow_status(execution_id, ExecStatus.FAILED)
        self._log.error("Workflow failed due to node: exe=%s node=%s error=%s", execution_id, node_id, error)
        # Clear cached params for this execution
        self._exec_node_params.pop(execution_id, None)

    # Internal
    def _emit_task(
        self, execution_id: str, def_id: str, node_id: str, params: Dict[str, Any]
    ) -> None:
        nd = self.repos.get_node_definition(def_id, node_id)
        if nd is None:
            return
        # Resolve config using templates from parents' outputs, and merge with params
        config: Dict[str, Any] = dict(nd.config or {})
        if params:
            config = {**config, "params": params}
        # Resolve templates strictly; if unresolved placeholders remain, fail the node/workflow
        try:
            resolved = self.resolver.resolve(execution_id, config)
        except TemplateResolutionError as e:
            self._log.error(
                "Template resolution failed: exe=%s node=%s error=%s config=%s",
                execution_id,
                node_id,
                e,
                config,
            )
            # Mark node and workflow as failed per strict failure rule
            self.repos.mark_node_failed(execution_id, node_id, str(e))
            self.repos.set_workflow_status(execution_id, ExecStatus.FAILED)
            return
        # Debug-log the resolved config to help diagnose template issues
        try:
            self._log.debug(
                "Resolved config: exe=%s node=%s original=%s resolved=%s",
                execution_id,
                node_id,
                config,
                resolved,
            )
        except Exception:
            pass
        self.broker.publish(
            WORKER_TASKS_CHANNEL,
            {
                "type": "Task",
                "execution_id": execution_id,
                "workflow_definition_id": def_id,
                "node_id": node_id,
                "handler": nd.handler,
                "config": resolved,
            },
        )


def orchestrator_main(orchestrator: OrchestratorService, broker: Broker) -> None:
    # Simple runner to process events
    log = logging.getLogger("orchestrator.run")
    log.info("Orchestrator runner started, listening for workflow events")
    for evt in broker.subscribe(WORKFLOW_EVENTS_CHANNEL):
        etype = evt.get("type")
        if etype == "NodeCompleted":
            orchestrator.handle_node_completed(
                execution_id=evt.get("execution_id", ""),
                node_id=evt.get("node_id", ""),
                output=evt.get("output", {}) or {},
            )
        elif etype == "NodeFailed":
            orchestrator.handle_node_failed(
                execution_id=evt.get("execution_id", ""),
                node_id=evt.get("node_id", ""),
                error=str(evt.get("error", "")),
            )

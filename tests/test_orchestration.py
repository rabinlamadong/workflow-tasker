from __future__ import annotations

from typing import Any, Dict, Iterator, List

from app.services.orchestrator_service import OrchestratorService
from app.services.template_resolver import TemplateResolver


class FakeBroker:
    def __init__(self) -> None:
        self.messages: List[Dict[str, Any]] = []

    def publish(self, channel: str, message: Dict[str, Any]) -> None:
        self.messages.append({"channel": channel, **message})

    def subscribe(self, channel: str):  # pragma: no cover - not used here
        yield from []


class FakeRepos:
    def __init__(self) -> None:
        self.exec = {"id": "exe1", "workflow_definition_id": "def1", "status": "Pending"}
        self.node_defs = {
            "def1": {
                "B": {"handler": "input", "dependencies": ["input"], "config": {}},
                "C": {"handler": "input", "dependencies": ["input"], "config": {}},
                "D": {"handler": "output", "dependencies": ["B", "C"], "config": {}},
            }
        }
        self.node_execs = {
            ("exe1", "B"): {"status": "Pending", "remaining": 0, "output": None},
            ("exe1", "C"): {"status": "Pending", "remaining": 0, "output": None},
            ("exe1", "D"): {"status": "Pending", "remaining": 2, "output": None},
        }

    # Methods used by orchestrator
    def get_execution(self, exe_id: str):
        return type("E", (), self.exec) if exe_id == "exe1" else None

    def set_workflow_status(self, exe_id: str, status):  # noqa: ANN001
        self.exec["status"] = status

    def list_node_executions(self, exe_id: str):
        class NE:
            def __init__(self, node_id: str, status: str, remaining: int) -> None:
                self.node_id = node_id
                self.status = status
                self.remaining_dependencies = remaining

        return [
            NE(nid, d["status"], d["remaining"]) for (e, nid), d in self.node_execs.items() if e == exe_id
        ]

    def get_node_execution(self, exe_id: str, node_id: str):
        d = self.node_execs.get((exe_id, node_id))
        if not d:
            return None

        class N:
            def __init__(self, status: str) -> None:
                self.status = status

        return N(d["status"])

    def mark_node_completed(self, exe_id: str, node_id: str, output: Dict[str, Any]) -> bool:
        d = self.node_execs[(exe_id, node_id)]
        if d["status"] == "Completed":
            return False
        d["status"] = "Completed"
        d["output"] = output
        return True

    def decrement_remaining_dependency(self, exe_id: str, node_id: str) -> int:
        d = self.node_execs[(exe_id, node_id)]
        d["remaining"] -= 1
        return d["remaining"]

    def all_nodes_completed(self, exe_id: str) -> bool:
        return all(d["status"] == "Completed" for (e, _), d in self.node_execs.items() if e == exe_id)

    def get_children(self, def_id: str, node_id: str) -> List[str]:
        # Return nodes where node_id appears in dependencies
        return [
            nid
            for nid, nd in self.node_defs[def_id].items()
            if node_id in (nd.get("dependencies") or [])
        ]

    def get_node_definition(self, def_id: str, node_id: str):
        nd = self.node_defs[def_id][node_id]
        return type("ND", (), {"handler": nd["handler"], "config": nd["config"]})

    def get_results_map(self, exe_id: str):
        # Map node_id -> output dict
        out = {}
        for (e, nid), d in self.node_execs.items():
            if e == exe_id and d["output"] is not None:
                out[nid] = d["output"]
        return out


def test_fanin_schedules_once():
    repos = FakeRepos()
    broker = FakeBroker()
    resolver = TemplateResolver(repos)  # type: ignore[arg-type]
    orch = OrchestratorService(repos, broker, resolver)  # type: ignore[arg-type]

    # Complete B then C
    orch.handle_node_completed("exe1", "B", {"b": 1})
    orch.handle_node_completed("exe1", "C", {"c": 2})

    # Expect exactly one task published for D
    scheduled_D = [m for m in broker.messages if m.get("type") == "Task" and m.get("node_id") == "D"]
    assert len(scheduled_D) == 1

    # Duplicate completion should not reschedule
    orch.handle_node_completed("exe1", "B", {"b": 1})
    scheduled_D = [m for m in broker.messages if m.get("type") == "Task" and m.get("node_id") == "D"]
    assert len(scheduled_D) == 1

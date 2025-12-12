from __future__ import annotations

from typing import Any, Dict, List

from app.schemas.common import ExecStatus
from app.worker.handlers import execute_handler


class FakeRepos:
    def __init__(self) -> None:
        self.calls: List[str] = []
        self.claimed = False

    def atomic_update_node_status(self, exe_id: str, node_id: str, expected, new) -> bool:  # noqa: ANN001
        self.calls.append(f"claim:{exe_id}:{node_id}")
        if not self.claimed:
            self.claimed = True
            return True
        return False


class FakeBroker:
    def __init__(self) -> None:
        self.messages: List[Dict[str, Any]] = []

    def publish(self, channel: str, message: Dict[str, Any]) -> None:
        self.messages.append({"channel": channel, **message})


def test_worker_idempotent_claim():
    repos = FakeRepos()
    broker = FakeBroker()
    task = {
        "execution_id": "exe1",
        "node_id": "N1",
        "handler": "input",
        "config": {"params": {"x": 1}},
    }

    # First attempt: should claim and publish NodeCompleted
    claimed = repos.atomic_update_node_status("exe1", "N1", ExecStatus.PENDING, ExecStatus.RUNNING)
    if claimed:
        output = execute_handler(task["handler"], task["config"])  # type: ignore[arg-type]
        broker.publish(
            "workflow.events",
            {"type": "NodeCompleted", "execution_id": "exe1", "node_id": "N1", "output": output},
        )

    # Duplicate task: claim should fail, no publish
    claimed2 = repos.atomic_update_node_status("exe1", "N1", ExecStatus.PENDING, ExecStatus.RUNNING)
    if claimed2:
        output = execute_handler(task["handler"], task["config"])  # pragma: no cover
        broker.publish(
            "workflow.events",
            {"type": "NodeCompleted", "execution_id": "exe1", "node_id": "N1", "output": output},
        )

    published = [m for m in broker.messages if m.get("type") == "NodeCompleted"]
    assert len(published) == 1

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Iterator


WORKFLOW_EVENTS_CHANNEL = "workflow.events"
WORKER_TASKS_CHANNEL = "worker.tasks"


class Broker(ABC):
    @abstractmethod
    def publish(self, channel: str, message: Dict[str, Any]) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    @abstractmethod
    def subscribe(self, channel: str) -> Iterator[Dict[str, Any]]:  # pragma: no cover - interface
        raise NotImplementedError

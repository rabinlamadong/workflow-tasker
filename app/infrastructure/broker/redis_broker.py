from __future__ import annotations

import json
import os
from typing import Any, Dict, Iterator

import redis

from .base import Broker


class RedisBroker(Broker):
    def __init__(self, client: redis.Redis):
        self.client = client

    @classmethod
    def from_env(cls) -> "RedisBroker":
        url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        client: redis.Redis = redis.from_url(url)
        return cls(client)

    @classmethod
    def from_url(cls, url: str) -> "RedisBroker":
        client: redis.Redis = redis.from_url(url)
        return cls(client)

    def publish(self, channel: str, message: Dict[str, Any]) -> None:
        self.client.publish(channel, json.dumps(message))

    def subscribe(self, channel: str) -> Iterator[Dict[str, Any]]:
        pubsub = self.client.pubsub()
        pubsub.subscribe(channel)
        for item in pubsub.listen():
            if item.get("type") != "message":
                continue
            data = item.get("data")
            if isinstance(data, (bytes, bytearray)):
                data = data.decode("utf-8")
            try:
                obj = json.loads(data)
                if isinstance(obj, dict):
                    yield obj
            except Exception:
                continue

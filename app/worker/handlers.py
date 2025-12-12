from __future__ import annotations

import random
import time
from typing import Any, Dict


def handle_input(config: Dict[str, Any]) -> Dict[str, Any]:
    # Pass-through parameters
    params = config.get("params", {})
    # Single-level outputs so templates can reference {{ input.key }}
    # e.g., with node_params {"user": "Ada"} → output {"user": "Ada"}
    if isinstance(params, dict):
        return params
    # Fallback: wrap non-dict under a default key
    return {"value": params}


def handle_call_external_service(config: Dict[str, Any]) -> Dict[str, Any]:
    # Simulate a slow external call
    time.sleep(random.uniform(1.0, 2.0))
    url = config.get("url", "http://example.local/mock")
    # Return dummy JSON without any 'mock' marker
    return {"url": url, "timestamp": int(time.time())}


def handle_llm(config: Dict[str, Any]) -> Dict[str, Any]:
    prompt = str(config.get("prompt", ""))
    # Mock AI generation: deterministic synthetic content for the given prompt
    return {"text": f"generated-text-for:{prompt}"}


def handle_output(config: Dict[str, Any]) -> Dict[str, Any]:
    # Collate whatever was resolved into config as final output
    return {"result": config}


def execute_handler(handler: str, config: Dict[str, Any]) -> Dict[str, Any]:
    if handler == "input":
        return handle_input(config)
    if handler == "call_external_service":
        return handle_call_external_service(config)
    if handler == "llm":
        return handle_llm(config)
    if handler == "output":
        return handle_output(config)
    raise ValueError(f"Unknown handler: {handler}")

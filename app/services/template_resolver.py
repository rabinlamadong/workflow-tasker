from __future__ import annotations

import re
from typing import Any, Dict, Tuple

from app.infrastructure.db.repositories import Repositories


class TemplateResolutionError(Exception):
    pass


# Single-level template: {{ node_id.key }}
TEMPLATE_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_\-]+)\.([a-zA-Z0-9_\-]+)\s*\}\}")


class TemplateResolver:
    def __init__(self, repos: Repositories) -> None:
        self.repos = repos

    def resolve(self, execution_id: str, config: Any) -> Any:
        """Resolve templates strictly.

        Raises TemplateResolutionError if any placeholder cannot be resolved.
        """
        resolved, unresolved = self._resolve_any(execution_id, config)
        if unresolved > 0:
            raise TemplateResolutionError(
                f"Found {unresolved} unresolved template reference(s) in config: {config!r}"
            )
        return resolved

    def _resolve_any(self, execution_id: str, obj: Any) -> Tuple[Any, int]:
        if isinstance(obj, dict):
            total_unres = 0
            out: Dict[str, Any] = {}
            for k, v in obj.items():
                rv, unres = self._resolve_any(execution_id, v)
                out[k] = rv
                total_unres += unres
            return out, total_unres
        if isinstance(obj, list):
            total_unres = 0
            out_list = []
            for v in obj:
                rv, unres = self._resolve_any(execution_id, v)
                out_list.append(rv)
                total_unres += unres
            return out_list, total_unres
        if isinstance(obj, str):
            return self._resolve_string(execution_id, obj)
        return obj, 0

    def _resolve_string(self, execution_id: str, s: str) -> Tuple[str, int]:
        outputs = self.repos.get_results_map(execution_id)
        unresolved = 0

        def repl(m: re.Match[str]) -> str:
            nonlocal unresolved
            node_id, key = m.group(1), m.group(2)
            value = None
            node_out = outputs.get(node_id)
            if isinstance(node_out, dict):
                value = node_out.get(key)
            if value is None:
                unresolved += 1
                return ""  # placeholder text removed but flagged as unresolved
            return str(value)

        resolved = TEMPLATE_RE.sub(repl, s)
        # If any placeholder patterns remain literally, count them as unresolved too
        # (e.g., when regex didn't match due to unexpected characters)
        leftover = len(TEMPLATE_RE.findall(resolved))
        unresolved += leftover
        return resolved, unresolved

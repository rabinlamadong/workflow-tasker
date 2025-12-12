from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, List, Set, Tuple

from app.schemas.workflows import DAGSchema, NodeSchema, AllowedHandler


ALLOWED_HANDLERS: Set[AllowedHandler] = {"input", "call_external_service", "output", "llm"}


@dataclass
class Graph:
    nodes: Dict[str, NodeSchema]
    children: Dict[str, List[str]]
    parents: Dict[str, List[str]]
    in_degree: Dict[str, int]


def build_graph(dag: DAGSchema) -> Graph:
    nodes: Dict[str, NodeSchema] = {}
    children: Dict[str, List[str]] = {}
    parents: Dict[str, List[str]] = {}

    # Basic structure checks
    for ns in dag.nodes:
        if ns.id in nodes:
            raise ValueError(f"Duplicate node id: {ns.id}")
        if ns.handler not in ALLOWED_HANDLERS:
            raise ValueError(f"Unknown handler: {ns.handler}")
        nodes[ns.id] = ns
        children[ns.id] = []
        parents[ns.id] = list(ns.dependencies)

    # Dependency existence
    for ns in dag.nodes:
        for dep in ns.dependencies:
            if dep not in nodes:
                raise ValueError(f"Dependency '{dep}' of node '{ns.id}' does not exist")
            children[dep].append(ns.id)

    # At least one root
    if not any(len(p) == 0 for p in parents.values()):
        raise ValueError("At least one root node with zero dependencies is required")

    # Kahn's algorithm for cycle detection
    in_degree: Dict[str, int] = {nid: len(parents[nid]) for nid in nodes.keys()}
    q: Deque[str] = deque([nid for nid, d in in_degree.items() if d == 0])
    processed = 0
    while q:
        nid = q.popleft()
        processed += 1
        for c in children[nid]:
            in_degree[c] -= 1
            if in_degree[c] == 0:
                q.append(c)
    if processed < len(nodes):
        raise ValueError("Cycle detected in DAG")

    return Graph(nodes=nodes, children=children, parents=parents, in_degree=in_degree)


def compute_remaining_dependencies(graph: Graph) -> Dict[str, int]:
    return {nid: len(graph.parents[nid]) for nid in graph.nodes.keys()}

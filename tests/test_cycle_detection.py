from __future__ import annotations

import pytest

from app.domain.workflows import build_graph
from app.schemas.workflows import DAGSchema, NodeSchema


def test_cycle_detection_ok_linear():
    dag = DAGSchema(
        nodes=[
            NodeSchema(id="A", handler="input", dependencies=[]),
            NodeSchema(id="B", handler="output", dependencies=["A"]),
        ]
    )
    g = build_graph(dag)
    assert set(g.nodes.keys()) == {"A", "B"}


def test_cycle_detection_detects_cycle():
    dag = DAGSchema(
        nodes=[
            NodeSchema(id="A", handler="input", dependencies=["B"]),
            NodeSchema(id="B", handler="output", dependencies=["A"]),
        ]
    )
    with pytest.raises(ValueError):
        build_graph(dag)

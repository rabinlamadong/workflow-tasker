from __future__ import annotations

import pytest

from app.services.template_resolver import TemplateResolver, TemplateResolutionError


class FakeRepos:
    def __init__(self, outputs):
        self._outputs = outputs

    def get_results_map(self, execution_id: str):
        return self._outputs


def test_template_resolution_basic():
    repos = FakeRepos({"parent": {"key": "VALUE"}})
    resolver = TemplateResolver(repos)  # type: ignore[arg-type]
    cfg = {"url": "http://x?q={{ parent.key }}"}
    resolved = resolver.resolve("exe", cfg)
    assert resolved["url"].endswith("VALUE")


def test_template_resolution_multiple_placeholders():
    repos = FakeRepos({"A": {"x": "X"}, "B": {"y": 42}})
    resolver = TemplateResolver(repos)  # type: ignore[arg-type]
    cfg = {"s": "vx={{ A.x }} vy={{ B.y }}"}
    out = resolver.resolve("exe", cfg)
    assert out["s"] == "vx=X vy=42"


def test_template_resolution_unresolved_raises():
    repos = FakeRepos({"A": {"x": "X"}})
    resolver = TemplateResolver(repos)  # type: ignore[arg-type]
    cfg = {"s": "vx={{ A.x }} vy={{ B.y }}"}
    with pytest.raises(TemplateResolutionError):
        resolver.resolve("exe", cfg)

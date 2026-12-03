"""The dependency rule: inner layers never import outer ones."""
import ast
from pathlib import Path

import pytest

SRC = Path(__file__).parents[1] / "src" / "medscreen"
FORBIDDEN = {
    "domain": ("medscreen.application", "medscreen.infrastructure", "medscreen.api", "medscreen.container",
               "medscreen.config", "fastapi", "pydantic", "openai", "numpy", "pandas", "torch"),
    "application": ("medscreen.infrastructure", "medscreen.api", "medscreen.container", "medscreen.config",
                    "fastapi", "pydantic", "openai", "numpy", "pandas", "torch"),
    "infrastructure": ("medscreen.api", "medscreen.container", "medscreen.config", "fastapi"),
}


def imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    return names


@pytest.mark.parametrize("layer", FORBIDDEN)
def test_dependency_rule(layer):
    bad = [(path.name, name) for path in (SRC / layer).rglob("*.py") for name in imports(path)
           if any(name == f or name.startswith(f + ".") for f in FORBIDDEN[layer])]
    assert not bad


def test_frontend_talks_to_the_backend_only_over_http():
    frontend = SRC.parents[1] / "frontend"
    assert not [p for p in frontend.rglob("*.py") if any(n.startswith("medscreen") for n in imports(p))]

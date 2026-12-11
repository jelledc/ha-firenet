"""Guardrails for the integration's structure, from docs/decisions.md (Architecture)."""

import ast
import importlib
from pathlib import Path

import pytest

from custom_components.firenet import PLATFORMS

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "firenet"


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
    return modules


@pytest.mark.parametrize(
    "path",
    sorted((INTEGRATION / "api").glob("*.py")),
    ids=lambda path: path.name,
)
def test_the_api_package_stays_free_of_home_assistant(path: Path) -> None:
    """The Firenet client is plain Python: it could be extracted to PyPI."""
    imported = _imported_modules(path)

    assert not [m for m in imported if m.split(".")[0] == "homeassistant"]


@pytest.mark.parametrize("platform", PLATFORMS, ids=str)
def test_every_platform_sets_parallel_updates(platform) -> None:
    """1 on writable platforms (writes go one at a time), 0 on read-only ones."""
    module = importlib.import_module(f"custom_components.firenet.{platform.value}")

    assert module.PARALLEL_UPDATES in (0, 1)

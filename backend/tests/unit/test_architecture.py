"""The dependency rules of the codebase, checked by reading the imports.

A rule that lives only in a README gets broken by the third commit. These
tests fail the build instead.
"""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def _violations(package: str, forbidden: tuple[str, ...]) -> list[str]:
    bad = []
    for path in sorted((APP / package).rglob("*.py")):
        for name in _imports(path):
            if name.startswith(forbidden):
                bad.append(f"{path.relative_to(APP)} imports {name}")
    return bad


def test_ai_engine_does_not_depend_on_the_web_layer_or_the_business_modules():
    assert _violations("ai", ("fastapi", "starlette", "app.modules", "app.api")) == []


def test_core_does_not_depend_on_the_business_modules():
    assert _violations("core", ("app.modules", "app.api", "app.workers")) == []


def test_services_do_not_depend_on_the_web_framework():
    bad = []
    for path in sorted((APP / "modules").rglob("service.py")):
        for name in _imports(path):
            if name.startswith(("fastapi", "starlette")):
                bad.append(f"{path.relative_to(APP)} imports {name}")
    assert bad == []


def test_routers_do_not_query_the_database_themselves():
    """Routes handle HTTP and call a service. Queries belong in services."""
    bad = []
    for path in sorted((APP / "modules").rglob("router.py")):
        for name in _imports(path):
            if name == "sqlalchemy" or name.startswith("sqlalchemy."):
                bad.append(f"{path.relative_to(APP)} imports {name}")
    assert bad == []

"""The ``inventory`` report section over the package-usage fixture index."""

from __future__ import annotations

from repowise.core.components.resolve import repo_wide_when_flat
from repowise.core.inventory.components import component_inventory
from repowise.core.persistence.models import GraphEdge, GraphNode
from repowise.core.report.build import available_sections, collect_repo
from repowise.core.report.model import ReportContext
from tests.unit.core.inventory_fixture import REPO, session  # noqa: F401  (fixture)


async def test_inventory_report_section(session, tmp_path):  # noqa: F811
    sections = [(n, s) for n, s in available_sections() if n == "inventory"]
    _entry, (section,) = await collect_repo(ReportContext(session, REPO, tmp_path), sections)
    checks = {c["name"]: c for c in section["checks"]}
    assert checks["inventory"]["basis"] == "measured"
    assert "declared, no linked import: pypi:pyyaml (runtime)" in checks["inventory"]["details"]

    summary = checks["inventory:components"]
    assert summary["score"] is None  # descriptive, never scored
    assert "with a declared owner team: 2" in summary["reason"]
    # Every component's row stays in the JSON data.
    app = summary["data"]["components"]["app"]
    assert app["entry_points"] == ["src/app/main.py"]
    assert app["packages"] == [{"package_key": "pypi:requests", "files": 1}]

    # Only components with no declared owner team get an item of their own.
    assert "inventory:app" not in checks and "inventory:jobs" not in checks
    # src/ and tests/ are layout, so the rest of the repo is one derived component.
    src = checks[f"inventory:{repo_wide_when_flat([], ['x.py'], tmp_path.name)[0].name}"]
    assert "no declared owner team" in src["reason"]
    assert "package: pypi:requests (1 file(s))" in src["details"]
    # Its basis says it was derived, as the component map counts it; the
    # catalog's components keep the summary row declared.
    assert src["basis"] == "inferred"
    assert summary["basis"] == "declared"


async def test_unassigned_test_imports_are_test_only_and_dev(session, tmp_path):  # noqa: F811
    # A test file no component holds (a dot-directory stays unassigned) importing
    # the dev-only pytest declaration.
    session.add_all(
        [
            GraphNode(
                repository_id=REPO,
                node_id=".github/scripts/check_test.py",
                node_type="file",
                language="python",
                is_test=True,
            ),
            GraphNode(
                repository_id=REPO,
                node_id="external:pytest",
                node_type="external",
                external_system_id=3,
            ),
            GraphEdge(
                repository_id=REPO,
                source_node_id=".github/scripts/check_test.py",
                target_node_id="external:pytest",
                imported_names_json="[]",
                edge_type="imports",
            ),
        ]
    )
    await session.commit()

    inv = await component_inventory(session, REPO, tmp_path)
    packages = inv["packages"]
    # The import edge exists, so pytest is not reported as unlinked...
    assert "pypi:pytest" not in packages["declared_not_imported"]
    # ...it is test-only, because no production file imports it...
    assert packages["test_only"] == ["pypi:pytest"]
    # ...and its scope comes from the declaration.
    assert packages["scope"]["pypi:pytest"] == "dev"
    assert packages["scope"]["pypi:requests"] == "runtime"
    # No import edge at all still means declared, not imported.
    assert packages["declared_not_imported"] == ["pypi:pyyaml"]

    # The report's markdown carries the same scope and the test-only line.
    sections = [(n, s) for n, s in available_sections() if n == "inventory"]
    _entry, (section,) = await collect_repo(ReportContext(session, REPO, tmp_path), sections)
    details = {c["name"]: c for c in section["checks"]}["inventory"]["details"]
    assert "declared, no linked import: pypi:pyyaml (runtime)" in details
    assert "test-only package: pypi:pytest (dev)" in details

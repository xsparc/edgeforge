import importlib.util
import shutil
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "governance", ROOT / "scripts/check_governance.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_governance_rejects_overdue_review():
    result = MODULE.check(ROOT, date(2099, 1, 1))
    assert result["status"] == "warn"
    assert result["warnings"]


def test_missing_evidence_fails(tmp_path):
    shutil.copytree(ROOT / "docs", tmp_path / "docs")
    # The registry is structurally readable but its implementation/test references
    # do not exist in this incomplete checkout.
    result = MODULE.check(tmp_path)
    assert result["status"] == "fail"
    assert any("reference" in error for error in result["errors"])


def test_malformed_registry_fails(tmp_path):
    path = tmp_path / "docs/governance"
    path.mkdir(parents=True)
    (path / "project-evidence.toml").write_text("not valid TOML")
    assert MODULE.check(tmp_path)["status"] == "fail"

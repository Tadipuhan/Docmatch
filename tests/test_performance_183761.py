import importlib
import pytest
from docmatch_app.utils import performance as p

def test_disabled_identity(monkeypatch):
    monkeypatch.setattr(p, "_ENABLED", False)
    def f(): return 42
    assert p.measure("test")(f) is f

def test_enabled_counts_and_preserves_errors(monkeypatch):
    monkeypatch.setattr(p, "_ENABLED", True)
    monkeypatch.setattr(p, "_ROWS", {})
    @p.measure("test")
    def f(fail=False):
        if fail: raise ValueError("original")
        return 42
    assert f() == 42
    with pytest.raises(ValueError, match="original"): f(True)
    row = p.report()["functions"]["test"]
    assert row["calls"] == 2 and row["errors"] == 1
    assert row["wall_seconds"] >= row["max_seconds"] >= 0

def test_report_file(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCMATCH_PROFILE_DIR", str(tmp_path))
    p.save_report()
    import json
    data = json.loads(next(tmp_path.glob("profile-*.json")).read_text(encoding="utf-8"))
    assert "functions" in data

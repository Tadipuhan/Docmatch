import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("regression_runner", Path(__file__).resolve().parents[1]/"scripts/qa/regression_runner.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

def test_stale_files_are_not_silently_ignored(tmp_path, monkeypatch):
    (tmp_path/"tests").mkdir()
    old = tmp_path/"tests"/runner.LEGACY[0]
    old.write_text("legacy")
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner.sys, "path", runner.sys.path.copy())
    assert runner.main(["preflight"]) == 2
    assert old.read_text() == "legacy"

def test_quarantine_preserves_original_and_other_tests(tmp_path):
    (tmp_path/"tests").mkdir()
    for name in (*runner.LEGACY, "test_current.py"):
        (tmp_path/"tests"/name).write_text(name)
    archived = runner.quarantine(tmp_path)
    assert {x.name for x in archived} == set(runner.LEGACY)
    assert all(x.read_text() == x.name for x in archived)
    assert not runner.stale_files(tmp_path)
    assert (tmp_path/"tests/test_current.py").exists()
    assert runner.quarantine(tmp_path) == []

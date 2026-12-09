import pickle
import pytest
from docmatch_app.core.comparison import background_worker as worker

def test_worker_atomic_result(tmp_path, monkeypatch):
    (tmp_path / "request.pkl").write_bytes(pickle.dumps(((), {})))
    monkeypatch.setattr(worker, "execute", lambda request: ["ok"])
    assert worker.main(tmp_path) == 0
    assert pickle.loads((tmp_path / "result.pkl").read_bytes()) == (True, ["ok"])
    assert not list(tmp_path.glob(".result-*"))

def test_worker_serialization_failure_cleanup(tmp_path, monkeypatch):
    (tmp_path / "request.pkl").write_bytes(pickle.dumps(((), {})))
    (tmp_path / "result.pkl").write_bytes(pickle.dumps((True, "stale")))
    monkeypatch.setattr(worker, "execute", lambda request: lambda: None)
    with pytest.raises(Exception):
        worker.main(tmp_path)
    assert not (tmp_path / "result.pkl").exists()
    assert not list(tmp_path.glob(".result-*"))

def test_worker_recovers_after_bad_request(tmp_path, monkeypatch):
    request = tmp_path / "request.pkl"
    request.write_bytes(b"bad")
    assert worker.main(tmp_path) == 0
    assert pickle.loads((tmp_path / "result.pkl").read_bytes())[0] is False
    request.write_bytes(pickle.dumps(((), {})))
    monkeypatch.setattr(worker, "execute", lambda request: 42)
    assert worker.main(tmp_path) == 0
    assert pickle.loads((tmp_path / "result.pkl").read_bytes()) == (True, 42)

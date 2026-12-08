from pathlib import Path
import pickle
import subprocess
import sys

from docmatch_app.core.comparison.background_worker import execute

ROOT = Path(__file__).resolve().parents[1]

def test_background_worker_matches_direct(tmp_path):
    fixtures = ROOT / "tests" / "fixtures"
    request = ((str(fixtures / "ANL_CNC_CMA_A_Surat_Naratif.pdf"),
                str(fixtures / "ANL_CNC_CMA_B_Tabel_Konfirmasi.pdf")),
               {"profile": "waybill_anl"})
    (tmp_path / "request.pkl").write_bytes(pickle.dumps(request))
    subprocess.run([sys.executable, str(ROOT / "docmatch.py"), "--comparison-worker",
                    str(tmp_path)], check=True, timeout=60)
    ok, result = pickle.loads((tmp_path / "result.pkl").read_bytes())
    assert ok
    assert result == execute(request)

def test_background_worker_reports_failure(tmp_path):
    (tmp_path / "request.pkl").write_bytes(pickle.dumps(((), {})))
    subprocess.run([sys.executable, str(ROOT / "docmatch.py"), "--comparison-worker",
                    str(tmp_path)], check=True, timeout=60)
    ok, message = pickle.loads((tmp_path / "result.pkl").read_bytes())
    assert not ok
    assert message


def test_background_worker_forwards_composite_records(monkeypatch, tmp_path):
    from docmatch_app.core.comparison import waybill_rules as rules
    records = {"Invoice Number": {"text": "INV-123", "source": "SI"}}
    args = ("reference.pdf", "exam.pdf", {"Invoice Number"})
    kwargs = {"profile": "waybill_anl", "reference_records": records}
    seen = []
    def fake_compare(*actual_args, **actual_kwargs):
        seen.append((actual_args, actual_kwargs.copy()))
        actual_kwargs["matched_locations"].append("match")
        return ["diff"], ["location"]
    monkeypatch.setattr(rules, "compare_waybills", fake_compare)
    from docmatch_app.core.comparison.background_worker import main
    (tmp_path / "request.pkl").write_bytes(pickle.dumps((args, kwargs)))
    assert main(tmp_path) == 0
    ok, result = pickle.loads((tmp_path / "result.pkl").read_bytes())
    assert ok
    assert seen[0][0] == args
    assert seen[0][1]["reference_records"] == records
    assert seen[0][1]["profile"] == kwargs["profile"]
    assert result[:3] == (["diff"], ["location"], ["match"])

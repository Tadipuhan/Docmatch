import importlib.util
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("benchmark_regression",ROOT/"scripts/qa/benchmark_regression_183767.py")
bench=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)

def test_p95_nearest_rank():
    assert bench.p95(list(range(1,21)))==19
    assert bench.p95([3])==3

def test_compare_rejects_changed_fixture():
    a={"fixture_sha256":["a"],"result_sha256":"x","median_ms":10}
    with pytest.raises(ValueError): bench.compare({"a":a},{"a":dict(a,fixture_sha256=["b"])})

def test_compare_detects_output_change():
    a={"fixture_sha256":["a"],"result_sha256":"x","median_ms":10}
    result=bench.compare({"a":a},{"a":dict(a,result_sha256="y",median_ms=12)})
    assert not result["a"]["equivalent"]
    assert result["a"]["median_change_pct"]==pytest.approx(20)

def test_fixture_regression():
    result=bench.measure(ROOT,2)
    assert set(result["anl"]["fields"])=={"Notify Party","Waybill Number","Port of Discharge"}
    assert result["gsl"]["differences"]==14
    assert "Waybill Number" in result["gsl"]["fields"]
    assert "Shipper" not in result["gsl"]["fields"]


def test_performance_gate():
    assert bench.evaluate_gate(None,15)["status"]=="not_evaluated"
    assert bench.evaluate_gate({"a":{"equivalent":True,"median_change_pct":15}},15)["status"]=="passed"
    assert bench.evaluate_gate({"a":{"equivalent":True,"median_change_pct":15.01}},15)["status"]=="failed"
    assert bench.evaluate_gate({"a":{"equivalent":False,"median_change_pct":-10}},15)["status"]=="failed"

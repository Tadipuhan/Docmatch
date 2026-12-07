"""Run repeatable local fixture benchmarks; no OCR or GUI claims."""
import argparse
import json
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--output", type=Path, default=ROOT / "performance_reports" / "baseline.json")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    os.environ["DOCMATCH_PROFILE"] = "1"
    from docmatch_app.core.comparison.waybill_rules import compare_waybills
    from docmatch_app.utils.performance import report
    fixtures = ROOT / "tests" / "fixtures"
    a = fixtures / "ANL_CNC_CMA_A_Surat_Naratif.pdf"
    b = fixtures / "ANL_CNC_CMA_B_Tabel_Konfirmasi.pdf"
    times = []
    for _ in range(args.repeat):
        start = time.perf_counter()
        compare_waybills(str(a), str(b), profile="waybill_anl")
        times.append(time.perf_counter() - start)
    result = {"scenario": "ANL bundled fixture comparison", "repeat": args.repeat,
              "first_seconds": times[0], "median_seconds": statistics.median(times),
              "samples_seconds": times, "profile": report()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()

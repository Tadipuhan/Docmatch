"""Repeat actual fixture comparison; report timings and optional process RSS."""
import argparse, json, os, pickle, platform, statistics, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from docmatch_app.core.comparison.background_worker import execute

def benchmark(repeats):
    fixtures = ROOT / "tests" / "fixtures"
    request = ((str(fixtures / "ANL_CNC_CMA_A_Surat_Naratif.pdf"),
                str(fixtures / "ANL_CNC_CMA_B_Tabel_Konfirmasi.pdf")), {"profile": "waybill_anl"})
    try:
        import psutil
        process = psutil.Process()
        rss = lambda: process.memory_info().rss
    except ImportError:
        rss = lambda: None
    samples, memory, cpu = [], [], []
    expected = execute(request)
    for _ in range(repeats):
        start, c = time.perf_counter(), time.process_time()
        actual = execute(request)
        samples.append((time.perf_counter()-start)*1000)
        cpu.append((time.process_time()-c)*1000)
        if actual != expected:
            raise RuntimeError("Repeated comparison differs")
        memory.append(rss())
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path / "request.pkl").write_bytes(pickle.dumps(request))
        start = time.perf_counter()
        subprocess.run([sys.executable, str(ROOT / "docmatch.py"), "--comparison-worker", folder], check=True, timeout=120)
        worker_ms = (time.perf_counter()-start)*1000
        ok, actual = pickle.loads((path / "result.pkl").read_bytes())
        if not ok or actual != expected:
            raise RuntimeError("Worker comparison differs")
    return dict(platform=platform.platform(), python=platform.python_version(), repeats=repeats,
                direct_ms=samples, median_ms=statistics.median(samples), cpu_ms=cpu,
                rss_bytes=memory, worker_ms=worker_ms, equivalent=True,
                scope="ANL fixture pair, comparison engine and one worker invocation; no GUI or OCR stability claim")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path, default=ROOT / "final_stability_results.json")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    result = benchmark(args.repeats)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))

"""Repeatable fixture benchmark; compare separate source trees on the same host."""
import argparse, hashlib, json, math, platform, statistics, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
CASES = {
 "anl": ("ANL_CNC_CMA_A_Surat_Naratif.pdf", "ANL_CNC_CMA_B_Tabel_Konfirmasi.pdf", "waybill_anl"),
 "gsl": ("GSL_Test_Surat_A_Rujukan.pdf", "GSL_Test_Surat_B_Pembanding.pdf", "waybill_gsl"),
}
def p95(samples):
    return sorted(samples)[math.ceil(len(samples)*.95)-1]
def measure(source, repeats):
    sys.path.insert(0, str(source / "src"))
    from docmatch_app.core.comparison.background_worker import execute
    try:
        import psutil
        process = psutil.Process()
        rss = lambda: process.memory_info().rss
    except ImportError:
        rss = lambda: None
    results = {}
    for name,(a,b,profile) in CASES.items():
        files = [ROOT/"tests"/"fixtures"/n for n in (a,b)]
        request = (tuple(map(str,files)), {"profile":profile})
        expected = execute(request)
        times, cpu, memory = [], [], []
        for _ in range(repeats):
            t,c = time.perf_counter(),time.process_time()
            actual = execute(request)
            times.append((time.perf_counter()-t)*1000)
            cpu.append((time.process_time()-c)*1000)
            if actual != expected:
                raise RuntimeError(f"{name}: repeated output differs")
            memory.append(rss())
        # repr is used only for same-host, same-Python comparison with fixed hash seed.
        results[name] = dict(fixture_sha256=[hashlib.sha256(f.read_bytes()).hexdigest() for f in files],
            result_sha256=hashlib.sha256(repr(expected).encode()).hexdigest(),
            fields=[d.field for d in expected[0]], differences=len(expected[0]),
            marks=len(expected[1]), matched=len(expected[2]), median_ms=statistics.median(times),
            p95_ms=p95(times), samples_ms=times, cpu_ms=cpu, rss_bytes=memory)
    return results
def compare(old,new):
    if old.keys()!=new.keys(): raise ValueError("case mismatch")
    result={}
    for key,a in old.items():
        b=new[key]
        if a["fixture_sha256"]!=b["fixture_sha256"]: raise ValueError("fixture mismatch")
        result[key]={"equivalent":a["result_sha256"]==b["result_sha256"],
                     "median_change_pct":(b["median_ms"]/a["median_ms"]-1)*100}
    return result
def evaluate_gate(comparison, max_median_regression_pct):
    if not comparison:
        return {"status":"not_evaluated","reason":"baseline required"}
    cases = {key: {"passed": row["equivalent"] and row["median_change_pct"] <= max_median_regression_pct}
             for key,row in comparison.items()}
    return {"status":"passed" if all(x["passed"] for x in cases.values()) else "failed",
            "max_median_regression_pct":max_median_regression_pct,"cases":cases}

def main():
    import os
    parser=argparse.ArgumentParser()
    parser.add_argument("--baseline",type=Path)
    parser.add_argument("--source",type=Path,default=ROOT)
    parser.add_argument("--repeats",type=int,default=20)
    parser.add_argument("--output",type=Path,default=ROOT/"regression_benchmark_results.json")
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--max-median-regression-pct",type=float,default=None)
    args=parser.parse_args()
    if args.max_median_regression_pct is not None and (not math.isfinite(args.max_median_regression_pct) or args.max_median_regression_pct < 0): parser.error("threshold must be finite and nonnegative")
    if args.repeats<1: parser.error("repeats must be positive")
    if args.child:
        print(json.dumps(measure(args.source.resolve(),args.repeats)))
        return 0
    def child(source):
        if not (source/"src/docmatch_app/core/comparison/background_worker.py").is_file():
            raise ValueError(f"Invalid source tree: {source}")
        run=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--child","--source",str(source.resolve()),"--repeats",str(args.repeats)],
            env=dict(os.environ,PYTHONHASHSEED="0"),capture_output=True,text=True,check=True,timeout=1800)
        return json.loads(run.stdout)
    old=child(args.baseline) if args.baseline else None
    new=child(args.source)
    report=dict(platform=platform.platform(),python=platform.python_version(),repeats=args.repeats,
                current=new,baseline=old,comparison=compare(old,new) if old else None,
                scope="Warm comparison engine, two bundled fixtures; RSS of child process, no GUI/OCR claim")
    if args.max_median_regression_pct is not None:
        report["performance_gate"]=evaluate_gate(report["comparison"],args.max_median_regression_pct)
    args.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    return int(bool(old and not all(x["equivalent"] for x in report["comparison"].values())) or report.get("performance_gate",{}).get("status") in ("failed","not_evaluated"))
if __name__=="__main__": sys.exit(main())

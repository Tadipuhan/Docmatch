"""Opt-in aggregate timing; no document content or paths in reports."""
import atexit
import functools
import json
import os
import time
import threading
from pathlib import Path

_ENABLED = os.environ.get("DOCMATCH_PROFILE") == "1"
_LOCK = threading.Lock()
_ROWS = {}
_START = time.perf_counter()
_CPU = time.process_time()

def measure(name):
    def decorate(fn):
        if not _ENABLED:
            return fn
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            start = time.perf_counter()
            cpu = time.process_time()
            failed = False
            try:
                return fn(*args, **kwargs)
            except BaseException:
                failed = True
                raise
            finally:
                elapsed = time.perf_counter() - start
                with _LOCK:
                    row = _ROWS.setdefault(name, dict(calls=0, errors=0, wall_seconds=0., cpu_seconds=0., max_seconds=0.))
                    row["calls"] += 1
                    row["errors"] += int(failed)
                    row["wall_seconds"] += elapsed
                    row["cpu_seconds"] += time.process_time() - cpu
                    row["max_seconds"] = max(row["max_seconds"], elapsed)
        return wrapped
    return decorate

def report():
    with _LOCK:
        rows = {k: dict(v) for k, v in _ROWS.items()}
    result = dict(pid=os.getpid(), wall_seconds=time.perf_counter()-_START,
                  cpu_seconds=time.process_time()-_CPU, functions=rows)
    try:
        import psutil
        info = psutil.Process().memory_info()
        result["rss_bytes_at_exit"] = info.rss
        result["peak_working_set_bytes"] = getattr(info, "peak_wset", None)
    except Exception:
        pass
    return result

def save_report():
    try:
        folder = Path(os.environ.get("DOCMATCH_PROFILE_DIR", "performance_reports"))
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ("profile-%s-%s.json" % (os.getpid(), time.time_ns()))
        path.write_text(json.dumps(report(), indent=2), encoding="utf-8")
    except Exception:
        # Diagnostic failure must not prevent application shutdown.
        pass

if _ENABLED:
    atexit.register(save_report)

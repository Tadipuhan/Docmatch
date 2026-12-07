"""Headless worker entry point; no Qt import."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from docmatch_app.annotations.inline_correction_callouts import run_inline_worker
if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != '--worker':
        raise SystemExit('Usage: worker.py --worker MANIFEST')
    raise SystemExit(run_inline_worker(sys.argv[2]))

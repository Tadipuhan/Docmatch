"""Stable entry point: python docmatch.py [--inspection | --inline-worker MANIFEST]."""
from pathlib import Path
import sys

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))

def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--comparison-worker":
        from docmatch_app.core.comparison.background_worker import main as worker_main
        return worker_main(sys.argv[2])
    if len(sys.argv) == 3 and sys.argv[1] == '--inline-worker':
        from docmatch_app.annotations.inline_correction_callouts import run_inline_worker
        try:
            return run_inline_worker(sys.argv[2])
        except Exception as exc:
            if sys.stderr is not None:
                print(f'Inline correction worker failed: {exc}', file=sys.stderr)
            return 1
    from docmatch_app.ui.inspection.inspection_main import main as start
    return start()

if __name__ == '__main__':
    raise SystemExit(main())
else:
    # Existing integrations importing docmatch receive the real module, not a second copy.
    from docmatch_app.ui.inspection import inspection_main as _implementation
    sys.modules[__name__] = _implementation

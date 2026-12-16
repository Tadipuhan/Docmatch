"""Windows/Linux regression entry point; never silently ignore stale tests."""
from pathlib import Path
import argparse
import importlib
import os
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ("test_force_red_on_style_183614.py", "test_targeted_redline_183615.py")
REQUIRED = ("pytest", "pypdf", "pdfplumber", "pymupdf", "PySide6", "PIL", "docx", "xlrd")
FILTER = "183768 or template_validation or template_multi_validation or template_reusability or template_activation or 183812 or 183813 or comparison_rules or 183814 or 183815 or 183816 or 183817 or 183818"

def stale_files(root):
    return [root / "tests" / name for name in LEGACY if (root / "tests" / name).is_file()]

def quarantine(root):
    files = stale_files(root)
    if not files:
        return []
    target = root / "archive" / "local_legacy_backup" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target.mkdir(parents=True, exist_ok=False)
    for file in files:
        file.rename(target / file.name)
    return list(target.iterdir())

def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("release", "full", "preflight"))
    parser.add_argument("--quarantine-legacy", action="store_true")
    args, extra = parser.parse_known_args(argv)
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / "src"))
    print("Interpreter:", sys.executable, flush=True)
    print("Python:", sys.version, flush=True)
    if args.quarantine_legacy:
        for path in quarantine(ROOT):
            print("Archived:", path, flush=True)
    stale = stale_files(ROOT)
    if stale:
        print("Stale tests detected:", *stale, sep="\\n", flush=True)
        print("Use a clean extraction or run run_regression_preflight.bat --quarantine-legacy")
        return 2
    missing = []
    for name in REQUIRED:
        try:
            importlib.import_module(name)
        except Exception as exc:
            missing.append(name)
            print(f"Dependency {name}: {exc}", flush=True)
    if missing:
        print(f'Install QA dependencies using "{sys.executable}" -m pip install -r requirements-dev.txt')
        return 2
    from docmatch_app.ocr.gsl_ocr import ocr_status
    ready, message = ocr_status()
    print("OCR:", message, flush=True)
    if not ready:
        print("WARNING: OCR coverage may be incomplete.", flush=True)
    if args.mode == "preflight":
        return 0
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONUTF8"] = "1"
    cmd = [sys.executable, "-m", "pytest", "-q", "-rs"]
    if args.mode == "release":
        cmd += ["-k", FILTER]
    report = "release_validation_results.xml" if args.mode == "release" else "full_regression_results.xml"
    cmd += ["--junitxml=" + report, "tests", *extra]
    return subprocess.call(cmd, env=env, cwd=ROOT)

if __name__ == "__main__":
    raise SystemExit(main())

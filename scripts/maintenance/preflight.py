"""Audit source, dependencies and optional runtime; no writes or network."""
from pathlib import Path
import argparse, importlib, importlib.util, sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--imports', action='store_true')
    args=parser.parse_args()
    failed=[]
    for module in ['PySide6','pymupdf','docx','xlrd']:
        ok=importlib.util.find_spec(module) is not None
        print('OK' if ok else 'MISSING',module)
        if not ok: failed.append(module)
    for path in ['docmatch.py','assets/docmatch.ico','assets/docmatch_logo.png','runtime/tesseract/tesseract.exe','runtime/tesseract/tessdata/eng.traineddata']:
        ok=(ROOT/path).is_file()
        print('OK' if ok else 'MISSING',path)
        if not ok: failed.append(path)
    if args.imports and not failed:
        for path in sorted((ROOT/'src/docmatch_app').rglob('*.py')):
            if path.name=='__init__.py': continue
            module='.'.join(path.relative_to(ROOT/'src').with_suffix('').parts)
            try: importlib.import_module(module)
            except Exception as exc:
                print('ERROR',module,exc);failed.append(module)
    return int(bool(failed))
if __name__=='__main__': raise SystemExit(main())

"""Local QA runner; never modifies supplied PDFs or the template catalog."""
import argparse, hashlib, importlib.util, json, platform, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
TESTS=['final_consistency_183828','stage2_sync_183827','multi_layout_183826','selective_validation_183824','e2e_183818','sync_183817','independent_position_183815','production_hybrid_183812','preview_export_1837687','export_selection','dual_mode_183825','anl_reference_layouts','flexible_gsl_reference','msc_type3_183639','hybrid_regression_18376839']
def digest(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
        return h.hexdigest()
def inspect_pdf(path):
    import pymupdf as fitz
    before=digest(path)
    with fitz.open(path) as doc:
        if doc.needs_pass: raise ValueError('PDF requires password')
        pages=[]
        for page in doc:
            words=len(page.get_text('words')); images=len(page.get_image_info()); type3=any(str(f[2]).lower()=='type3' for f in page.get_fonts())
            pages.append(dict(page=page.number+1,words=words,images=images,type3=type3,classification='type3' if type3 else 'mixed_candidate' if words and images else 'native_candidate' if words else 'raster_candidate' if images else 'unknown'))
    return dict(sha256=before,pages=pages,unchanged=before==digest(path))
def main():
    p=argparse.ArgumentParser(); p.add_argument('--pdf',action='append',type=Path,default=[]); p.add_argument('--output',type=Path,required=True); p.add_argument('--tests',action='store_true'); a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json': p.error('Use a new .json output path')
    report=dict(platform=platform.system(),python=platform.python_version(),qt_available=importlib.util.find_spec('PySide6') is not None,documents=[],windows_uat='NOT_RUN',production_certified=False)
    sys.path.insert(0,str(ROOT/'src'))
    try:
        from docmatch_app.ocr.gsl_ocr import tesseract_path
        t=tesseract_path(); r=subprocess.run([t,'--list-langs'],capture_output=True,text=True,timeout=15); report['ocr']={'available':r.returncode==0,'languages':r.stdout.splitlines()[1:]}
    except Exception as e: report['ocr']={'available':False,'error':type(e).__name__}
    for i,path in enumerate(a.pdf,1):
        try: report['documents'].append(dict(id=i,**inspect_pdf(path)))
        except Exception as e: report['documents'].append(dict(id=i,error=type(e).__name__))
    if a.tests:
        r=subprocess.run([sys.executable,'-m','pytest','-q','-rs',*[f'tests/test_{t}.py' for t in TESTS]],cwd=ROOT,capture_output=True,text=True)
        report['regression']={'exit_code':r.returncode,'output':r.stdout+'\n'+r.stderr}
    with a.output.open('x',encoding='utf-8') as f: json.dump(report,f,indent=2,ensure_ascii=False)
    return int(any(d.get('error') or not d.get('unchanged') for d in report['documents']) or report.get('regression',{}).get('exit_code',0)!=0)
if __name__=='__main__': raise SystemExit(main())

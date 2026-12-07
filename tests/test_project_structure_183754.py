"""Refactoring contracts; no GUI required."""
from pathlib import Path
import ast, json, os, subprocess, sys, importlib.util
import pymupdf as fitz
from docmatch_app.app.paths import project_root, resource_root
from docmatch_app.core.comparison import waybill_rules
from docmatch_app.templates import template_catalog
from docmatch_app.annotations import inline_correction_callouts
from project_paths import MODULES, FILES, ROOT

def test_package_paths_and_assets(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    assert project_root()==ROOT and resource_root()==ROOT
    assert (resource_root()/'assets/docmatch.ico').is_file()
    monkeypatch.setattr(sys,'_MEIPASS',str(tmp_path),raising=False)
    assert resource_root()==tmp_path

def test_all_relocated_modules_compile_and_no_flat_internal_imports():
    for old,module in MODULES.items():
        path=ROOT/FILES[old+'.py']
        tree=ast.parse(path.read_text(encoding='utf-8'))
        compile(tree,str(path),'exec')
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):
                assert node.module not in MODULES,(path,node.module)
            elif isinstance(node,ast.Import):
                assert not any(a.name in MODULES for a in node.names),path

def test_template_catalog_location_unchanged():
    assert template_catalog.default_path()==Path.home()/'Documents'/'DocMatch'/'templates'/'catalog.json'

def test_worker_entry_from_external_cwd(tmp_path):
    source=tmp_path/'input.pdf'
    with fitz.open() as d:
        d.new_page().insert_text((30,50),'ORIGINAL')
        d.save(source)
    manifest=tmp_path/'manifest.json'
    for script,flag in [(ROOT/'docmatch.py','--inline-worker'),(ROOT/'scripts/worker.py','--worker')]:
        target=tmp_path/(script.stem+'.pdf')
        manifest.write_text(json.dumps({'source':str(source),'target':str(target),'groups':[],'marks':[]}))
        env=os.environ.copy();env.pop('PYTHONPATH',None)
        result=subprocess.run([sys.executable,str(script),flag,str(manifest)],cwd=tmp_path,env=env,capture_output=True,text=True,timeout=30)
        assert result.returncode==0,result.stderr
        with fitz.open(target) as pdf:assert 'ORIGINAL' in pdf[0].get_text()

def test_copy_runtime_preserves_existing_files(tmp_path):
    spec=importlib.util.spec_from_file_location('copy_runtime',ROOT/'scripts/maintenance/copy_runtime.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    old=tmp_path/'old';new=tmp_path/'new'
    p=old/'tesseract/tesseract.exe';p.parent.mkdir(parents=True);p.write_bytes(b'fixture')
    assert module.copy_runtime(old,new)==(1,1)
    assert module.copy_runtime(old,new)==(0,1)
    q=new/'runtime/tesseract/tesseract.exe';q.write_bytes(b'other')
    import pytest
    with pytest.raises(FileExistsError):module.copy_runtime(old,new)
    assert q.read_bytes()==b'other'

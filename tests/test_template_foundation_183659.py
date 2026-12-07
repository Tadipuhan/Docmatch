from project_paths import source_path
import copy
import json
from pathlib import Path
import pytest
from docmatch_app.templates.template_catalog import (default_catalog, duplicate_template, empty_catalog,
    validate_catalog, read_catalog, write_catalog, PROFILE_IDS)

ROOT=Path(__file__).resolve().parents[1]

def test_catalog_matches_supported_profiles():
    catalog=default_catalog()
    assert {t['profile'] for t in catalog}==set(PROFILE_IDS)
    assert len(catalog)==13 and len({t['id'] for t in catalog})==13
    for t in catalog:
        assert t['builtin'] and t['fields']
        duplicate_template(t)
    from docmatch_app.core.comparison import waybill_rules as w
    one=next(t for t in catalog if t['id']=='one-standard')
    assert {f['name']:f['regions'] for f in one['fields']}=={k:[list(r) for r in v] for k,v in w.ONE_CELLS.items()}

def test_duplicate_independent_and_roundtrip(tmp_path):
    path=tmp_path/'nested'/'catalog.json';assert read_catalog(path)==empty_catalog()
    src=default_catalog()[0];orig=copy.deepcopy(src);draft=duplicate_template(src,'Uji')
    draft['fields'][0]['regions'][0][1]=.01;draft['notes']='Catatan lokal'
    assert src==orig and draft['id']!=src['id'] and not draft['builtin']
    data=empty_catalog();data['drafts'].append(draft);write_catalog(path,data)
    assert read_catalog(path)==data and list(path.parent.iterdir())==[path]
    data['drafts'][0]['name']='Revisi';write_catalog(path,data);assert read_catalog(path)==data
    write_catalog(path,empty_catalog());assert read_catalog(path)==empty_catalog()

@pytest.mark.parametrize('fault',['builtin','profile','id','duplicate','region','nan','schema','name'])
def test_invalid_save_preserves_file(tmp_path,fault):
    path=tmp_path/'catalog.json';data=empty_catalog();data['drafts']=[duplicate_template(default_catalog()[0])];write_catalog(path,data);before=path.read_bytes()
    d=data['drafts'][0]
    if fault=='builtin':d['builtin']=True
    elif fault=='profile':d['profile']='unknown'
    elif fault=='id':d['id']='anl-standard'
    elif fault=='duplicate':data['drafts'].append(copy.deepcopy(d))
    elif fault=='region':d['fields'][0]['regions'][0][3]=0
    elif fault=='nan':d['fields'][0]['regions'][0][1]=float('nan')
    elif fault=='schema':data['schema_version']=99
    elif fault=='name':d['name']=' '
    with pytest.raises(ValueError):write_catalog(path,data)
    assert path.read_bytes()==before

def test_invalid_file_not_silently_overwritten(tmp_path):
    p=tmp_path/'catalog.json';p.write_text('{broken')
    with pytest.raises(json.JSONDecodeError):read_catalog(p)
    assert p.read_text(encoding="utf-8")=='{broken'

def test_engine_isolation_and_theme():
    for f in ('waybill_rules.py','inline_correction_callouts.py','pl_si_reference.py','cross_carrier.py'):
        assert 'template_catalog' not in source_path(f).read_text(encoding="utf-8")
    ui=(ROOT/'src/docmatch_app/ui/template_manager/template_workspace.py').read_text(encoding="utf-8");inspection=(ROOT/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding="utf-8")
    for color in ('#F3F4F6','#20232A','#850D1C','#D8DADF','#F6DCE0'):
        assert color in ui and color in inspection
    assert 'TemplateWorkspace(self)' in inspection and 'TemplateWorkspace(self)' in (ROOT/'src/docmatch_app/ui/patcher/launcher.py').read_text(encoding="utf-8")

def test_qt_workspace_smoke(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([])
    ui=TemplateWorkspace(path=tmp_path/'catalog.json');ui.show();app.processEvents()
    try:
        assert ui.carriers.count()==7 and ui.current['builtin'] and not ui.edit.isEnabled()
        ui.search.setText('ONE');app.processEvents();assert ui.carriers.count()==1 and ui.current['id']=='one-standard'
        data=copy.deepcopy(ui.data);d=duplicate_template(ui.current);data['drafts'].append(d)
        assert ui.commit(data,d['id']);assert ui.current['id']==d['id'] and ui.edit.isEnabled()
        assert not ui.grab().isNull()
    finally:ui.close()

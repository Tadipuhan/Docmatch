import copy
import pytest
from docmatch_app.templates.template_catalog import empty_catalog, read_catalog, write_catalog
from docmatch_app.templates.template_lifecycle import new_template, commit_catalog
from docmatch_app.templates.template_validation import fingerprint
from docmatch_app.templates.template_activation import set_active, is_active

def test_shared_catalog_and_stale_writer(tmp_path):
    d=new_template('waybill_one','ONE','BL / SWB')
    d['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    d['validation']={'fingerprint':fingerprint(d),'sample_sha256':'a'*64,'warnings':0}
    data=empty_catalog();data['drafts']=[d];path=tmp_path/'catalog.json';write_catalog(path,data)
    active=commit_catalog(path,data,set_active(data,d['id']),'publish')
    assert is_active(read_catalog(path),d)
    changed=copy.deepcopy(active);changed['drafts'][0]['fields'][0]['regions'][0][1]=.06
    saved=commit_catalog(path,active,changed)
    assert not saved['active_templates'] and 'validation' not in saved['drafts'][0]
    with pytest.raises(ValueError):commit_catalog(path,active,active)
    assert read_catalog(path)==saved

def test_mode_selection_and_refresh(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([])
    w=TemplateWorkspace(path=tmp_path/'catalog.json')
    key=w.current['id'];w.set_mode('simple');assert w.simple_variant.currentData()==key
    w.set_mode('classic');assert w.current['id']==key
    w.search.setText('nonexistent-carrier-xyz');assert w.simple_variant.count()==0
    w.set_mode('simple');assert w.simple_variant.currentData()==w.current['id']
    w.close()

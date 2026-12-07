import copy
from pathlib import Path
import pytest
import pymupdf as fitz
from docmatch_app.templates.template_catalog import duplicate_template,default_catalog,validate_catalog,write_catalog,read_catalog,empty_catalog
from docmatch_app.templates.template_validation import validate_sample,passed_record,fingerprint
from docmatch_app.templates.annotation_settings import default_settings
from docmatch_app.templates.comparison_settings import default_rule

@pytest.fixture
def sample(tmp_path):
    p=tmp_path/'original.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=800);page.insert_text((40,120),'COMPANY ABC',fontsize=11);page.insert_text((40,200),'INV123',fontsize=11);d.save(p)
    t=duplicate_template(next(t for t in default_catalog() if t['id']=='one-standard'))
    t['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]},{'name':'Invoice Number','regions':[[0,.05,.22,.35,.27]]}]
    return p,t,tmp_path/'preview.pdf'

def test_review_is_not_pass(sample):
    p,t,out=sample;r=validate_sample(p,t,{},out)
    assert not r['ready'] and r['reviews']==2 and r['layout']['boxes']==2
    with pytest.raises(ValueError):passed_record(r,t,True)

def test_valid_sample_and_fingerprint(sample,tmp_path):
    p,t,out=sample;before=p.read_bytes();r=validate_sample(p,t,{'Shipper':'COMPANY ABC','Invoice Number':'INV123'},out)
    assert r['ready'] and r['counts']['pass']==2 and not r['errors'] and p.read_bytes()==before
    with fitz.open(out) as d:assert 'SIMULASI' in d[0].get_text()
    t['validation']=passed_record(r,t,True);data=empty_catalog();data['drafts']=[t];dest=tmp_path/'catalog.json';write_catalog(dest,data);assert read_catalog(dest)==data
    assert 'validation' not in duplicate_template(t)
    before=dest.read_bytes();t['fields'][0]['regions'][0][1]=.06
    with pytest.raises(ValueError):write_catalog(dest,data)
    assert dest.read_bytes()==before
    with pytest.raises(ValueError):passed_record(r,t,True)

@pytest.mark.parametrize('fault',['wrong','missing','unmapped','tiny','empty','invalid_config'])
def test_blockers(sample,fault):
    p,t,out=sample;expected={'Shipper':'COMPANY ABC','Invoice Number':'INV123'}
    if fault=='wrong':expected['Invoice Number']='INV124'
    elif fault=='missing':t['fields'][1]['regions'][0][0]=1
    elif fault=='unmapped':t['fields'][1]['regions']=[]
    elif fault=='tiny':t['fields'][1]['regions']=[[0,.05,.22,.0501,.2201]]
    elif fault=='empty':t['fields'][1]['regions']=[[0,.05,.5,.35,.6]]
    elif fault=='invalid_config':
        t['fields'][1]['regions']=[[0,.05,.22,2,.27]]
        with pytest.raises(ValueError):validate_sample(p,t,expected,out)
        return
    r=validate_sample(p,t,expected,out);assert not r['ready'] and r['errors']>0

def test_optional_empty_explicit(sample):
    p,t,out=sample;t['fields'][1]['regions']=[[0,.05,.5,.35,.6]];cfg=default_rule('Invoice Number');cfg['required']=False;t['comparison_rules']={'Invoice Number':cfg}
    r=validate_sample(p,t,{'Shipper':'COMPANY ABC','Invoice Number':''},out);assert r['ready'] and r['counts']['optional_empty']==1
    r=validate_sample(p,t,{'Shipper':'COMPANY ABC'},p.parent/'other.pdf');assert not r['ready']

def test_marker_warning_requires_ack(sample):
    p,t,out=sample;cfg=default_settings('Shipper');cfg['leader']='marker';t['annotation_layouts']={'Shipper':cfg}
    r=validate_sample(p,t,{'Shipper':'COMPANY ABC','Invoice Number':'INV123'},out);assert r['ready'] and r['layout']['markers']==1 and r['warnings']>=1
    with pytest.raises(ValueError):passed_record(r,t)
    assert passed_record(r,t,True)['warnings']>=1

def test_source_not_overwritten(sample):
    p,t,out=sample
    with pytest.raises(ValueError):validate_sample(p,t,{},p)

def test_qt_smoke(sample,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.validation_editor import TemplateValidationEditor
    app=QApplication.instance() or QApplication([]);p,t,out=sample;ui=TemplateValidationEditor(None,t)
    assert not ui.save.isEnabled();assert ui.table.rowCount()==2;ui.reject()

import pytest
import pymupdf as fitz
from pathlib import Path
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_catalog import empty_catalog, write_catalog, read_catalog
from docmatch_app.templates.template_validation import validate_sample, passed_record, save_blockers
from docmatch_app.templates.template_activation import activation_blockers, set_active, is_active

@pytest.fixture
def sample(tmp_path):
    p=tmp_path/'sample.pdf'
    with fitz.open() as d:
        d.new_page(width=600,height=800).insert_text((40,120),'COMPANY ABC');d.save(p)
    t=new_template('waybill_one','ONE','BL / SWB');t['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    return p,t,tmp_path/'preview.pdf'

def test_extraction_diagnostic_cannot_publish(sample):
    p,t,out=sample;r=validate_sample(p,t,{'Shipper':'COMPANY ABC'},out,extraction_only=True)
    assert r['extraction_ready'] and not r['annotation_ready'] and not r['ready'] and not out.exists()
    assert save_blockers(r,True)
    with pytest.raises(ValueError):passed_record(r,t,True)

def test_full_publish_roundtrip(sample,tmp_path):
    p,t,out=sample;r=validate_sample(p,t,{'Shipper':'COMPANY ABC'},out)
    assert r['extraction_ready'] and r['annotation_ready'] and r['ready']
    assert save_blockers(r,False) and not save_blockers(r,True)
    assert activation_blockers(t)
    t['validation']=passed_record(r,t,True);assert not activation_blockers(t)
    data=empty_catalog();data['drafts']=[t];data=set_active(data,t['id']);dest=tmp_path/'catalog.json';write_catalog(dest,data)
    assert is_active(read_catalog(dest),t)

def test_missing_reference(sample):
    p,t,out=sample;r=validate_sample(p,t,{},out,extraction_only=True)
    assert not r['extraction_ready'] and r['reviews']==1

def test_batch_layout():
    root=Path(__file__).resolve().parents[1];names=['benchmark','comparison_benchmark','consolidated_report','final_stability','full_regression','hybrid_regression','patcher','performance','performance_baseline','production_release','qa','regression_benchmark','regression_preflight','release_gate','release_validation','windows_validation']
    for name in names:
        f='run_'+name+'.bat';assert not (root/f).exists();s=(root/'scripts/qa'/f).read_text()
        assert ('%~dp0..\\..' in s or 'call "%~dp0run_full_regression.bat"' in s)

def test_catalog_audit_valid(tmp_path):
    from scripts.qa.production_release import assess
    p=tmp_path/'catalog.json';write_catalog(p,empty_catalog());r=assess(None,None,None,p)
    assert 'catalog_sha256' in r and not any('Catalog audit' in x for x in r['blockers'])

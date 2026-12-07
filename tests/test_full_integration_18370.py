import copy,json
import pymupdf as fitz
import pytest
from docmatch_app.core.comparison import waybill_rules as w
from docmatch_app.templates.template_catalog import duplicate_template,default_catalog,write_catalog
from docmatch_app.templates.template_validation import validate_sample,passed_record
from docmatch_app.templates.comparison_settings import default_rule
from docmatch_app.templates.annotation_settings import default_settings
from docmatch_app.templates.template_integration import eligible_templates,check_template,override_records,annotation_overrides,protected_words
from docmatch_app.annotations.inline_correction_callouts import run_inline_worker,write_inline_corrections

@pytest.fixture
def sample(tmp_path):
    p=tmp_path/'source.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=800);page.insert_text((40,120),'COMPANY ABC');page.insert_text((40,200),'INV123');d.save(p)
    t=duplicate_template(next(t for t in default_catalog() if t['id']=='one-standard'))
    t['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    rule=default_rule('Shipper');rule['ignore_case']=True;t['comparison_rules']={'Shipper':rule}
    cfg=default_settings('Shipper');cfg.update(gap=7,width=140,font_size=7);t['annotation_layouts']={'Shipper':cfg}
    r=validate_sample(p,t,{'Shipper':'COMPANY ABC'},tmp_path/'validate.pdf');assert r['ready'],r
    t['validation']=passed_record(r,t,True)
    return p,t

def test_gate_and_catalog(sample,tmp_path):
    p,t=sample;catalog=tmp_path/'catalog.json';draft=duplicate_template(t)
    write_catalog(catalog,{'schema_version':1,'drafts':[t,draft]})
    assert eligible_templates('waybill_one',catalog)==[t];assert not eligible_templates('waybill_msc',catalog)
    with pytest.raises(ValueError):check_template(draft,'waybill_one',p)
    with pytest.raises(ValueError):check_template(t,'waybill_msc',p)
    other=tmp_path/'other.pdf';other.write_bytes(p.read_bytes()+b'\n')
    with pytest.raises(ValueError):check_template(t,'waybill_one',other)
    changed=copy.deepcopy(t);changed['annotation_layouts']['Shipper']['gap']=8
    with pytest.raises(ValueError):check_template(changed,'waybill_one',p)
    assert override_records(t,'waybill_one',p,{'Shipper'})['Shipper']['text']=='COMPANY ABC'

def test_comparison_path(sample,monkeypatch):
    p,t=sample
    monkeypatch.setattr(w,'detect_flexible_pdf',lambda *a,**k:False)
    monkeypatch.setattr(w,'extract',lambda *a,**k:{'Shipper':{'text':'WRONG PRESET','words':[dict(word='WRONG PRESET',page=0,rect=fitz.Rect(40,110,120,125))],'valid':True}})
    monkeypatch.setattr('docmatch_app.documents.references.pl_si_reference.enrich_one_address_continuations',lambda p,r:r)
    ref={'Shipper':{'text':'company abc','words':[dict(word='company abc',page=0,rect=fitz.Rect(40,110,120,125))],'valid':True}}
    matched=[];diffs,_=w.compare_waybills(p,p,{'Shipper'},profile='waybill_one',reference_records=ref,matched_locations=matched,template_override=t)
    assert not diffs and matched[0]['examined_text']=='COMPANY ABC'
    diffs,_=w.compare_waybills(p,p,{'Shipper'},profile='waybill_one',reference_records=ref)
    assert diffs and diffs[0].examined_text=='WRONG PRESET'
    ref['Shipper']['text']='OTHER COMPANY';ref['Shipper']['words'][0]['word']='OTHER COMPANY'
    diffs,locs=w.compare_waybills(p,p,{'Shipper'},profile='waybill_one',reference_records=ref,template_override=t)
    assert diffs[0].examined_text=='COMPANY ABC' and locs[0][1]['hits']

def test_worker_matches_export(sample,tmp_path):
    p,t=sample;settings=annotation_overrides(t);protected=protected_words(t,p,{'Shipper'})
    groups=[dict(page=0,field='Shipper',numbers=[1],text='COMPANY XYZ',key='shipper',anchor=[40,108,120,125],profile='waybill_one')]
    target=tmp_path/'worker.pdf';meta=tmp_path/'worker.json';manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(source=str(p),target=str(target),layout_target=str(meta),groups=groups,marks=[],annotation_settings=settings,protected_regions=protected)))
    assert run_inline_worker(manifest)==0
    direct=tmp_path/'direct.pdf';directmeta=tmp_path/'direct.json'
    with fitz.open(p) as doc:write_inline_corrections(doc,groups,[],direct,layout_target=directmeta,annotation_settings=settings,protected_regions=protected)
    assert json.loads(meta.read_text(encoding="utf-8"))==json.loads(directmeta.read_text(encoding="utf-8"))
    assert json.loads(meta.read_text(encoding="utf-8"))[0]['font_size']==7
    assert annotation_overrides(None) is None

def test_alias_conflict(sample):
    from docmatch_app.documents.references.flexible_reference import extract_flexible
    p,t=sample
    with pytest.raises(ValueError):extract_flexible(p,{'Shipper','Consignee'},extra_aliases={'Shipper':['Consignee']})

@pytest.mark.parametrize('profile',[p for p,_ in __import__('docmatch_app.core.comparison.cross_carrier', fromlist=['*']).PROFILES])
def test_default_engine_no_override(profile,tmp_path):
    p=tmp_path/'sample.pdf'
    with fitz.open() as d:
        page=d.new_page();page.insert_text((60,100),'SHIPPING INSTRUCTION');page.insert_text((60,150),'Shipper: COMPANY ABC');d.save(p)
    # Carrier-specific field catalogs remain available, without any draft loaded.
    assert 'Shipper' in w.profile_field_names(profile) or w.profile_field_names(profile)
    assert not eligible_templates(profile,tmp_path/'missing.json')

def test_select_subset(sample):
    from docmatch_app.templates.template_integration import select_override_fields
    p,t=sample
    d=select_override_fields(t,['Booking Number'])
    assert d['fields']==[{'name':'Booking Number','regions':[]}]
    assert not d['annotation_layouts'] and not d['comparison_rules'] and 'validation' not in d
    assert 'validation' in t
    with pytest.raises(ValueError):select_override_fields(t,[])

def test_actual_evergreen(tmp_path):
    from pathlib import Path
    from docmatch_app.carriers.evergreen.evergreen_form import CELLS
    p=Path('/mnt/data/SWB 26BY2MY1A (DRAFT).pdf')
    if not p.exists():pytest.skip('Optional real PDF')
    t=duplicate_template(next(t for t in default_catalog() if t['id']=='evg-type3'))
    t['fields']=[{'name':'Document Number','regions':[list(v) for v in CELLS['Document Number']]}]
    report=validate_sample(p,t,{'Document Number':'080600755923'},tmp_path/'evg.pdf')
    assert report['ready'],report
    t['validation']=passed_record(report,t,True)
    matches=[]
    diffs,_=w.compare_waybills(p,p,{'Document Number'},profile='waybill_evergreen',reference_profile='auto',matched_locations=matches,template_override=t)
    assert not diffs and matches[0]['examined_text']=='080600755923'

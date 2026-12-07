import copy
from pathlib import Path
import pytest
import pymupdf as fitz
from docmatch_app.carriers.custom.custom_shipping import clean_name,profile_id,labels,available_fields,FIELDS
from docmatch_app.templates.template_catalog import empty_catalog,read_catalog,write_catalog,validate_catalog,default_catalog,duplicate_template
from docmatch_app.templates.template_lifecycle import new_template,commit_catalog,export_template,import_template,export_backup,restore_backup,restore_revision
from docmatch_app.templates.template_integration import select_override_fields,compatible_templates,check_template,override_records,protected_words
from docmatch_app.templates.template_validation import validate_sample,passed_record
from docmatch_app.templates.template_multi_validation import passed_multi_record
from docmatch_app.core.comparison.waybill_rules import compare_waybills,extract,profile_field_names


def draft(name='Example Ocean',variant='Standard'):
    return new_template(profile_id(name),variant,'BL / SWB',shipping_line=clean_name(name))


def form(path,value):
    with fitz.open() as d:
        p=d.new_page(width=600,height=800);p.insert_text((40,120),value);d.save(path)
    return path


@pytest.fixture
def sample(tmp_path):
    p=form(tmp_path/'sample.pdf','ABC123')
    t=select_override_fields(draft(),['Waybill Number'])
    t['fields'][0]['regions']=[[0,.05,.12,.35,.17]]
    r=validate_sample(p,t,{'Waybill Number':'ABC123'},tmp_path/'preview.pdf')
    assert r['ready'],r
    t['validation']=passed_record(r,t,True)
    return p,t


@pytest.mark.parametrize('name',['','  ','ANL','msc','  Evergreen  ','CMA CGM','a\n b','x'*81])
def test_invalid_names(name):
    with pytest.raises(ValueError):profile_id(name)


def test_group_creation_and_persistence(tmp_path):
    path=tmp_path/'catalog.json';old=empty_catalog();a=draft(' Example   Ocean ');b=draft('example ocean','Draft BL')
    assert a['profile']==b['profile'] and a['id']!=b['id']
    assert all(not f['regions'] for f in a['fields']) and not a.get('validation')
    new=commit_catalog(path,old,dict(old,drafts=[a,b]),'create')
    assert read_catalog(path)==new and len(labels(new))==8
    assert labels(new)[a['profile']]=='Example Ocean'
    assert len(default_catalog())==13 and len(profile_field_names(a['profile']))==len(FIELDS)
    c=duplicate_template(a);assert c['shipping_line']==a['shipping_line']
    assert c['profile']==a['profile']


@pytest.mark.parametrize('fault',['wrong_id','wrong_name','builtin','unknown_field','missing_name','builtin_metadata'])
def test_reject_invalid_custom(fault):
    t=draft()
    if fault=='wrong_id':t['profile']=profile_id('Other Ocean')
    elif fault=='wrong_name':t['shipping_line']='MSC'
    elif fault=='builtin':t['builtin']=True
    elif fault=='unknown_field':t['fields'][0]['name']='Arbitrary unrecognized field'
    elif fault=='missing_name':t.pop('shipping_line')
    else:t['profile']='waybill_anl'
    with pytest.raises(ValueError):validate_catalog(dict(empty_catalog(),drafts=[t]))


def test_transfer_history_and_backup(sample,tmp_path):
    p,t=sample;catalog=tmp_path/'catalog.json';old=empty_catalog()
    data=commit_catalog(catalog,old,dict(old,drafts=[t]),'create')
    export_template(tmp_path/'template.json',t,catalog)
    imported=import_template(tmp_path/'template.json')
    assert imported['profile']==t['profile'] and imported['shipping_line']==t['shipping_line'] and imported['id']!=t['id'] and 'validation' not in imported
    export_backup(tmp_path/'backup.json',data,catalog)
    deleted=commit_catalog(catalog,data,dict(data,drafts=[]),'delete')
    assert t['profile'] not in labels(deleted)
    restored,key=restore_revision(deleted,data['history'][0]['event_id']);assert key==t['id'] and t['profile'] in labels(restored)
    new,safety=restore_backup(catalog,deleted,tmp_path/'backup.json')
    assert safety.exists() and t['profile'] in labels(new) and 'validation' not in new['drafts'][0]


def test_exact_gate(sample,tmp_path):
    p,t=sample;catalog=tmp_path/'catalog.json';data=dict(empty_catalog(),drafts=[t]);write_catalog(catalog,data)
    assert available_fields(data,t['profile'],p)==['Waybill Number']
    assert compatible_templates(t['profile'],p,{'Waybill Number'},catalog)==[t]
    assert not compatible_templates(t['profile'],p,{'Waybill Number','Shipper'},catalog)
    assert not compatible_templates('waybill_anl',p,{'Waybill Number'},catalog)
    q=form(tmp_path/'new.pdf','NEW456')
    assert not available_fields(data,t['profile'],q)
    assert not compatible_templates(t['profile'],q,{'Waybill Number'},catalog)
    with pytest.raises(ValueError):check_template(t,t['profile'],q)
    with pytest.raises(ValueError):check_template(t,profile_id('Other Ocean'),p)
    assert override_records(t,t['profile'],p,{'Waybill Number'})['Waybill Number']['text']=='ABC123'
    assert protected_words(t,p,{'Waybill Number'})[0]


def test_compare_no_preset_fallback(sample,monkeypatch):
    p,t=sample;profile=t['profile']
    from docmatch_app.core.comparison import waybill_rules as w
    def forbidden(*a,**k):raise AssertionError('Carrier fallback must not run')
    monkeypatch.setattr(w,'extract',forbidden);monkeypatch.setattr(w,'extract_flexible',forbidden)
    ref={'Waybill Number':{'text':'ABC123','words':[dict(word='ABC123',page=0,rect=fitz.Rect(40,108,90,123))],'valid':True}}
    matched=[];diffs,_=compare_waybills(p,p,{'Waybill Number'},profile=profile,reference_records=ref,matched_locations=matched,template_override=t)
    assert not diffs and matched[0]['examined_text']=='ABC123'
    ref['Waybill Number']['text']='XYZ789';ref['Waybill Number']['words'][0]['word']='XYZ789'
    diffs,locs=compare_waybills(p,p,{'Waybill Number'},profile=profile,reference_records=ref,template_override=t)
    assert len(diffs)==1 and diffs[0].examined_text=='ABC123' and locs[0][1]['hits']
    with pytest.raises(ValueError):compare_waybills(p,p,{'Waybill Number'},profile=profile,reference_records=ref)
    with pytest.raises(ValueError):compare_waybills(p,p,{'Shipper'},profile=profile,reference_records=ref,template_override=t)
    with pytest.raises(ValueError):compare_waybills(p,p,{'Waybill Number'},profile=profile,template_override=t)


def test_direct_extract_forbidden(sample):
    p,t=sample
    with pytest.raises(ValueError):extract(p,{'Waybill Number'},t['profile'])


def test_multi_sample_exact_only(sample,tmp_path):
    p,t=sample;t.pop('validation');q=form(tmp_path/'second.pdf','XYZ789')
    entries=[dict(path=x,report=validate_sample(x,t,{'Waybill Number':v},tmp_path/f'preview{i}.pdf'),acknowledged=True) for i,(x,v) in enumerate([(p,'ABC123'),(q,'XYZ789')])]
    t['validation']=passed_multi_record(entries,t)
    assert override_records(t,t['profile'],q,{'Waybill Number'})['Waybill Number']['text']=='XYZ789'
    with pytest.raises(ValueError):passed_multi_record(entries,t,reuse=True)


def test_configuration_change_invalidates(sample,tmp_path):
    p,t=sample;path=tmp_path/'catalog.json';old=empty_catalog();data=commit_catalog(path,old,dict(old,drafts=[t]),'create')
    edited=copy.deepcopy(data);edited['drafts'][0]['notes']='changed';result=commit_catalog(path,data,edited)
    assert not result['drafts'][0].get('validation')


def test_gui_custom_creation(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([]);ui=TemplateWorkspace(path=tmp_path/'catalog.json')
    try:
        t=draft();assert ui.commit(dict(ui.data,drafts=[t]),t['id'],'create')
        assert ui.carriers.count()==8 and ui.current['id']==t['id'] and ui.visual.isEnabled()
        assert ui.add_carrier.text()=='+' and not ui.add_carrier.isEnabled()
        ui.edit_carrier.setChecked(True);assert ui.add_carrier.isEnabled() and ui.remove_carrier.isEnabled()
        ui.search.setText('Example Ocean');assert ui.carriers.count()==1
    finally:ui.close()


def test_custom_export_worker(sample,tmp_path):
    import json
    from docmatch_app.annotations.inline_correction_callouts import run_inline_worker,write_inline_corrections
    from docmatch_app.templates.annotation_settings import default_settings
    from docmatch_app.templates.template_integration import annotation_overrides
    p,t=sample;t.pop('validation');settings=default_settings('Waybill Number');settings.update(gap=7,width=120,font_size=7)
    t['annotation_layouts']={'Waybill Number':settings}
    r=validate_sample(p,t,{'Waybill Number':'ABC123'},tmp_path/'validation2.pdf');assert r['ready'];t['validation']=passed_record(r,t,True)
    protected=protected_words(t,p,{'Waybill Number'})
    groups=[dict(page=0,field='Waybill Number',numbers=[1],text='XYZ789',key='waybill',anchor=[40,108,90,123],profile=t['profile'])]
    target=tmp_path/'worker.pdf';meta=tmp_path/'worker.json';manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(source=str(p),target=str(target),layout_target=str(meta),groups=groups,marks=[],annotation_settings=annotation_overrides(t),protected_regions=protected)))
    assert run_inline_worker(manifest)==0
    direct=tmp_path/'direct.pdf';directmeta=tmp_path/'direct.json'
    with fitz.open(p) as doc:write_inline_corrections(doc,groups,[],direct,layout_target=directmeta,annotation_settings=annotation_overrides(t),protected_regions=protected)
    assert json.loads(meta.read_text(encoding="utf-8"))==json.loads(directmeta.read_text(encoding="utf-8"))
    with fitz.open(target) as a,fitz.open(direct) as b:assert a[0].get_pixmap().samples==b[0].get_pixmap().samples


def test_custom_ui_never_offers_fallback(monkeypatch):
    from types import SimpleNamespace
    from test_matched_results_panel_18363 import method
    from docmatch_app.templates import template_integration
    monkeypatch.setattr(template_integration,'compatible_templates',lambda *a:[])
    choose=method('_choose_validated_template');warnings=[]
    choose.__globals__['QMessageBox']=SimpleNamespace(warning=lambda *a:warnings.append(a))
    host=SimpleNamespace(rule_mode=SimpleNamespace(currentData=lambda:profile_id('Example Ocean')),waybill_fields={'Shipper'})
    assert choose(host,'sample.pdf')==(False,None) and len(warnings)==1


def test_custom_flexible_reference(sample,tmp_path):
    p,t=sample;ref=tmp_path/'reference.pdf'
    with fitz.open() as doc:
        page=doc.new_page(width=600,height=800);page.insert_text((40,100),'Waybill Number: XYZ789');doc.save(ref)
    diffs,locs=compare_waybills(ref,p,{'Waybill Number'},profile=t['profile'],reference_profile='flexible',template_override=t)
    assert len(diffs)==1 and diffs[0].reference_text=='XYZ789' and locs[0][1]['hits']


def test_gui_inspection_custom_preset(sample,tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.templates import template_catalog
    from docmatch_app.ui.inspection.inspection_main import Window
    p,t=sample;catalog=tmp_path/'catalog.json';write_catalog(catalog,dict(empty_catalog(),drafts=[t]))
    monkeypatch.setattr(template_catalog,'default_path',lambda:catalog)
    app=QApplication.instance() or QApplication([]);ui=Window()
    try:
        ui.exam_path=p;ix=ui.rule_mode.findData(t['profile']);assert ix>=0
        old=ui.template_override_check.isChecked();ui.rule_mode.setCurrentIndex(ix)
        assert ui.template_override_check.isChecked() and not ui.template_override_check.isEnabled()
        assert ui.waybill_fields=={'Waybill Number'}
        ui.rule_mode.setCurrentIndex(ui.rule_mode.findData('waybill_one'))
        assert ui.template_override_check.isEnabled() and ui.template_override_check.isChecked()==old
    finally:ui.close()

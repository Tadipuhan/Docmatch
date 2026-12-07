import copy
import json
import os
from pathlib import Path
import pytest
from docmatch_app.templates.template_catalog import default_catalog,duplicate_template,validate_catalog,write_catalog,read_catalog
from docmatch_app.templates.template_validation import validate_sample,file_hash,passed_record
from docmatch_app.templates.template_multi_validation import passed_multi_record,sample_hashes
from docmatch_app.templates.template_integration import check_template,compatible_templates,override_records,ensure_active_pdf
from test_template_reusability_18373 import form,reusable


def entry(path,t,value,output,ack=True):
    return dict(path=path,report=validate_sample(path,t,{'Waybill Number':value},output),acknowledged=ack)


@pytest.fixture
def batch(reusable,tmp_path):
    p,t,r=reusable;q=form(tmp_path/'second.pdf','XYZ987',shift=.5)
    entries=[dict(path=p,report=r,acknowledged=True),entry(q,t,'XYZ987',tmp_path/'second_preview.pdf')]
    assert all(e['report']['ready'] for e in entries)
    return t,entries


def test_exact_multi_and_session(batch,tmp_path):
    t,entries=batch;t['validation']=passed_multi_record(entries,t)
    assert len(sample_hashes(t['validation']))==2 and 'layout' not in t['validation']
    catalog=tmp_path/'catalog.json';write_catalog(catalog,{'schema_version':1,'drafts':[t]});assert read_catalog(catalog)['drafts']==[t]
    for e,value in zip(entries,['ABC123','XYZ987']):
        p=e['path'];assert compatible_templates(t['profile'],p,{'Waybill Number'},catalog)==[t]
        snap=check_template(t,t['profile'],p);assert ensure_active_pdf(snap,p)==file_hash(p)
        result=override_records(snap,t['profile'],p,{'Waybill Number'})['Waybill Number'];assert result['text']==value and result['source']=='Validated template region'
        other=next(x['path'] for x in entries if x['path']!=p)
        with pytest.raises(ValueError,match='berubah'):check_template(snap,t['profile'],other)
        with pytest.raises(ValueError,match='berubah'):ensure_active_pdf(snap,other)
    new=form(tmp_path/'new.pdf','NEW123')
    assert not compatible_templates(t['profile'],new,{'Waybill Number'},catalog)
    with pytest.raises(ValueError):check_template(t,t['profile'],new)
    assert all(v not in json.dumps(t['validation']) for v in ['ABC123','XYZ987','second.pdf','sample.pdf'])


def test_reuse_requires_all_layouts(batch,tmp_path):
    t,entries=batch;t['validation']=passed_multi_record(entries,t,reuse=True)
    assert len(t['validation']['samples'])==2
    new=form(tmp_path/'new.pdf','NEW123',shift=.8);snap=check_template(t,t['profile'],new)
    assert override_records(snap,t['profile'],new,{'Waybill Number'})['Waybill Number']['text']=='NEW123'
    # -1.2 is compatible with primary, but differs from the second by 1.7 pt.
    outside=form(tmp_path/'outside.pdf','NEW456',shift=-1.2)
    with pytest.raises(ValueError,match='bergeser'):check_template(t,t['profile'],outside)


@pytest.mark.parametrize('fault',['one','too_many','duplicate','unreviewed','no_report','wrong_value','missing_expected','changed_pdf','changed_template','wrong_carrier','bad_fingerprint','bad_field','no_preview'])
def test_batch_rejects_fault(batch,tmp_path,fault):
    t,entries=batch
    if fault=='one':entries=entries[:1]
    elif fault=='too_many':entries=entries*6
    elif fault=='duplicate':
        q=tmp_path/'copy.pdf';q.write_bytes(entries[0]['path'].read_bytes());entries[1]=dict(entries[0],path=q)
    elif fault=='unreviewed':entries[1]['acknowledged']=False
    elif fault=='no_report':entries[1]['report']=None
    elif fault=='wrong_value':entries[1]=entry(entries[1]['path'],t,'WRONG',tmp_path/'bad.pdf')
    elif fault=='missing_expected':entries[1]['report']=validate_sample(entries[1]['path'],t,{},tmp_path/'bad.pdf')
    elif fault=='changed_pdf':entries[1]['path'].write_bytes(entries[1]['path'].read_bytes()+b'\n')
    elif fault=='changed_template':t['notes']='new configuration'
    elif fault=='wrong_carrier':entries[1]=entry(form(tmp_path/'msc.pdf','XYZ987',carrier='MSC Mediterranean Shipping Company S.A.'),t,'XYZ987',tmp_path/'msc_preview.pdf')
    elif fault=='bad_fingerprint':entries[1]['report']['fingerprint']='0'*64
    elif fault=='bad_field':entries[1]['report']['rows'][0]['field']='Other'
    elif fault=='no_preview':entries[1]['report']['preview']=False
    with pytest.raises(ValueError):passed_multi_record(entries,t)


def test_incompatible_samples_exact_only(batch,tmp_path):
    t,entries=batch;entries[1]=entry(form(tmp_path/'other.pdf','XYZ987',pages=2),t,'XYZ987',tmp_path/'other_preview.pdf')
    assert entries[1]['report']['ready']
    with pytest.raises(ValueError,match='jumlah halaman'):passed_multi_record(entries,t,reuse=True)
    assert 'layout' not in passed_multi_record(entries,t)


@pytest.mark.parametrize('fault',['duplicate','primary','warnings','missing_layout','bad_layout','drift','too_few','bad_hash'])
def test_catalog_rejects_invalid_evidence(batch,fault):
    t,entries=batch;t['validation']=passed_multi_record(entries,t,reuse=True);v=t['validation']
    if fault=='duplicate':v['samples'][1]['sha256']=v['samples'][0]['sha256']
    elif fault=='primary':v['sample_sha256']='0'*64
    elif fault=='warnings':v['warnings']+=1
    elif fault=='missing_layout':v['samples'][1].pop('layout')
    elif fault=='bad_layout':v['samples'][1]['layout']['version']=2
    elif fault=='drift':v['samples'][1]['layout']['anchors']['waybill'][0]+=3
    elif fault=='too_few':v['samples'].pop()
    elif fault=='bad_hash':v['samples'][1]['sha256']='invalid'
    with pytest.raises(ValueError):validate_catalog({'schema_version':1,'drafts':[t]})


def test_pairwise_not_just_primary(batch,tmp_path):
    t,entries=batch
    entries[1]=entry(form(tmp_path/'plus.pdf','XYZ987',shift=1),t,'XYZ987',tmp_path/'plus_preview.pdf')
    entries.append(entry(form(tmp_path/'minus.pdf','NEW123',shift=-1),t,'NEW123',tmp_path/'minus_preview.pdf'))
    with pytest.raises(ValueError,match='bergeser'):passed_multi_record(entries,t,reuse=True)


def test_legacy_and_export_restore(batch,tmp_path):
    from docmatch_app.templates.template_lifecycle import export_template,import_template,export_backup,restore_backup
    t,entries=batch;legacy=copy.deepcopy(t);legacy['validation']=passed_record(entries[0]['report'],legacy,True)
    assert len(sample_hashes(legacy['validation']))==1
    t['validation']=passed_multi_record(entries,t);catalog=tmp_path/'catalog.json';data={'schema_version':1,'drafts':[t]};write_catalog(catalog,data)
    target=tmp_path/'export.json';export_template(target,t,catalog);assert 'validation' not in import_template(target)
    assert 'validation' not in duplicate_template(t)
    backup=tmp_path/'backup.json';export_backup(backup,data,catalog)
    restored,_=restore_backup(catalog,data,backup)
    assert 'validation' not in restored['drafts'][0]


def test_actual_anl_three_samples(tmp_path):
    root=Path(os.environ.get('DOCMATCH_DETECTION_SAMPLES','/mnt/data'))
    paths=[root/n for n in ['ANL_DRAFT SWB 26BX3AL1A.pdf','ANL_DRAFT SWB 26BX3AL5F.pdf','ANL_SWB_26B63EM4 (DRAFT).pdf']]
    if not all(p.exists() for p in paths):pytest.skip('Optional original PDFs not shipped')
    t=duplicate_template(default_catalog()[0]);t['fields']=[f for f in t['fields'] if f['name']=='Waybill Number']+[{'name':'Consignee','regions':[[0,11/595,93/842,155/595,145/842]]}]
    addr1='BRIDGESTONE AUSTRALIA LIMITED.\n210 GREENHILL ROAD, EASTWOOD\nSOUTH AUSTRALIA 5063 AUSTRALIA\nDELIVER TO BRIDGESTONE\nAUSTRALIA LTD. **'
    addr2='BRIDGESTONE MINING SOLUTIONS\nAUSTRALIA PTY LTD\nLEVEL 4, 5 MURRAY ROSE AVENUE,\nSYDNEY OLYMPIC PARK NSW 2127\nAUSTRALIA'
    entries=[]
    for i,(p,num,addr) in enumerate(zip(paths,['KTJ0315847','KTJ0315726','KTJ0314419'],[addr1,addr1,addr2])):
        r=validate_sample(p,t,{'Waybill Number':num,'Consignee':addr},tmp_path/f'preview{i}.pdf')
        assert r['ready'],r['issues'];entries.append(dict(path=p,report=r,acknowledged=True))
    t['validation']=passed_multi_record(entries,t,reuse=True)
    assert len(t['validation']['samples'])==3
    for e in entries:
        snap=check_template(t,t['profile'],e['path']);records=override_records(snap,t['profile'],e['path'],{'Waybill Number','Consignee'})
        assert all(records[r['field']]['text']==r['expected'] for r in e['report']['rows'])


def test_qt_smoke(batch,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.multi_validation_editor import MultiSampleValidationEditor
    app=QApplication.instance() or QApplication([]);t,entries=batch;ui=MultiSampleValidationEditor(None,t)
    assert not ui.save.isEnabled();ui.reject()


def test_secondary_export_hash_guard(batch,tmp_path):
    from docmatch_app.annotations.inline_correction_callouts import run_inline_worker
    t,entries=batch;t['validation']=passed_multi_record(entries,t);q=entries[1]['path'];snap=check_template(t,t['profile'],q)
    digest=ensure_active_pdf(snap,q);target=tmp_path/'export.pdf';manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(source=str(q),source_sha256=digest,target=str(target),layout_target=str(tmp_path/'layout.json'),groups=[],marks=[])))
    assert run_inline_worker(manifest)==0 and target.exists()
    target.unlink();q.write_bytes(q.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='berubah'):run_inline_worker(manifest)
    assert not target.exists()


def test_maximum_ten_samples(batch,tmp_path):
    t,entries=batch
    for i in range(8):
        value=f'NEW{i:03d}';entries.append(entry(form(tmp_path/f'new{i}.pdf',value),t,value,tmp_path/f'new{i}_preview.pdf'))
    assert len(passed_multi_record(entries,t)['samples'])==10


def test_configuration_change_revokes_all(batch):
    from docmatch_app.templates.template_lifecycle import prepare_commit
    t,entries=batch;t['validation']=passed_multi_record(entries,t)
    old={'schema_version':1,'drafts':[t]};new=copy.deepcopy(old);new['drafts'][0]['notes']='edited'
    assert 'validation' not in prepare_commit(old,new)['drafts'][0]

import copy
import json
from pathlib import Path
import pytest
from docmatch_app.templates.template_catalog import default_catalog, empty_catalog, duplicate_template, read_catalog, write_catalog
from docmatch_app.templates.template_lifecycle import (new_template, commit_catalog, export_template, import_template,
    export_backup, read_backup, restore_backup, restore_revision, archive_history, prepare_commit)
from docmatch_app.templates.template_validation import fingerprint


def test_new_blank_and_version_history(tmp_path):
    p=tmp_path/'catalog.json';old=empty_catalog();d=new_template('waybill_one','Custom','Sea Waybill')
    assert d['fields'] and all(not f['regions'] for f in d['fields']) and not d['builtin']
    data=commit_catalog(p,old,{'schema_version':1,'drafts':[d]},'create')
    edit=copy.deepcopy(data);edit['drafts'][0]['fields'][0]['regions']=[[0,.1,.1,.2,.2]]
    changed=commit_catalog(p,data,edit)
    assert [e['action'] for e in changed['history']]==['create','edit']
    restored,key=restore_revision(changed,changed['history'][0]['event_id'])
    final=commit_catalog(p,changed,restored,'restore_revision')
    assert final['drafts'][0]==d and key==d['id'] and len(final['history'])==3
    assert read_catalog(p)==final


def test_transfer_new_id_no_proof(tmp_path):
    d=duplicate_template(default_catalog()[0]);d['validation']={'fingerprint':fingerprint(d),'sample_sha256':'a'*64,'warnings':0}
    p=tmp_path/'export.json';active=tmp_path/'catalog.json';export_template(p,d,active)
    a,b=import_template(p),import_template(p)
    assert a['id']!=b['id']!=d['id'] and a['fields']==d['fields'] and 'validation' not in a
    export_template(p,default_catalog()[0],active);assert import_template(p)['builtin'] is False
    with pytest.raises(ValueError):export_template(active,d,active)


def test_migrate_delete_restore(tmp_path):
    p=tmp_path/'catalog.json';d=duplicate_template(default_catalog()[0]);old={'schema_version':1,'drafts':[d]};write_catalog(p,old)
    data=commit_catalog(p,old,empty_catalog(),'delete')
    assert not data['drafts'] and [e['action'] for e in data['history']]==['baseline','delete']
    restored,key=restore_revision(data,data['history'][0]['event_id']);final=commit_catalog(p,data,restored,'restore_revision')
    assert final['drafts'][0]==d and key==d['id'] and len(final['history'])==3


def test_backup_restore_and_safety(tmp_path):
    p=tmp_path/'catalog.json';d=duplicate_template(default_catalog()[0]);data=commit_catalog(p,empty_catalog(),{'schema_version':1,'drafts':[d]},'duplicate')
    data2=copy.deepcopy(data);data2['drafts'][0]['validation']={'fingerprint':fingerprint(d),'sample_sha256':'a'*64,'warnings':0};data2=commit_catalog(p,data,data2,'validate')
    backup=tmp_path/'backup.json';export_backup(backup,data2,p);assert read_backup(backup)==data2
    next_data=copy.deepcopy(data2);next_data['drafts'][0]['name']='Other';later=commit_catalog(p,data2,next_data)
    restored,saved=restore_backup(p,later,backup)
    assert read_backup(saved)==later and read_catalog(p)==restored
    assert restored['drafts']==[d] and 'validation' not in restored['drafts'][0]
    assert restored['history'][-1]['action']=='restore_backup' and len(restored['history'])==4
    archived,archive=archive_history(p,restored)
    assert read_backup(archive)==restored and len(archived['history'])==1

@pytest.mark.parametrize('fault',['duplicate_key','wrong_version','builtin','nan','bad_region','wrong_format'])
def test_import_rejects_invalid(tmp_path,fault):
    p=tmp_path/'import.json';d=duplicate_template(default_catalog()[0]);payload={'format':'docmatch-template','version':1,'template':d}
    if fault=='duplicate_key':p.write_text('{"format":"docmatch-template","format":"x"}');
    else:
        if fault=='wrong_version':payload['version']=2
        elif fault=='builtin':d['builtin']=True
        elif fault=='nan':d['fields'][0]['regions'][0][1]=float('nan')
        elif fault=='bad_region':d['fields'][0]['regions'][0][1]=-1
        elif fault=='wrong_format':payload['format']='docmatch-template-backup'
        p.write_text(json.dumps(payload))
    with pytest.raises(ValueError):import_template(p)


def test_bad_backup_and_stale_commit_preserve_bytes(tmp_path):
    p=tmp_path/'catalog.json';d=duplicate_template(default_catalog()[0]);data=commit_catalog(p,empty_catalog(),{'schema_version':1,'drafts':[d]},'create');before=p.read_bytes()
    bad=tmp_path/'bad.json';bad.write_text('{"format":"docmatch-template-backup","version":1,"catalog":{"schema_version":1,"drafts":[{}]}}')
    with pytest.raises(ValueError):restore_backup(p,data,bad)
    with pytest.raises(ValueError):commit_catalog(p,empty_catalog(),empty_catalog())
    assert p.read_bytes()==before and not (tmp_path/'backups').exists()


def test_history_integrity_and_stale_proof(tmp_path):
    p=tmp_path/'catalog.json';d=duplicate_template(default_catalog()[0]);d['validation']={'fingerprint':fingerprint(d),'sample_sha256':'a'*64,'warnings':0};old={'schema_version':1,'drafts':[d]};write_catalog(p,old)
    changed=copy.deepcopy(old);changed['drafts'][0]['notes']='new';new=commit_catalog(p,old,changed)
    assert 'validation' not in new['drafts'][0] and all('validation' not in e['snapshot'] for e in new['history'])
    bad=copy.deepcopy(new);bad['history'][0]['snapshot']['builtin']=True
    before=p.read_bytes()
    with pytest.raises(ValueError):write_catalog(p,bad)
    assert before==p.read_bytes()


def test_qt_management_smoke(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([]);ui=TemplateWorkspace(path=tmp_path/'catalog.json')
    try:
        d=new_template('waybill_one','New','Sea Waybill');data=copy.deepcopy(ui.data);data['drafts'].append(d)
        assert ui.commit(data,d['id'],'create') and ui.current['id']==d['id']
        assert ui.history_table.rowCount()==1;ui.history_table.selectRow(0);assert ui.history_restore.isEnabled()
    finally:ui.close()


def test_recover_corrupt_catalog(tmp_path):
    from docmatch_app.templates.template_lifecycle import recover_corrupt_catalog
    p=tmp_path/'catalog.json';d=duplicate_template(default_catalog()[0]);data=commit_catalog(p,empty_catalog(),{'schema_version':1,'drafts':[d]},'create')
    backup=tmp_path/'backup.json';export_backup(backup,data,p)
    with pytest.raises(ValueError):recover_corrupt_catalog(p,backup)
    broken=b'{broken';p.write_bytes(broken)
    result,saved=recover_corrupt_catalog(p,backup)
    assert saved.read_bytes()==broken and read_catalog(p)==result and result==data


def test_snapshot_conflict_rejected(tmp_path):
    d=duplicate_template(default_catalog()[0]);p=tmp_path/'catalog.json';data=commit_catalog(p,empty_catalog(),{'schema_version':1,'drafts':[d]},'create')
    modified=copy.deepcopy(data);modified['history'][0]['snapshot']['name']='Conflict'
    backup=tmp_path/'backup.json';export_backup(backup,modified,p);before=p.read_bytes()
    with pytest.raises(ValueError):restore_backup(p,data,backup)
    assert p.read_bytes()==before

import copy
import pytest
import pymupdf as fitz
from docmatch_app.templates.template_catalog import empty_catalog, read_catalog, write_catalog
from docmatch_app.templates.template_lifecycle import new_template, commit_catalog, restore_revision
from docmatch_app.templates.template_validation import validate_sample, passed_record
from docmatch_app.templates.template_activation import set_active, is_active
from docmatch_app.templates.template_integration import compatible_templates

def test_publish_lifecycle(tmp_path):
    pdf=tmp_path/'sample.pdf'
    with fitz.open() as doc:
        doc.new_page(width=600,height=800).insert_text((40,120),'COMPANY ABC')
        doc.save(pdf)
    d=new_template('waybill_one','ONE','BL / SWB')
    d['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    data=empty_catalog();data['drafts']=[d]
    with pytest.raises(ValueError):set_active(data,d['id'])
    d['validation']=passed_record(validate_sample(pdf,d,{'Shipper':'COMPANY ABC'},tmp_path/'preview.pdf'),d,True)
    other=copy.deepcopy(d);other['id']='draft-other'
    from docmatch_app.templates.template_validation import fingerprint
    other['validation']['fingerprint']=fingerprint(other)
    data['drafts'].append(other)
    path=tmp_path/'catalog.json';write_catalog(path,data)
    active=commit_catalog(path,data,set_active(data,d['id']),'publish')
    assert is_active(read_catalog(path),d)
    assert [x['id'] for x in compatible_templates('waybill_one',pdf,['Shipper'],path)]==[d['id']]
    switched=commit_catalog(path,active,set_active(active,other['id']),'publish')
    assert not is_active(switched,d) and is_active(switched,other)
    off=commit_catalog(path,switched,set_active(switched,other['id'],False),'deactivate')
    assert len(compatible_templates('waybill_one',pdf,['Shipper'],path))==2
    active=commit_catalog(path,off,set_active(off,d['id']),'publish')
    edited=copy.deepcopy(active);edited['drafts'][0]['name']='Changed'
    saved=commit_catalog(path,active,edited)
    assert not saved['active_templates'] and 'validation' not in saved['drafts'][0]
    assert any(e['action']=='publish' for e in saved['history'])

def test_delete_prunes(tmp_path):
    from docmatch_app.templates.template_validation import fingerprint
    d=new_template('waybill_one','ONE','BL / SWB')
    d['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    d['validation']={'fingerprint':fingerprint(d),'sample_sha256':'a'*64,'warnings':0}
    data=empty_catalog();data['drafts']=[d];data=set_active(data,d['id'])
    path=tmp_path/'catalog.json';write_catalog(path,data)
    changed=copy.deepcopy(data);changed['drafts']=[]
    assert not commit_catalog(path,data,changed,'delete')['active_templates']

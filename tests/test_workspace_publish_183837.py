import copy
import pytest
import pymupdf as fitz
from docmatch_app.ui.template_studio.smart_publish import save_evidence, publish, prepare
from docmatch_app.templates.template_catalog import empty_catalog, read_catalog

def test_publish_layout_and_extraction(tmp_path):
    path=tmp_path/'catalog.json'; old=empty_catalog()
    t=dict(id='draft-test',name='Test',profile='waybill_gsl',kind='BL / SWB',notes='',builtin=False,fields=[dict(name='Shipper',regions=[[0,.05,.08,.3,.18]])])
    with pytest.raises(ValueError): publish(path,old,None,t,'Layout')
    assert save_evidence(path,t,'Layout')['status']=='PASS'
    data, base, backup=publish(path,old,None,t,'Layout')
    assert backup.exists() and read_catalog(path)==data and not data.get('active_templates')
    changed=copy.deepcopy(base); changed['fields'][0]['regions'][0][3]=.4
    pdf=tmp_path/'a.pdf'
    with fitz.open() as doc:
        doc.new_page(width=600,height=600).insert_text((60,80),'ALPHA');doc.save(pdf)
    assert save_evidence(path,changed,'Extraction',[(pdf,{'Shipper':'ALPHA'})])['status']=='PASS'
    stale=copy.deepcopy(changed); stale['fields'][0]['regions'][0][3]=.5
    with pytest.raises(ValueError): publish(path,data,base,stale,'Extraction')
    changed['notes']='unsaved layout edit'
    # Evidence includes notes, so unrelated changes cannot silently authorize publication.
    result,candidate=prepare(data,base,changed,'Extraction'); assert candidate['notes']==base['notes']
    new, saved, _=publish(path,data,base,changed,'Extraction'); assert saved['notes']==base['notes']
    assert not new.get('active_templates')
    with pytest.raises(ValueError): publish(path,data,base,changed,'Extraction')

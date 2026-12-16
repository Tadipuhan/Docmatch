import copy
import pymupdf as fitz
from docmatch_app.templates.template_catalog import empty_catalog, write_catalog, read_catalog
from docmatch_app.templates.template_lifecycle import new_template, commit_catalog
from docmatch_app.templates.template_validation import validate_sample, passed_record
from docmatch_app.templates.template_activation import set_active,is_active,proof_digest
from docmatch_app.templates.template_integration import compatible_templates,override_records


def test_multi_layout(tmp_path):
    data=empty_catalog(); pdfs=[]
    for i,(y,value) in enumerate([(120,'COMPANY ABC'),(240,'COMPANY XYZ')]):
        pdf=tmp_path/f'{i}.pdf';pdfs.append(pdf)
        with fitz.open() as doc:
            doc.new_page(width=600,height=800).insert_text((40,y),value);doc.save(pdf)
        d=new_template('waybill_one',f'Layout {i}','BL / SWB')
        d['fields']=[{'name':'Shipper','regions':[[0,.05,(y-20)/800,.45,(y+10)/800]]}]
        d['validation']=passed_record(validate_sample(pdf,d,{'Shipper':value},tmp_path/f'p{i}.pdf'),d,True)
        data['drafts'].append(d)
    a,b=data['drafts'];path=tmp_path/'catalog.json'
    data['active_templates']={a['profile']:{'id':a['id'],'proof':proof_digest(a)}}
    write_catalog(path,data)
    active=commit_catalog(path,data,set_active(data,b['id']),'publish')
    assert all(is_active(read_catalog(path),d) for d in (a,b))
    for d,pdf,value in zip((a,b),pdfs,('COMPANY ABC','COMPANY XYZ')):
        assert [t['id'] for t in compatible_templates(d['profile'],pdf,['Shipper'],path)]==[d['id']]
        assert override_records(d,d['profile'],pdf,['Shipper'])['Shipper']['text']==value
    unknown=tmp_path/'unknown.pdf'
    with fitz.open() as doc:
        doc.new_page(width=600,height=800).insert_text((40,350),'NEW COMPANY');doc.save(unknown)
    assert compatible_templates(a['profile'],unknown,['Shipper'],path)==[]
    off=commit_catalog(path,active,set_active(active,a['id'],False),'deactivate')
    assert not is_active(off,a) and is_active(off,b)
    assert any(e['action']=='deactivate' and e['snapshot']['id']==a['id'] for e in off['history'])

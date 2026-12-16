import copy
import pytest
import pymupdf as fitz
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_validation import validate_sample, passed_record
from docmatch_app.templates.selective_validation import reusable_references

def test_reference_reuse(tmp_path):
    pdf=tmp_path/'sample.pdf'
    with fitz.open() as doc:
        doc.new_page(width=600,height=800).insert_text((40,120),'COMPANY ABC');doc.save(pdf)
    d=new_template('waybill_one','ONE','BL / SWB');d['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    refs={'Shipper':'COMPANY ABC'}
    d['validation']=passed_record(validate_sample(pdf,d,refs,tmp_path/'preview.pdf'),d,True)
    candidate=copy.deepcopy(d);candidate['annotation_layouts']={}
    assert reusable_references(d,candidate,pdf)==refs
    candidate['fields'][0]['regions'][0][1]=.06
    with pytest.raises(ValueError):reusable_references(d,candidate,pdf)
    candidate=copy.deepcopy(d);other=tmp_path/'other.pdf';other.write_bytes(b'changed')
    with pytest.raises(ValueError):reusable_references(d,candidate,other)
    d['validation'].pop('references')
    with pytest.raises(ValueError):reusable_references(d,candidate,pdf)

import pymupdf as fitz
import pytest
from docmatch_app.templates.stage2_sync import stage2_hints, template_candidate, stage2_status
from docmatch_app.templates.template_validation import file_hash
from docmatch_app.templates.comparison_settings import default_rule


def test_bound_region_and_snapshot(tmp_path):
    p=tmp_path/'sample.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=800);page.insert_text((40,120),'ACTUAL VALUE');d.save(p)
    t={'fields':[{'name':'Shipper','regions':[[0,.05,.12,.5,.17]]}], 'validation':{'sample_sha256':file_hash(p)}}
    hints=stage2_hints(t,p,['Shipper'],{'Shipper':{}})
    t['fields'][0]['regions'][0][1]=.9
    with fitz.open(p) as d:
        c=template_candidate(d,hints['Shipper'],lambda page,rect,profile:page.get_textbox(rect),'')[0]
        assert c['extraction']=='ACTUAL VALUE'
    p.write_bytes(p.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='berubah'):stage2_hints(t,p,['Shipper'],{})


def test_rule_and_multi_region():
    hint={'template_rule':default_rule('Shipper')}
    assert stage2_status('Shipper',hint,'ABC','ABC')=='MATCH'
    assert stage2_status('Shipper',hint,'ABC','XYZ')=='MISMATCH'
    assert stage2_status('Shipper',hint,'','')=='PERLU_VERIFIKASI'
    assert template_candidate(None,{'template_regions':[[0,0,0,1,1]]*2},None,'')==[]

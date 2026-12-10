import pymupdf as fitz
from docmatch_app.core.extraction.extraction_validation import validate_extraction
from docmatch_app.core.extraction.visual_field_engine import test_field as read


def test_native_format_and_gate():
    with fitz.open() as d:
        p=d.new_page(); p.insert_text((30,40),'MSCU123456O')
        r=read(d,'custom',[[0,0,0,1,1]],parameter='Container Number')
        assert r['read'] and r['validation']['status']=='review'
        assert r['validation']['reasons']==['container_format_review']
        assert not r['validation']['production_allowed']
        assert read(d,'custom',[[0,0,0,1,1]])['validation']['status']=='candidate'


def test_ocr_never_promoted():
    r=dict(region_id=1,page=0,text='CARGO',status='ocr_review',confidence=99,coordinate_status='complete',ocr_words=[dict(word='CARGO',page=0,rect=fitz.Rect(1,1,20,10),confidence=99)])
    result=dict(text='CARGO',regions=[r])
    assert validate_extraction(result)['regions'][0]['reasons']==['source_requires_review']
    r['ocr_words'][0]['confidence']=float('nan');r['coordinate_status']='incomplete'
    assert 'ocr_word_below_threshold_or_invalid' in validate_extraction(result)['regions'][0]['reasons']
    assert 'incomplete_geometry' in validate_extraction(result)['regions'][0]['reasons']


def test_partial_and_empty():
    with fitz.open() as d:
        p=d.new_page();p.insert_text((30,40),'VALUE')
        assert read(d,'custom',[])['validation']['status']=='unavailable'
        assert read(d,'custom',[[0,0,0,1,1],[1,0,0,1,1]])['validation']['status']=='review'

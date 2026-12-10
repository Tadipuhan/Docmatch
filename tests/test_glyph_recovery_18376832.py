import pymupdf as fitz
from docmatch_app.core.extraction import glyph_recovery as g
from docmatch_app.core.extraction.visual_field_engine import test_field as read_field

def test_hash_conflict(monkeypatch):
    digest=g.glyph_hash(b'example')
    monkeypatch.setattr(g,'GSL',{digest:'A'})
    monkeypatch.setattr(g,'MSC',{digest:'B'})
    monkeypatch.setattr(g,'EVERGREEN',{})
    assert g.verified_character(b'example')==g.UNKNOWN
    monkeypatch.setattr(g,'MSC',{digest:'A'})
    assert g.verified_character(b'example')=='A'
    assert g.verified_character(b'unknown')==g.UNKNOWN

def test_review_gate():
    with fitz.open() as d:
        d.new_page(width=300,height=300)
        words=[dict(word='ABC',rect=fitz.Rect(10,10,30,20),page=0)]
        result=read_field(d,'custom',[[0,0,0,1,1]],{0:(words,'Universal Type3 (review)')})
        assert result['text']=='ABC' and not result['read']
        assert result['regions'][0]['status']=='unverified_glyph'
        words[0]['word']=g.UNKNOWN
        result=read_field(d,'custom',[[0,0,0,1,1]],{0:(words,'Universal Type3 (review)')})
        assert result['regions'][0]['detection']['recommended_route']=='regional_ocr'

def test_native_coordinates():
    with fitz.open() as d:
        p=d.new_page();p.insert_text((20,40),'HELLO')
        words=g.recover_words(p)
        assert words[0]['word']=='HELLO' and words[0]['rect'].contains(fitz.Point(25,35))

import pymupdf as fitz
from docmatch_app.core.extraction.extraction_cache import ExtractionCache
from docmatch_app.core.extraction.visual_field_engine import test_field as read
from docmatch_app.ocr import universal_region


def test_lru_and_copy():
    c=ExtractionCache(2,4096)
    a=c.get_or_compute('a',lambda:[1]);a.append(2)
    assert c.get_or_compute('a',lambda:None)==[1]
    c.get_or_compute('b',lambda:[2]);c.get_or_compute('c',lambda:[3])
    assert 'a' not in c.entries
    c.get_or_compute('huge',lambda:'x'*5000)
    assert 'huge' not in c.entries
    c.get_or_compute('empty',lambda:None);assert 'empty' not in c.entries


def test_document_profile_isolation():
    c=ExtractionCache()
    with fitz.open() as a, fitz.open() as b:
        for d,t in [(a,'FIRST'),(b,'SECOND')]:d.new_page().insert_text((20,40),t)
        region=[[0,0,0,1,1]]
        assert read(a,'custom',region,c)['text']=='FIRST'
        assert read(a,'custom',region,c)['cache_stats']['hits']==2
        assert read(b,'custom',region,c)['text']=='SECOND'
        assert read(b,'other',region,c)['cache_stats']['hits']==0


def test_ocr_reuse_and_region_change(monkeypatch):
    calls=[]
    def fake(page,rect):
        calls.append(tuple(rect));return dict(text='ABC',confidence=95)
    monkeypatch.setattr(universal_region,'read_candidate',fake)
    with fitz.open() as d:
        p=d.new_page();p.insert_image(p.rect,pixmap=fitz.Pixmap(fitz.csGRAY,fitz.IRect(0,0,20,20),False))
        c=ExtractionCache();r=[[0,0,0,1,1]]
        a=read(d,'custom',r,c,regional_ocr=True);b=read(d,'custom',r,c,regional_ocr=True)
        assert len(calls)==1 and a['validation']==b['validation'] and not b['read']
        read(d,'custom',[[0,0,0,.9,1]],c,regional_ocr=True);assert len(calls)==2
        read(d,'custom',r,c,regional_ocr=False);assert len(calls)==2

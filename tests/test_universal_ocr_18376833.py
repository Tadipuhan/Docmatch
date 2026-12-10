import pytest
import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import test_field as read_field
from docmatch_app.ocr import universal_region as ocr
from docmatch_app.ocr.gsl_ocr import tesseract_path, OCRError

@pytest.fixture
def scan():
    with fitz.open() as source, fitz.open() as doc:
        p=source.new_page(width=300,height=200)
        p.insert_text((25,60),'CARGO 550',fontsize=24)
        p.insert_text((25,150),'OUTSIDE 999',fontsize=24)
        pix=p.get_pixmap(matrix=fitz.Matrix(3,3))
        q=doc.new_page(width=300,height=200);q.insert_image(q.rect,pixmap=pix)
        yield doc

def test_actual_scan(scan):
    try: tesseract_path()
    except OCRError: pytest.skip('Tesseract missing')
    r=read_field(scan,'custom',[[0,0,0,1,.5]],regional_ocr=True)
    assert r['text']=='CARGO 550',r
    assert not r['read'] and not r['words']
    assert r['regions'][0]['status']=='ocr_review'
    assert r['regions'][0]['confidence']>0

def test_default_and_missing_runtime(scan,monkeypatch):
    def fail(*args): raise OCRError('runtime missing')
    monkeypatch.setattr(ocr,'read_candidate',fail)
    assert read_field(scan,'custom',[[0,0,0,1,.5]])['regions'][0]['status']=='empty'
    r=read_field(scan,'custom',[[0,0,0,1,.5]],regional_ocr=True)
    assert r['regions'][0]['status']=='ocr_unavailable' and not r['read']

def test_native_priority(monkeypatch):
    def fail(*args): pytest.fail('unexpected OCR')
    monkeypatch.setattr(ocr,'read_candidate',fail)
    with fitz.open() as d:
        p=d.new_page();p.insert_text((20,40),'HELLO')
        assert read_field(d,'custom',[[0,0,0,1,1]],regional_ocr=True)['read']

def test_glyph_fallback(monkeypatch):
    monkeypatch.setattr(ocr,'read_candidate',lambda *a:dict(text='ABC',confidence=90))
    with fitz.open() as d:
        d.new_page();words=[dict(word='A\ufffdC',rect=fitz.Rect(10,10,30,20),page=0)]
        r=read_field(d,'custom',[[0,0,0,1,1]],{0:(words,'Universal Type3 (review)')},regional_ocr=True)
        assert r['text']=='ABC' and not r['read'] and r['regions'][0]['native_candidate']=='A\ufffdC'

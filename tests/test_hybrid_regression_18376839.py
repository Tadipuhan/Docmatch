"""Cross-module regression: real raster OCR, native text, cache and safety."""
import pytest
import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import test_field as read
from docmatch_app.core.extraction.extraction_cache import ExtractionCache
from docmatch_app.ocr.gsl_ocr import tesseract_path, OCRError


def test_hybrid_roundtrip():
    try: tesseract_path()
    except OCRError: pytest.skip('Tesseract missing')
    with fitz.open() as d, fitz.open() as s:
        d.new_page(width=300,height=200).insert_text((25,60),'550 CARTONS',fontsize=24)
        p=s.new_page(width=300,height=200)
        p.insert_text((25,60),'CARGO 550',fontsize=24)
        p.insert_text((25,150),'OUTSIDE 999',fontsize=24)
        q=d.new_page(width=300,height=200);q.insert_image(q.rect,pixmap=p.get_pixmap(matrix=fitz.Matrix(3,3)))
        before=d.tobytes(no_new_id=True); c=ExtractionCache()
        regions=[[0,0,0,1,.5],[1,0,0,1,.5]]
        a=read(d,'custom',regions,c,regional_ocr=True)
        b=read(d,'custom',regions,c,regional_ocr=True)
        assert a['text']==b['text']=='550 CARTONS\nCARGO 550'
        assert a['validation']==b['validation'] and not b['read']
        assert b['validation']['production_allowed'] is False
        assert b['regions'][1]['status']=='ocr_review'
        assert b['cache_stats']['hits']>=5
        for w in b['regions'][1]['ocr_words']:
            assert fitz.Rect(0,0,300,100).contains(fitz.Rect(w['rect']))
        assert b['regions'][1]['ocr_words']
        assert d.tobytes(no_new_id=True)==before
        assert read(d,'custom',regions,c,regional_ocr=False)['regions'][1]['status']=='empty'

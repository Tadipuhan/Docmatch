from PIL import Image, ImageDraw
import pymupdf as fitz
from docmatch_app.ocr.adaptive_preprocessing import raster_plan, enhance
from docmatch_app.ocr import universal_region as ocr


def test_plan():
    assert raster_plan(200,20)==(400,7)
    assert raster_plan(200,100)==(300,6)
    dpi,_=raster_plan(1000,1000)
    assert dpi<300


def test_contrast_geometry():
    im=Image.new('L',(100,100),180)
    ImageDraw.Draw(im).rectangle((10,10,50,50),fill=100)
    out=enhance(im)
    assert out.size==im.size and out.getextrema()==(0,255)
    assert enhance(out) is None


def test_high_confidence_no_retry(monkeypatch):
    monkeypatch.setattr(ocr,'tesseract_path',lambda:'fake')
    calls=[]
    def read(*a):
        calls.append(a);return dict(text='ABC',confidence=95)
    monkeypatch.setattr(ocr,'_ocr_one',read)
    with fitz.open() as d:
        p=d.new_page(); r=ocr.read_candidate(p,fitz.Rect(0,0,200,20))
    assert len(calls)==1 and r['variant']=='grayscale' and r['dpi']==400


def test_retry(monkeypatch):
    monkeypatch.setattr(ocr,'tesseract_path',lambda:'fake')
    responses=iter([dict(text='A8C',confidence=50),dict(text='ABC',confidence=90)])
    monkeypatch.setattr(ocr,'_ocr_one',lambda *a:next(responses))
    monkeypatch.setattr(ocr,'enhance',lambda im:im.copy())
    with fitz.open() as d:
        p=d.new_page();r=ocr.read_candidate(p,fitz.Rect(0,0,200,80))
    assert r['text']=='ABC' and r['variant']=='adaptive_contrast'

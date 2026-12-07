import pymupdf as fitz
from docmatch_app.documents.references import flexible_reference as f
from docmatch_app.ocr import gsl_ocr as o
from types import SimpleNamespace

def make_pdf(path, value):
    with fitz.open() as d:
        p=d.new_page()
        p.insert_text((50,50), "Booking Number: "+value)
        d.save(path)

def test_native_cache_and_invalidation(tmp_path, monkeypatch):
    path=tmp_path/"a.pdf"
    make_pdf(path,"ABC123")
    f._CACHE.clear()
    original=f._extract_flexible
    calls=[]
    def wrapped(*a, **kw):
        calls.append(1)
        return original(*a, **kw)
    monkeypatch.setattr(f,"_extract_flexible",wrapped)
    fields=["Booking Number"]
    a=f.extract_flexible(path,fields,True)
    assert a["Booking Number"]["valid"]
    b=f.extract_flexible(path,fields,True)
    assert a==b and len(calls)==1
    a["Booking Number"]["text"]="changed"
    assert f.extract_flexible(path,fields,True)==b
    path.unlink()
    make_pdf(path,"XYZ456")
    c=f.extract_flexible(path,fields,True)
    assert c!=b and len(calls)==2
    f.extract_flexible(path,fields,False)
    assert len(calls)==3

def test_ocr_cache_page_remap(tmp_path, monkeypatch):
    exe=tmp_path/"tesseract"
    exe.write_bytes(b"exe")
    data=tmp_path/"tessdata"
    data.mkdir()
    model=data/"eng.traineddata"
    model.write_bytes(b"model")
    monkeypatch.setattr(o,"tesseract_path",lambda:str(exe))
    calls=[]
    def run(*a,**kw):
        calls.append(1)
        return SimpleNamespace(returncode=0,stdout=b"left\ttop\twidth\theight\tconf\ttext\n10\t20\t30\t40\t90\tABC\n",stderr=b"")
    monkeypatch.setattr(o.subprocess,"run",run)
    o._OCR_CACHE.clear()
    with fitz.open() as d:
        d.new_page(width=100,height=100)
        d.new_page(width=100,height=100)
        a=o.PageOCR(d,72).words(0)
        b=o.PageOCR(d,72).words(1)
        assert len(calls)==1 and a[0]["page"]==0 and b[0]["page"]==1
        b[0]["word"]="changed"
        assert o.PageOCR(d,72).words(1)[0]["word"]=="ABC"
        model.write_bytes(b"new model")
        o.PageOCR(d,72).words(0)
        assert len(calls)==2

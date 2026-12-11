import pymupdf as fitz
import pytest
from docmatch_app.templates import template_integration as ti

def setup_pdf(tmp_path, monkeypatch, raster=False):
    path=tmp_path/"sample.pdf"
    with fitz.open() as doc, fitz.open() as source:
        page=source.new_page(width=300,height=200)
        page.insert_text((25,60),"CARGO 550",fontsize=24)
        page.insert_text((25,150),"OUTSIDE 999",fontsize=24)
        if raster:
            doc.new_page(width=300,height=200).insert_image(page.rect,pixmap=page.get_pixmap(matrix=fitz.Matrix(3,3)))
        else:
            doc.insert_pdf(source)
        doc.save(path)
    template={"profile":"waybill_gsl","validation":{"sample_sha256":ti.file_hash(path)},"fields":[{"name":"Main - Cargo Description","regions":[[0,0,0,1,.5]]}]}
    monkeypatch.setattr(ti,"check_template",lambda *args:template)
    return path,template

def test_native_production(tmp_path,monkeypatch):
    p,t=setup_pdf(tmp_path,monkeypatch)
    before=p.read_bytes()
    r=ti.override_records(t,t["profile"],p,["Main - Cargo Description"])["Main - Cargo Description"]
    assert r["valid"] and r["text"]=="CARGO 550" and r["words"]
    assert r["instances"][0]["region_id"]==1
    assert p.read_bytes()==before

def test_raster_review_production(tmp_path,monkeypatch):
    p,t=setup_pdf(tmp_path,monkeypatch,True)
    from docmatch_app.ocr import universal_region
    monkeypatch.setattr(universal_region,"read_candidate",lambda *a:dict(text="CARGO 550",confidence=99,mapped_words=[dict(word="CARGO",rect=[25,35,105,65],page=0,confidence=99),dict(word="550",rect=[110,35,160,65],page=0,confidence=99)],coordinate_status="complete"))
    before=p.read_bytes()
    r=ti.override_records(t,t["profile"],p,["Main - Cargo Description"])["Main - Cargo Description"]
    assert not r["valid"] and not r["words"] and r["text"]=="CARGO 550"
    assert r["instances"][0]["status"]=="ocr_review"
    assert p.read_bytes()==before

def test_missing_runtime_review(tmp_path,monkeypatch):
    p,t=setup_pdf(tmp_path,monkeypatch,True)
    from docmatch_app.ocr import universal_region
    def fail(*a):raise universal_region.OCRError("runtime unavailable")
    monkeypatch.setattr(universal_region,"read_candidate",fail)
    r=ti.override_records(t,t["profile"],p,["Main - Cargo Description"])["Main - Cargo Description"]
    assert not r["valid"] and not r["words"]
    assert r["instances"][0]["status"]=="ocr_unavailable"

def test_real_ocr_production(tmp_path,monkeypatch):
    from docmatch_app.ocr.gsl_ocr import tesseract_path, OCRError
    try: tesseract_path()
    except OCRError: pytest.skip("Tesseract unavailable")
    p,t=setup_pdf(tmp_path,monkeypatch,True)
    r=ti.override_records(t,t["profile"],p,["Main - Cargo Description"])["Main - Cargo Description"]
    assert r["text"]=="CARGO 550" and not r["valid"] and not r["words"]

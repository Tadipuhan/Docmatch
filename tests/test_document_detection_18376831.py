import pymupdf as fitz
from docmatch_app.core.extraction.document_detection import classify_region,classify_document,suspect_text
from docmatch_app.core.extraction.visual_field_engine import test_field as read_field

def test_mixed_regions():
    with fitz.open() as d:
        p=d.new_page(width=300,height=300)
        p.insert_text((20,40),"HELLO")
        pix=fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,20,20),False)
        pix.clear_with(180)
        p.insert_image(fitz.Rect(10,100,200,200),pixmap=pix)
        assert classify_region(p)["kind"]=="mixed"
        assert classify_region(p,fitz.Rect(0,0,100,60))["kind"]=="digital"
        assert classify_region(p,fitz.Rect(10,100,200,200))["kind"]=="image_only"
        assert classify_region(p,fitz.Rect(220,220,290,290))["kind"]=="no_text_evidence"
        result=read_field(d,"custom",[[0,0,0,1/3,.2],[0,0,1/3,2/3,2/3]])
        assert result["regions"][0]["status"]=="read"
        assert result["regions"][1]["status"]=="empty"
        assert result["regions"][1]["detection"]["recommended_route"]=="regional_ocr"
        assert not result["read"]
        d.new_page(width=300,height=300)
        assert classify_document(d)["kind"]=="mixed_pages"

def test_suspect():
    assert suspect_text("\\ufffd") is False
    assert suspect_text(chr(0xfffd))
    assert suspect_text(chr(0xe001))
    assert not suspect_text("JAKARTA, INDONESIA")

def test_type3_evidence_not_proof():
    with fitz.open() as d:
        p=d.new_page()
        assert classify_region(p,evidence=([( (10,10,30,20),"ABC")],[],True))["recommended_route"]=="native_review"
        assert classify_region(p,evidence=([( (10,10,30,20),chr(0xfffd))],[],True))["recommended_route"]=="glyph_or_ocr"

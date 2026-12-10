import pymupdf as fitz
import pytest
from docmatch_app.ocr.coordinate_mapping import map_words
from docmatch_app.ocr import universal_region as ocr

@pytest.mark.parametrize("dpi",[300,400])
def test_mapping(dpi):
    c=dict(words=2,word_boxes=[dict(word="ABC",pixel_rect=(10,20,40,50),confidence=95),dict(word="BAD",pixel_rect=(-1,0,4,5),confidence=90)])
    r=map_words(c,origin=(100,200),size=(100,100),dpi=dpi,clip=fitz.Rect(0,0,200,200),page_no=2)
    assert r["coordinate_status"]=="incomplete"
    assert tuple(r["mapped_words"][0]["rect"])==pytest.approx(tuple(v*72/dpi for v in (110,220,140,250)))
    assert r["mapped_words"][0]["page"]==2

def test_actual_ocr_cropbox():
    import shutil
    if not shutil.which("tesseract"): pytest.skip("runtime unavailable")
    from PIL import Image,ImageDraw,ImageFont
    import io
    im=Image.new("L",(800,200),255)
    ImageDraw.Draw(im).text((40,40),"CARGO 550",font=ImageFont.truetype("DejaVuSans.ttf",65),fill=0)
    b=io.BytesIO();im.save(b,format="PNG")
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        p.set_cropbox(fitz.Rect(20,30,580,770))
        p.insert_image(fitz.Rect(70,100,470,200),stream=b.getvalue())
        r=ocr.read_candidate(p,fitz.Rect(65.3,95.7,475,205))
        assert r["text"]=="CARGO 550"
        assert r["coordinate_status"]=="complete"
        assert all(85 < x["rect"].x0 < x["rect"].x1 < 300 and 115 < x["rect"].y0 < x["rect"].y1 < 170 for x in r["mapped_words"])

def test_rotation_rejected():
    with fitz.open() as d:
        p=d.new_page();p.set_rotation(90)
        with pytest.raises(ValueError):ocr.read_candidate(p,p.rect)

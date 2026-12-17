import pymupdf as fitz
from docmatch_app.ui.template_studio.drag_geometry import hit_region
from docmatch_app.core.extraction.visual_field_engine import moved_rect, normalize_rect

def test_hit_exact_region_and_corner():
    a=(fitz.Rect(10,10,80,80),0,0); b=(fitz.Rect(20,20,40,40),0,1)
    assert hit_region(fitz.Point(30,30),[a,b],None,3)==b
    assert hit_region(fitz.Point(9,9),[a,b],a,3)==a
    assert hit_region(fitz.Point(100,100),[a,b],a,3) is None

def test_move_boundary():
    r=moved_rect(fitz.Rect(10,10,30,30),100,-100,100,100)
    assert normalize_rect(0,r,100,100)==[0,.8,0,1,.2]

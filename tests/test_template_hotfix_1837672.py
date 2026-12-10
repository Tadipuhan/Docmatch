import pymupdf as fitz
from docmatch_app.annotations.annotation_layout_engine import plan_layout
from docmatch_app.templates.annotation_settings import default_settings

def test_explicit_side_beats_distance():
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        a=fitz.Rect(250,250,350,280)
        g=dict(field='Shipper',anchor=a,text='Test',numbers=[1])
        cfg=default_settings('Shipper');cfg.update(side='left',width=100,height=50,priority=False)
        boxes,_=plan_layout(p,[g],{'Shipper':cfg},[fitz.Rect(130,100,249,400)])
        assert boxes[0].rect.x1<=a.x0

def test_impossible_side_falls_back_safely():
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        a=fitz.Rect(10,80,150,120)
        g=dict(field='Shipper',anchor=a,text='Test',numbers=[1])
        cfg=default_settings('Shipper');cfg.update(side='left',width=100)
        boxes,_=plan_layout(p,[g],{'Shipper':cfg})
        assert not boxes[0].rect.intersects(a)
        assert p.rect.contains(boxes[0].rect)

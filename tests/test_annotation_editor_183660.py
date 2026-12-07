import copy
from pathlib import Path
import pytest
import pymupdf as fitz
from docmatch_app.templates.annotation_settings import default_settings,validate_settings
from docmatch_app.annotations.annotation_layout_engine import plan_layout,configured_leader
from docmatch_app.templates.template_catalog import default_catalog,duplicate_template,empty_catalog,read_catalog,write_catalog

@pytest.mark.parametrize('side',['right','left','top','bottom'])
def test_position_gap_dimensions(side):
    with fitz.open() as d:
        p=d.new_page(width=600,height=800);a=fitz.Rect(200,250,300,270)
        g=dict(field='Shipper',anchor=a,text='Example note',numbers=[1])
        c=default_settings('Shipper');c.update(side=side,gap=7,width=120,height=55,font_size=7.25)
        boxes,h=plan_layout(p,[g],{'Shipper':c});b=boxes[0]
        assert b.rect.width==120 and b.rect.height==55 and b.font_size==7.25 and h==800
        assert {'right':b.rect.x0-a.x1,'left':a.x0-b.rect.x1,'top':a.y0-b.rect.y1,'bottom':b.rect.y0-a.y1}[side]==7
        assert configured_leader(b,[],[])

def test_priority_and_collision():
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        gs=[dict(field='Cargo Description',anchor=fitz.Rect(50,200,200,230),text='test',numbers=[2]),dict(field='Shipper',anchor=fitz.Rect(50,240,200,270),text='test',numbers=[1])]
        boxes,_=plan_layout(p,gs,{})
        assert boxes[0].group['field']=='Shipper'
        assert all(not b.rect.intersects(g['anchor']) for b in boxes for g in gs)
        assert not boxes[0].rect.intersects(boxes[1].rect)
        cfg=default_settings('Shipper');cfg['leader']='marker'
        b=plan_layout(p,[gs[1]],{'Shipper':cfg})[0][0];assert configured_leader(b,[],[])==[]

@pytest.mark.parametrize('key,value',[('font_size',0),('width',float('nan')),('priority',1),('side','else'),('height',5),('gap',-1),('leader','else')])
def test_invalid(key,value):
    c=default_settings('Shipper');c[key]=value
    with pytest.raises(ValueError):validate_settings(c)

def test_roundtrip_and_reset(tmp_path):
    d=duplicate_template(default_catalog()[0]);data=empty_catalog();data['drafts'].append(d);p=tmp_path/'catalog.json';write_catalog(p,data);assert read_catalog(p)==data
    d['annotation_layouts']={'Shipper':default_settings('Shipper')};write_catalog(p,data);assert read_catalog(p)==data
    clone=duplicate_template(d);clone['annotation_layouts']['Shipper']['gap']=8;assert d['annotation_layouts']['Shipper']['gap']==3
    before=p.read_bytes();d['annotation_layouts']['unknown']=default_settings('unknown')
    with pytest.raises(ValueError):write_catalog(p,data)
    assert p.read_bytes()==before

def test_real_preview(tmp_path):
    from docmatch_app.services.annotation_preview import render_preview
    p=Path('/mnt/data/SWB 26BY2MY1A (DRAFT).pdf')
    if not p.exists():pytest.skip('Optional real sample')
    before=p.read_bytes();t=next(t for t in default_catalog() if t['id']=='evg-type3');cfg=default_settings('Shipper');cfg.update(width=125,font_size=7)
    out=tmp_path/'preview.pdf';r=render_preview(p,t,{'Shipper':cfg},'Shipper',True,'Test note',out)
    assert r['boxes']>5 and r['overflow']==0 and p.read_bytes()==before
    boxes=r['placements'];assert all(not fitz.Rect(a['rect']).intersects(fitz.Rect(b['rect'])) for i,a in enumerate(boxes) for b in boxes[i+1:] if a['page']==b['page'])
    assert next(b for b in boxes if b['field']=='Shipper')['font_size']==7
    with fitz.open(out) as d:assert 'SIMULASI' in d[0].get_text()

def test_qt_editor_smoke(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.annotation_editor import AnnotationEditor
    app=QApplication.instance() or QApplication([]);ui=AnnotationEditor(None,duplicate_template(default_catalog()[0]));ui.show();app.processEvents()
    try:
        ui.field.setCurrentText('Shipper');ui.gap.setValue(9);assert ui.layouts['Shipper']['gap']==9;ui.reset_field();assert 'Shipper' not in ui.layouts
    finally:ui.reject()

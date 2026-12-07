from pathlib import Path
import copy
import pytest
import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import normalize_rect,page_rect,moved_rect,test_field as read_field,validate_pdf
from docmatch_app.templates.template_catalog import default_catalog,duplicate_template,empty_catalog,read_catalog,write_catalog


def sample():
    d=fitz.open();p=d.new_page(width=600,height=800)
    p.insert_text((40,60),'SHIPPER');p.insert_text((40,90),'COMPANY ABC');p.insert_text((40,110),'ADDRESS ONE');p.insert_text((320,90),'BOOKING 123')
    p=d.new_page(width=300,height=400);p.insert_text((40,90),'CONTINUATION');return d


def test_roundtrip_normalized_and_scale():
    r=normalize_rect(0,(200,160,40,80),600,800)
    assert r==[0,40/600,80/800,200/600,160/800]
    assert page_rect(r,1200,1600)==fitz.Rect(80,160,400,320)
    assert normalize_rect(0,(-5,20,30,60),600,800)[1]==0
    assert moved_rect(fitz.Rect(40,80,200,160),-100,900,600,800)==fitz.Rect(0,720,160,800)
    with pytest.raises(ValueError):normalize_rect(0,(10,10,10,20),600,800)


def test_selection_controls_text_and_multipage():
    with sample() as d:
        validate_pdf(d);r=normalize_rect(0,(30,74,180,120),600,800);r2=normalize_rect(1,(30,70,150,100),300,400)
        result=read_field(d,'waybill_one',[r,r2,r]);assert result['read'];assert result['text']=='COMPANY ABC\nADDRESS ONE\nCONTINUATION'
        other=normalize_rect(0,(300,70,500,105),600,800);assert read_field(d,'waybill_one',[other])['text']=='BOOKING 123'
        assert not read_field(d,'waybill_one',[])['read'];assert read_field(d,'waybill_one',[[9,.1,.1,.4,.4]])['regions'][0]['status']=='missing_page'
        assert read_field(d,'waybill_one',[[0,.7,.7,.9,.9]])['regions'][0]['status']=='empty'
        d[0].set_rotation(90)
        with pytest.raises(ValueError):validate_pdf(d)


def test_unknown_glyph():
    with sample() as d:
        cache={0:([{'word':'AB\ufffd','rect':fitz.Rect(40,80,60,90),'page':0}],'Type3')}
        r=read_field(d,'waybill_one',[[0,0,0,.5,.5]],cache)
        assert not r['read'] and r['regions'][0]['status']=='unknown_glyph'


def test_save_draft_only(tmp_path):
    base=default_catalog()[0];orig=copy.deepcopy(base);draft=duplicate_template(base);draft['fields'][0]['regions']=[[0,.1,.1,.2,.2],[1,.3,.3,.4,.4]]
    data=empty_catalog();data['drafts']=[draft];p=tmp_path/'catalog.json';write_catalog(p,data)
    assert read_catalog(p)==data and base==orig


@pytest.mark.parametrize('name,variant,method',[('SWB 26BY2MY1A (DRAFT).pdf','evg-type3','Evergreen Type3'),('SWB_26BY8ZA1A (DRAFT).pdf','msc-type3','MSC Type3'),('ANL_DRAFT SWB 26BX3AL1A.pdf','anl-standard','Native text')])
def test_actual_pdf(name,variant,method):
    p=Path('/mnt/data')/name
    if not p.exists():pytest.skip('optional sample')
    before=p.read_bytes();t=next(t for t in default_catalog() if t['id']==variant);f=next(f for f in t['fields'] if f['name']=='Shipper')
    with fitz.open(p) as d:
        validate_pdf(d);r=read_field(d,t['profile'],f['regions']);assert r['read'] and 'SURYACIPTA' in r['text'];assert r['regions'][0]['method']==method
    assert p.read_bytes()==before


def test_qt_canvas_smoke(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.visual_field_editor import VisualFieldEditor
    app=QApplication.instance() or QApplication([]);t=duplicate_template(default_catalog()[0]);ui=VisualFieldEditor(None,t);ui.doc=sample();ui.draw_page();ui.show();app.processEvents()
    try:
        ui.on_region(('draw',fitz.Rect(30,74,180,120)));assert len(ui.current())==len(t['fields'][0]['regions'])+1
        ui.on_region(('move',fitz.Rect(35,74,185,120)));assert ui.current()[-1][1]==35/600
        ui.zoom_changed('150%');assert ui.current()[-1][1]==35/600
        ui.run_test();assert not ui.grab().isNull();assert t['fields']!=ui.fields
    finally:ui.reject()

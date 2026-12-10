import pymupdf as fitz
import pytest
from docmatch_app.annotations.annotation_layout_engine import plan_layout
from docmatch_app.templates.annotation_settings import default_settings,validate_settings
from docmatch_app.services.validation_worker import main
import json

def test_manual_offset():
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        a=fitz.Rect(250,250,350,280)
        g=dict(field='Shipper',anchor=a,text='Test',numbers=[1])
        cfg=default_settings('Shipper');cfg['manual_offset']=[-150,100]
        boxes,_=plan_layout(p,[g],{'Shipper':cfg})
        assert boxes[0].rect.tl==fitz.Point(100,350)
        cfg['manual_offset']=[0,0]
        boxes,_=plan_layout(p,[g],{'Shipper':cfg})
        assert boxes[0].rect.tl==a.tl
        assert boxes[0].rect.intersects(a)
        cfg["manual_offset"]=[-1000,1000]
        boxes,_=plan_layout(p,[g],{"Shipper":cfg})
        assert boxes[0].rect.x0==6 and boxes[0].rect.y1<=794.001

def test_invalid_offset():
    cfg=default_settings('Shipper');cfg['manual_offset']=[float('nan'),0]
    with pytest.raises(ValueError):validate_settings(cfg)

def test_worker_error(tmp_path):
    req=tmp_path/'request.json';res=tmp_path/'response.json'
    req.write_text(json.dumps(['missing.pdf',{}, {},str(tmp_path/'preview.pdf')]))
    main(req,res)
    assert json.loads(res.read_text())['ok'] is False

def test_worker_subprocess(tmp_path):
    import subprocess,sys
    from docmatch_app.templates.template_catalog import duplicate_template,default_catalog
    source=tmp_path/'source.pdf'
    with fitz.open() as d:
        p=d.new_page(width=600,height=800);p.insert_text((40,120),'COMPANY ABC');d.save(source)
    t=duplicate_template(next(t for t in default_catalog() if t['id']=='one-standard'))
    t['fields']=[{'name':'Shipper','regions':[[0,.05,.12,.35,.17]]}]
    req=tmp_path/'request.json';res=tmp_path/'response.json'
    req.write_text(json.dumps([str(source),t,{},str(tmp_path/'preview.pdf')]))
    subprocess.run([sys.executable,'-c','from docmatch_app.services.validation_worker import main; import sys; main(*sys.argv[1:])',str(req),str(res)],check=True,timeout=30)
    data=json.loads(res.read_text());assert data['ok'] and data['report']['reviews']==1

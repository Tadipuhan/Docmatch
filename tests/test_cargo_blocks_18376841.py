import pymupdf as fitz
import pytest
from docmatch_app.services.annotation_preview import render_preview
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_integration import select_override_fields
from docmatch_app.carriers.custom.custom_shipping import profile_id

@pytest.mark.parametrize('mode,count',[('single',1),('grouped',1),('individual',3)])
def test_broad_cargo(tmp_path,mode,count):
    p=tmp_path/'source.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=800)
        for y,text in [(120,'550 CARTONS'),(300,'HS CODE 4011'),(500,'INDONESIA')]:page.insert_text((40,y),text)
        d.save(p)
    t=select_override_fields(new_template(profile_id('New Ocean'),'Standard','BL / SWB',shipping_line='New Ocean'),['Cargo Description'])
    t['fields'][0]['regions']=[[0,.05,.1,.5,.7]]
    before=p.read_bytes()
    r=render_preview(p,t,{},'Cargo Description',True,'',tmp_path/'out.pdf',annotation_mode=mode)
    assert r['boxes']==count
    assert p.read_bytes()==before
    if mode=='individual':
        assert len({q['key'] for q in r['placements']})==3
        assert sorted(q['block_id'] for q in r['placements'])==[1,2,3]
        assert all(sum(x in q['text'] for x in ['550 CARTONS','HS CODE 4011','INDONESIA'])==1 for q in r['placements'])

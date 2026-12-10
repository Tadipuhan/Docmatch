import pymupdf as fitz
import pytest
from docmatch_app.services.annotation_preview import render_preview
from docmatch_app.carriers.custom.custom_shipping import profile_id
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_integration import select_override_fields

@pytest.mark.parametrize('mode,count',[('single',2),('grouped',2),('individual',3)])
def test_multi(tmp_path,mode,count):
    p=tmp_path/'source.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=800)
        page.insert_text((40,120),'550 CARTONS');page.insert_text((40,300),'HS CODE 4011')
        d.new_page(width=600,height=800).insert_text((40,120),'INDONESIA');d.save(p)
    t=select_override_fields(new_template(profile_id('New Ocean'),'Standard','BL / SWB',shipping_line='New Ocean'),['Cargo Description'])
    t['fields'][0]['regions']=[[0,.05,.12,.35,.17],[0,.05,.35,.35,.39],[1,.05,.12,.35,.17]]
    before=p.read_bytes()
    r=render_preview(p,t,{},'Cargo Description',False,'',tmp_path/'out.pdf',annotation_mode=mode)
    assert r['boxes']==count and r['overflow']==0
    assert p.read_bytes()==before
    if mode!='single':
        assert sorted(i for q in r['placements'] for i in q['child_ids'])==[1,2,3]
        assert len({q['key'] for q in r['placements']})==count
        assert all(q['parent_id']==1 for q in r['placements'])

def test_review_and_duplicates():
    from docmatch_app.annotations.multi_annotation import plan_instances
    from docmatch_app.core.extraction.region_aggregation import aggregate_regions
    w=dict(word='ABC',rect=[10,10,30,20],page=0)
    reports=[dict(page=0,status='read',method='native',text='ABC',words=[w]) for _ in range(2)]
    r=aggregate_regions(reports)
    assert len(plan_instances(dict(r,valid=r['read']),'individual'))==1
    reports.append(dict(page=0,status='ocr_review',method='OCR',text='XYZ',words=[],ocr_words=[dict(w,word='XYZ')]))
    r=aggregate_regions(reports)
    assert plan_instances(dict(r,valid=r['read']),'individual')==[]

import pymupdf as fitz
from docmatch_app.services.annotation_preview import render_preview
from docmatch_app.carriers.custom.custom_shipping import profile_id
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_integration import select_override_fields
from docmatch_app.templates.annotation_settings import default_settings,validate_layouts

def test_independent(tmp_path):
    p=tmp_path/'source.pdf'; field='Cargo Description'
    with fitz.open() as d:
        page=d.new_page(width=600,height=800)
        page.insert_text((40,120),'550 CARTONS');page.insert_text((40,300),'HS CODE 4011');d.save(p)
    t=select_override_fields(new_template(profile_id('New Ocean'),'Standard','BL / SWB',shipping_line='New Ocean'),[field])
    t['fields'][0]['regions']=[[0,.05,.12,.35,.17],[0,.05,.35,.35,.39]]
    def render(cfg,name):return render_preview(p,t,cfg,field,False,'',tmp_path/name,annotation_mode='individual')['placements']
    before=p.read_bytes(); a=render({},'a.pdf'); assert len(a)==2
    first,second=a; cfg=default_settings(field);cfg['instance_offsets']={first['position_key']:[300,30]}
    validate_layouts({field:cfg},[field]); b=render({field:cfg},'b.pdf'); by={q['key']:q for q in b}
    assert abs(by[first['key']]['rect'][0]-first['anchor'][0]-300)<1
    assert by[second['key']]['rect']==second['rect']
    assert p.read_bytes()==before

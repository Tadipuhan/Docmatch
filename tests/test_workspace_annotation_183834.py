import copy
import pytest
import pymupdf as fitz
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState

def test_annotation_isolation_and_render(tmp_path):
    p=tmp_path/'source.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=600);page.insert_text((60,80),'ALPHA');page.insert_text((300,300),'BETA');d.save(p)
    original=p.read_bytes()
    t={'profile':'waybill_gsl','fields':[{'name':'Shipper','regions':[[0,.05,.08,.3,.18],[0,.45,.45,.7,.55]]}]}
    baseline=copy.deepcopy(t); s=WorkspaceState(t);s.open_pdf(p)
    s.edit_annotation({'side':'bottom','annotation_mode':'individual'})
    assert s.template['fields']==baseline['fields'] and t==baseline
    with pytest.raises(ValueError):s.edit_annotation({'width':-1})
    stats=s.render_annotation(tmp_path/'preview.pdf');assert stats['boxes']>=1
    key=stats['placements'][0]['position_key'];assert key
    s.edit_annotation({'instance_offsets':{key:[20,40]}})
    stats2=s.render_annotation(tmp_path/'preview2.pdf');assert stats2['boxes']==stats['boxes']
    s.select_tool('Extraction');assert s.annotation_config()['instance_offsets'][key]==[20,40]
    assert p.read_bytes()==original
    s.reset_annotation();assert not s.dirty;s.close()

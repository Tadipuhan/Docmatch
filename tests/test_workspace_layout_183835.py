import pytest
import pymupdf as fitz
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState

def test_new_layout(tmp_path):
    original={'name':'Old','profile':'waybill_gsl','kind':'BL / SWB','fields':[{'name':'Shipper','regions':[]}]}
    s=WorkspaceState(original); s.create_layout('New','SI','Example Issuer'); s.edit_parameter('add','Reference')
    with pytest.raises(ValueError): s.edit_parameter('add','reference')
    p=tmp_path/'sample.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=600); page.insert_text((60,80),'ALPHA'); d.save(p)
    s.open_pdf(p); s.edit_regions('add',region=[0,.05,.08,.3,.18]); a,b=s.compare_extraction(); assert not a['text'] and b['text']=='ALPHA'
    s.select_tool('Annotation'); assert s.annotation_config(); s.edit_parameter('remove'); assert not s.template['fields']; s.reset_draft(); assert s.template==original; s.close()

def test_duplicate():
    t={'name':'Old','profile':'waybill_gsl','kind':'BL / SWB','fields':[{'name':'Shipper','regions':[]}],'validation':{'x':1},'builtin':True}
    s=WorkspaceState(t); s.create_layout('Copy','BL / SWB','waybill_gsl',True); assert not s.template['builtin'] and 'validation' not in s.template; s.edit_parameter('remove'); assert t['fields']

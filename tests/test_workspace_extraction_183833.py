import pymupdf as fitz
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState

def test_dynamic(tmp_path):
    p=tmp_path/'a.pdf'
    with fitz.open() as d:
        page=d.new_page(width=600,height=600);page.insert_text((60,80),'ALPHA');page.insert_text((300,300),'BETA');d.save(p)
    t={'fields':[{'name':'Shipper','regions':[[0,.05,.08,.3,.18]]}]}
    s=WorkspaceState(t);s.open_pdf(p)
    s.edit_regions('add',region=[0,.45,.45,.7,.55]);a,b=s.compare_extraction();assert a['text']=='ALPHA';assert 'BETA' in b['text'];assert len(t['fields'][0]['regions'])==1
    s.edit_regions('remove',0);a,b=s.compare_extraction();assert b['text']=='BETA';s.close()

import pytest
import pymupdf as fitz
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState

def test_draft(tmp_path):
    p=tmp_path/'a.pdf'
    with fitz.open() as d: d.new_page(); d.save(p)
    t={'fields':[{'name':'A','regions':[[0,.1,.1,.2,.2]]},{'name':'B','regions':[]}]}
    s=WorkspaceState(t); s.open_pdf(p); s.select_field(1)
    s.replace_region([0,.2,.2,.4,.4]); s.select_tool('Annotation'); s.select_tool('Layout')
    assert s.dirty and s.selected==1 and s.template['fields'][1]['regions'] and not t['fields'][1]['regions']
    with pytest.raises(ValueError): s.replace_region([0,.4,.2,.2,.4])
    s.reset_draft(); assert not s.dirty; s.close()

def test_multi_region_guard(tmp_path):
    p=tmp_path/'a.pdf'
    with fitz.open() as d: d.new_page(); d.save(p)
    s=WorkspaceState({'fields':[{'name':'A','regions':[[0,.1,.1,.2,.2],[0,.3,.3,.4,.4]]}]}); s.open_pdf(p)
    with pytest.raises(ValueError): s.replace_region([0,.2,.2,.4,.4])
    assert not s.dirty; s.close()

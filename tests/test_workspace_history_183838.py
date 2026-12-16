import pytest
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState
from docmatch_app.ui.template_studio.independent_validation import fingerprint

def test_history(tmp_path):
    import pymupdf as fitz
    t={'name':'Old','profile':'waybill_gsl','kind':'BL / SWB','fields':[{'name':'Shipper','regions':[]}]}
    s=WorkspaceState(t)
    p=tmp_path/'a.pdf'
    with fitz.open() as d: d.new_page(); d.save(p)
    s.open_pdf(p); s.edit_regions('add',region=[0,.1,.1,.3,.3]); f=fingerprint(s.template,'Extraction')
    s.edit_annotation({'gap':12}); assert fingerprint(s.template,'Extraction')==f
    s.edit_parameter('add','Reference'); assert s.undo(); assert len(s.template['fields'])==1
    assert s.undo(); assert 'annotation_layouts' not in s.template
    assert s.undo(); assert s.template==t; assert not s.undo()
    assert s.redo(); assert fingerprint(s.template,'Extraction')==f
    with pytest.raises(ValueError): s.edit_parameter('add','Shipper')
    assert len(s.history.entries)==3
    s.edit_parameter('add','New'); assert not s.redo()
    s.reset_draft(); assert not s.dirty; assert s.undo(); assert s.dirty
    s.publish_checkpoint(s.template); assert not s.undo(); assert not s.redo(); assert not s.dirty
    s.close()

def test_history_limit():
    s=WorkspaceState({'fields':[]})
    for i in range(55): s.edit_parameter('add',str(i))
    assert len(s.history.entries)==50
    for i in range(50): assert s.undo()
    assert len(s.template['fields'])==5 and not s.undo()

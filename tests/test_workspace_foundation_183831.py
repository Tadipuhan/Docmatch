import hashlib
import pytest
import pymupdf as fitz
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState

def sample(tmp_path):
    p=tmp_path/'sample.pdf'
    with fitz.open() as d:
        d.new_page(); d.new_page(); d.save(p)
    return p

def test_session(tmp_path):
    p=sample(tmp_path); before=hashlib.sha256(p.read_bytes()).digest(); t={'fields':[]}; s=WorkspaceState(t)
    s.open_pdf(p); d=s.document; s.move_page(1); s.select_tool('Annotation'); s.select_tool('Layout')
    assert s.document is d and s.page==1 and s.template is not t
    s.move_page(99); assert s.page==1
    with pytest.raises(ValueError): s.select_tool('invalid')
    with pytest.raises(Exception): s.open_pdf(tmp_path/'missing.pdf')
    assert s.document is d
    s.close(); assert d.is_closed and s.document is None
    assert hashlib.sha256(p.read_bytes()).digest()==before

def test_gui(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen'); pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_studio.workspace_window import StudioWindow
    app=QApplication.instance() or QApplication([])
    w=StudioWindow(template={'name':'Test','fields':[{'name':'Quantity','regions':[[0,.1,.1,.4,.2]]}]})
    try:
        assert w.load_pdf(sample(tmp_path)); d=w.state.document; w.navigate(1); w.select_tool('Annotation'); w.select_tool('Layout'); assert w.state.document is d and w.state.page==1
        assert 'Layout' in w.heading.text()
    finally: w.reject()

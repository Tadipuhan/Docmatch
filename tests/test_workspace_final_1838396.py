import copy
import hashlib
import pytest
import pymupdf as fitz
from docmatch_app.ui.template_studio.workspace_state import WorkspaceState, TOOLS


def sample(tmp_path):
    p=tmp_path/'sample.pdf'
    with fitz.open() as d:
        d.new_page(); d.new_page(); d.save(p)
    return p


def template():
    return {'name':'Standard Test','fields':[{'name':'Shipper','regions':[[0,.1,.1,.4,.2]]}]}


def test_cross_tool_draft_history_and_source(tmp_path):
    p=sample(tmp_path); digest=hashlib.sha256(p.read_bytes()).digest()
    t=template(); original=copy.deepcopy(t); s=WorkspaceState(t)
    try:
        s.open_pdf(p); doc=s.document
        s.edit_regions('add',region=[0,.2,.3,.4,.5]); s.select_tool('Annotation')
        s.edit_annotation({'gap':12}); s.select_tool('Layout'); s.edit_parameter('add','Reference')
        s.move_page(1)
        for tool in TOOLS:
            s.select_tool(tool); assert s.document is doc and s.page==1 and s.dirty
        for _ in range(3): assert s.undo()
        assert s.template==original and not s.dirty
        for _ in range(3): assert s.redo()
        assert s.dirty and t==original
    finally: s.close()
    assert hashlib.sha256(p.read_bytes()).digest()==digest


def test_runtime_integration(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from docmatch_app.ui.template_studio.workspace_window import StudioWindow
    app=QApplication.instance() or QApplication([])
    w=StudioWindow(template=template())
    w.layout_settings=QSettings(str(tmp_path/'layout.ini'),QSettings.Format.IniFormat)
    try:
        w.show(); app.processEvents(); assert w.load_pdf(sample(tmp_path))
        for tool in TOOLS:
            w.select_tool(tool); assert w.group.checkedId()==TOOLS.index(tool)
        w.select_tool('Extraction'); w.properties.setPlainText('RESULT'); w.apply_zoom()
        assert w.properties.toPlainText()=='RESULT'
        w.panel_toggle.setChecked(False); assert w.right.isHidden()
        w.panel_toggle.setChecked(True); assert not w.right.isHidden()
        w.section_actions()[0].setChecked(False); assert w.parameter_section.isHidden()
        w.save_layout_preferences(); w.reset_workspace_layout(); assert all(a.isChecked() for a in w.section_actions())
        w.navigate(1); assert w.state.page==1 and not w.next_button.isEnabled()
    finally: w.reject()

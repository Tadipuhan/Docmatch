import pytest
import pymupdf as fitz

def test_adaptive_workspace(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication,QGraphicsSimpleTextItem
    from docmatch_app.ui.template_studio.workspace_window import StudioWindow
    app=QApplication.instance() or QApplication([])
    path=tmp_path/'sample.pdf'
    with fitz.open() as d:
        d.new_page();d.save(path)
    w=StudioWindow(template={'fields':[{'name':'A','regions':[[0,.1,.1,.4,.2]]}]})
    try:
        w.show();app.processEvents();assert w.load_pdf(path)
        w.zoom.setCurrentText('Fit Width');assert w.state.zoom>0
        w.labels.setCurrentText('Tanpa label');assert all(not i.isVisible() for i in w.canvas.overlays if isinstance(i,QGraphicsSimpleTextItem))
        w.panel_toggle.setChecked(False);assert w.right.isHidden()
        w.panel_toggle.setChecked(True);assert not w.right.isHidden()
    finally:w.reject()

def test_mode_studio_route(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from PySide6.QtCore import QTimer
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([])
    w=TemplateWorkspace(path=tmp_path/'catalog.json');called=[]
    monkeypatch.setattr(w,'open_studio',lambda:called.append(True))
    def select():
        dlg=app.activeModalWidget()
        next(b for b in dlg.findChildren(QPushButton) if b.accessibleName()=='Universal Studio').click()
        next(b for b in dlg.findChildren(QPushButton) if b.text()=='Lanjutkan →').click()
    QTimer.singleShot(0,select)
    assert w.choose_mode() and called==[True];w.close()

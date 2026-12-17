import ast
from pathlib import Path
import pytest
P=Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py'
def test_single_resize_handler():
    tree=ast.parse(P.read_text()); cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='StudioWindow')
    assert sum(isinstance(n,ast.FunctionDef) and n.name=='resizeEvent' for n in cls.body)==1
    assert 'available < required' in P.read_text()
def test_canvas_wiring():
    s=P.read_text()
    for token in ('ControlModifier','zoomRequested.connect(self.canvas_zoom)','mapToScene(point)','mapFromScene(anchor)',"'400%'",'Ctrl + roda mouse',"policy=tool_policy(s.tool,loaded"):
        assert token in s
def test_qt_canvas_zoom_signal():
    pytest.importorskip('PySide6')
    import os
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_studio.workspace_window import StudioCanvas
    app=QApplication.instance() or QApplication([])
    canvas=StudioCanvas(); assert canvas.zoomRequested is not None

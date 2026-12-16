import ast
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]

def test_classic_refresh_does_not_access_uninitialized_simple_publish():
    tree=ast.parse((ROOT/'src/docmatch_app/ui/template_manager/template_workspace.py').read_text())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TemplateWorkspace')
    methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
    assert not any(isinstance(n,ast.Attribute) and n.attr=='simple_publish' for n in ast.walk(methods['show_template']))
    assert any(isinstance(n,ast.Attribute) and n.attr=='simple_publish' for n in ast.walk(methods['sync_simple']))

def test_workspace_startup_and_tooltip(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([])
    w=TemplateWorkspace(path=tmp_path/'catalog.json')
    try:
        for mode in ('classic','simple','classic'):
            w.set_mode(mode)
            assert w.simple_publish.toolTip()==w.publish.toolTip()
            assert w.simple_publish.isEnabled()==w.publish.isEnabled()
        w.search.setText('nonexistent-carrier-xyz')
        assert not w.publish.isEnabled()
        assert w.simple_publish.toolTip()==w.publish.toolTip()
    finally:w.close()

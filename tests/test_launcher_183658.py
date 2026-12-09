"""Source integration checks and optional real Qt offscreen smoke test."""
import ast
from pathlib import Path
import os
import pytest

ROOT=Path(__file__).resolve().parents[1]

def test_default_launcher_and_worker_dispatch():
    text=(ROOT/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')
    ast.parse(text)
    main=text[text.index("def main():"):]
    assert main.index("'--inline-worker'") < main.index('app=QApplication(sys.argv)') < main.index('w=LauncherWindow(')
    assert "if '--inspection' in sys.argv:" in main
    assert 'super().closeEvent(event)' in main
    tree = ast.parse(text)
    window = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Window')
    close = next(node for node in window.body if isinstance(node, ast.FunctionDef) and node.name == 'closeEvent')
    assert 'self.correction_preview._shutdown_process()' in ast.get_source_segment(text, close)
    assert 'self.correction_preview.clear()' in ast.get_source_segment(text, close)
    assert 'self._on_return()' in main

def test_launcher_is_bundled_and_local():
    text=(ROOT/'src/docmatch_app/ui/patcher/launcher.py').read_text(encoding='utf-8');ast.parse(text)
    assert 'self.timer.setInterval(33)' in text
    assert 'self.isVisible() and not self.window().isMinimized()' in text
    assert "QSettings('DocMatch','DocMatchLauncher')" in text
    assert 'TemplateWorkspace(self)' in text
    workspace=(ROOT/'src/docmatch_app/ui/template_manager/template_workspace.py').read_text(encoding='utf-8')
    assert 'read_templates(target)' in workspace and 'write_templates(target,' in workspace
    assert 'Belum diterapkan pada engine ekstraksi' in workspace
    build=(ROOT/'scripts/build/build_portable.bat').read_text(encoding='utf-8')
    assert '--hidden-import docmatch_app.ui.patcher.launcher' in build
    assert (ROOT/'assets'/'docmatch_launcher_logo.png').is_file()

def test_qt_launcher_smoke(tmp_path):
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtTest import QTest
    from docmatch_app.ui.patcher.launcher import LauncherWindow
    app=QApplication.instance() or QApplication([])
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,str(tmp_path))
    launched=[]
    class Inspection(QWidget):
        def __init__(self,ret):
            super().__init__();self.ret=ret
        def closeEvent(self,event):
            self.ret();super().closeEvent(event)
    def factory(ret,back):
        widget=Inspection(ret);launched.append(widget);return widget
    w=LauncherWindow(factory,ROOT/'assets');w.show();app.processEvents()
    try:
        w.motion_check.setChecked(True);QTest.qWait(260)
        assert w.backdrop.timer.isActive()
        assert not w.grab().isNull()
        w.motion_check.setChecked(False);app.processEvents()
        assert not w.backdrop.timer.isActive()
        w.check_button._hovered=True;w.check_button.sync_hover();assert w.check_button.glow==1.0
        w.check_button._hovered=False;w.check_button.sync_hover();assert w.check_button.glow==0.0
        w.check_button.click();app.processEvents()
        assert len(launched)==1 and not w.isVisible() and launched[0].isVisible()
        w.return_to_menu();app.processEvents();assert w.isVisible() and not launched[0].isVisible()
        w.check_button.click();app.processEvents();assert len(launched)==1 and launched[0].isVisible()
        launched[0].close();app.processEvents();assert w.isVisible()
    finally:
        w.close();app.processEvents()

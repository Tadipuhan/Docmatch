from pathlib import Path
import ast

def test_shortcut_guide_menu_only():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text()
    ast.parse(source)
    assert 'self.guide_button' not in source
    assert source.count("menu.addAction('Keyboard Shortcut',self.show_shortcut_guide)") == 1
    assert "('F1','Panduan keyboard shortcut',self.show_shortcut_guide)" in source
    assert 'shortcut.activated.connect(callback)' in source
    assert 'Responsive Workspace & DPI Optimization' in source

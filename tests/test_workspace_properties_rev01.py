from pathlib import Path
import ast

def test_resizable_sections():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text()
    ast.parse(source)
    for token in ('self.workspace_split=body','self.property_split=QSplitter(Qt.Orientation.Vertical)','header.addWidget(self.more_button','action.toggled.connect(widget.setVisible)','def reset_workspace_layout','self.main_area.width()'):
        assert token in source
    assert 'left.setFixedWidth(190)' not in source

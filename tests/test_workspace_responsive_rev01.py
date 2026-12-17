from pathlib import Path
import pytest

SOURCE = Path(__file__).resolve().parents[1] / 'src/docmatch_app/ui/template_studio/workspace_window.py'

def test_navigation_background_is_scoped():
    source = SOURCE.read_text(encoding='utf-8')
    assert 'QWidget#studioNavigationContent { background:#292B30; }' in source
    assert 'nav_content.setStyleSheet("background:' not in source

@pytest.mark.parametrize('label', ['template_label', 'detection_label'])
def test_project_labels_explicitly_transparent(label):
    line = next(line for line in SOURCE.read_text(encoding='utf-8').splitlines() if f'self.{label}.setStyleSheet' in line)
    assert 'QLabel { background:transparent; border:0; padding:0;' in line

import ast
from pathlib import Path

def test_workspace_foundation_structure():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text(encoding='utf-8')
    ast.parse(source)
    for token in ('studioNavigation','QTabWidget','QScrollArea','canvas_buttons','template_info','self.split','self.undo_button','self.redo_button'):
        assert token in source

def test_rev01_visual_structure():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text(encoding='utf-8')
    assert 'QWidget#studioNavigation QLabel { background:transparent' in source
    assert 'self.canvas_stack.setCurrentWidget(self.canvas)' in source
    assert 'self.status.setFixedHeight(26)' in source
    assert 'self.fields.setMinimumHeight(90)' in source
    assert 'b.setAccessibleName(label)' in source

def test_rev02_visual_structure():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text(encoding='utf-8')
    assert "brand=QLabel" not in source
    for token in ('self.inspector_tabs','QScrollBar::handle:vertical','QComboBox::down-arrow','reachabilityChanged.connect','Reachability.Online','rl.addWidget(self.properties,1)'):
        assert token in source
    assert (Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/studio_chevron.svg').is_file()

def test_rev03_template_selection():
    from docmatch_app.ui.template_studio.workspace_state import WorkspaceState, exact_template_candidate
    from types import SimpleNamespace
    t={'id':'evg-native','profile':'waybill_evergreen','fields':[{'name':'Shipper'}]}
    r=SimpleNamespace(status='recognized',variant='evg-native',profile='waybill_evergreen')
    assert exact_template_candidate(r,[t]) is t
    assert exact_template_candidate(r,[t,t]) is None
    r.status='profile_only'
    assert exact_template_candidate(r,[t]) is None
    s=WorkspaceState(); s.switch_template(t)
    assert not s.dirty and s.selected==0 and s.history.cursor==0
    s.template['fields'][0]['name']='Changed'
    assert t['fields'][0]['name']=='Shipper' and s.dirty

def test_rev03_single_open_action():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text(encoding='utf-8')
    assert "section('PROYEK TEMPLATE', separator=False)" in source
    assert "nav('Buka Dokumen PDF'" not in source
    assert "op=QPushButton('Buka PDF')" not in source


def test_rev04_inspector_and_navigation():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text(encoding='utf-8')
    for token in ('studioProjectCard','project_layout.addWidget(self.template_label)','project_layout.addWidget(self.detection_label)','self.properties.setMinimumHeight(72)','QListWidget::item:hover','QTabBar::tab:!selected:hover','button.setIconSize(QSize(15,15))'):
        assert token in source
    assert 'line.setFixedHeight(1)' not in source


def test_rev05_monochrome_and_alignment():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text(encoding='utf-8')
    assert 'standardIcon(' not in source
    for token in ('self.navigation_icon(text)', 'QIcon.Mode.Disabled', 'outer.setContentsMargins(0,0,0,0)', 'rl.setContentsMargins(0,9,0,6)', 'actions.addWidget(b,1)', 'rl.insertWidget(rl.count()-1,self.template_info)'):
        assert token in source

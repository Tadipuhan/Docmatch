from pathlib import Path
import ast
SOURCE=Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py'
def test_navigation_structure():
    s=SOURCE.read_text(); ast.parse(s)
    for token in ('self.toolbar_grid.addWidget(self.action_group,0,1)', 'self.prev_button.setEnabled(loaded and s.page > 0)', 'self.next_button.setEnabled(loaded and s.page + 1 < len(s.document))','self.reset_button.setEnabled(s.dirty)','self.nav_publish.setEnabled(self.publish_button.isEnabled())','Qt.ShortcutContext.WindowShortcut','self.panel_toggle.click'):
        assert token in s

def test_page_boundaries():
    from docmatch_app.ui.template_studio.workspace_state import WorkspaceState
    s=WorkspaceState(); s.move_page(1); assert s.page==0
    s.document=[None,None]; s.move_page(-1); assert s.page==0
    s.move_page(10); assert s.page==1
    s.move_page(-1); assert s.page==0


def test_rev01_toolbar_and_guide():
    s=SOURCE.read_text(); ast.parse(s)
    for token in ('def resizeEvent(self, event)', 'available < required', 'def show_shortcut_guide(self)', "('F1','Panduan keyboard shortcut'", 'enumerate(self.shortcut_specs)', 'ScrollBarAlwaysOn'):
        assert token in s

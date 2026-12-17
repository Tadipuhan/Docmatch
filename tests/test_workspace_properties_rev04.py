from pathlib import Path
import ast

def test_header_and_popup_structure():
    p=Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py'
    s=p.read_text(); ast.parse(s)
    for token in ('header.addWidget(button,1)','button.setFixedHeight(36)','self.more_button.setFixedSize(32,36)','header.addWidget(self.more_button,0)','self.tabs.tabBar().hide()','self.inspector_tabs.idClicked.connect(self.tabs.setCurrentIndex)','anchor.x()-size.width()','availableGeometry()','menu.popup(QPoint(x,y))','QMenu::item:selected'):
        assert token in s
    assert 'setCornerWidget(' not in s
    assert p.with_name('studio_menu_check.svg').is_file()

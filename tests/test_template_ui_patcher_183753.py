from project_paths import source_path
"""Group deletion, mode guards, collapsible menu and Patcher tooltip regression."""
import ast
import copy
from pathlib import Path
from types import SimpleNamespace
import pytest
from docmatch_app.carriers.custom.custom_shipping import profile_id, labels, is_custom
from docmatch_app.templates.template_catalog import empty_catalog, default_catalog, duplicate_template, read_catalog
from docmatch_app.templates.template_lifecycle import new_template, remove_custom_carrier, commit_catalog, restore_revision

ROOT=Path(__file__).resolve().parents[1]


def custom(name,variant):
    return new_template(profile_id(name),variant,'BL / SWB',shipping_line=name)


def test_delete_group_atomic_and_recoverable(tmp_path):
    path=tmp_path/'catalog.json';a=custom('Example Ocean','Draft');b=custom('Example Ocean','Final');c=custom('Other Ocean','Standard');builtin=duplicate_template(default_catalog()[0])
    old=empty_catalog();data=commit_catalog(path,old,dict(old,drafts=[a,b,c,builtin]),'create');before=copy.deepcopy(data)
    prepared=remove_custom_carrier(data,a['profile']);assert data==before and read_catalog(path)==before
    deleted=commit_catalog(path,data,prepared,'delete')
    assert read_catalog(path)==deleted and a['profile'] not in labels(deleted)
    assert deleted['drafts']==[c,builtin]
    events=[e for e in deleted['history'] if e['action']=='delete'];assert {e['snapshot']['id'] for e in events}=={a['id'],b['id']}
    for event in events:
        restored,key=restore_revision(deleted,event['event_id']);deleted=commit_catalog(path,deleted,restored,'restore_revision')
        assert key==event['snapshot']['id']
    assert {d['id'] for d in deleted['drafts']}=={a['id'],b['id'],c['id'],builtin['id']}
    assert a['profile'] in labels(deleted)


@pytest.mark.parametrize('profile',['waybill_anl','waybill_msc',None,'unknown',profile_id('Missing Ocean')])
def test_reject_builtin_or_missing(profile):
    data=dict(empty_catalog(),drafts=[duplicate_template(default_catalog()[0]),custom('Example Ocean','Draft')]);before=copy.deepcopy(data)
    with pytest.raises(ValueError):remove_custom_carrier(data,profile)
    assert data==before


def test_stale_delete_cannot_overwrite_new_draft(tmp_path):
    path=tmp_path/'catalog.json';a=custom('Example Ocean','Draft');b=custom('Example Ocean','Final');old=empty_catalog()
    data=commit_catalog(path,old,dict(old,drafts=[a]),'create');prepared=remove_custom_carrier(data,a['profile'])
    newer=commit_catalog(path,data,dict(data,drafts=[a,b]),'create')
    with pytest.raises(ValueError):commit_catalog(path,data,prepared,'delete')
    assert read_catalog(path)==newer


def method(file,cls,name,namespace):
    tree=ast.parse(source_path(file).read_text(encoding="utf-8"));node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls)
    fn=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),file,'exec'),namespace)
    return namespace[name]


class Control:
    def __init__(self,checked=False):self.checked=checked;self.enabled=None;self.tip='';self.visible=None;self.text=''
    def isChecked(self):return self.checked
    def setEnabled(self,value):self.enabled=value
    def setToolTip(self,value):self.tip=value
    def toolTip(self):return self.tip
    def setAccessibleName(self,value):self.name=value
    def setVisible(self,value):self.visible=value
    def setText(self,value):self.text=value


def test_edit_mode_guards_and_selection():
    edit=Control();add=Control();remove=Control();host=SimpleNamespace(edit_carrier=edit,add_carrier=add,remove_carrier=remove,selected_carrier=lambda:'waybill_msc')
    refresh=method('template_workspace.py','TemplateWorkspace','refresh_carrier_actions',{'is_custom':is_custom})
    refresh(host);assert not add.enabled and not remove.enabled
    edit.checked=True;refresh(host);assert add.enabled and not remove.enabled
    host.selected_carrier=lambda:profile_id('Example Ocean');refresh(host);assert add.enabled and remove.enabled
    host.selected_carrier=lambda:None;refresh(host);assert add.enabled and not remove.enabled
    edit.checked=False;host.selected_carrier=lambda:profile_id('Example Ocean');refresh(host);assert not add.enabled and not remove.enabled
    # Direct method calls must also be guarded, not only the disabled buttons.
    method('template_workspace.py','TemplateWorkspace','create_carrier',{})(host)
    delete=method('template_workspace.py','TemplateWorkspace','delete_carrier',{'is_custom':is_custom})
    delete(host);edit.checked=True;host.selected_carrier=lambda:'waybill_msc';delete(host)


def test_menu_toggle_preserves_controls():
    host=SimpleNamespace(template_actions=Control(),menu_toggle=Control(),current={'id':'draft-example'})
    toggle=method('template_workspace.py','TemplateWorkspace','set_template_menu_expanded',{})
    toggle(host,False);assert not host.template_actions.visible and 'Tampilkan' in host.menu_toggle.text
    toggle(host,True);assert host.template_actions.visible and 'Sembunyikan' in host.menu_toggle.text
    toggle(host,False);assert not host.template_actions.visible and host.current=={'id':'draft-example'}


def test_launcher_tooltip_event_consumed():
    event=SimpleNamespace(type=lambda:1,accept=lambda:setattr(event,'accepted',True))
    handler=method('launcher.py','NeonButton','event',{'QEvent':SimpleNamespace(Type=SimpleNamespace(ToolTip=1))})
    assert handler(object(),event) is True and event.accepted
    source=(ROOT/'src/docmatch_app/ui/patcher/launcher.py').read_text(encoding="utf-8")
    assert '.setToolTip(' not in source and "QKeySequence('Alt+1')" in source and "QKeySequence('Alt+2')" in source
    assert 'self._hovered=True; self.sync_hover()' in source


def test_qt_workspace_controls(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
    app=QApplication.instance() or QApplication([]);ui=TemplateWorkspace(path=tmp_path/'catalog.json');ui.show();app.processEvents()
    try:
        assert not ui.add_carrier.isEnabled() and not ui.remove_carrier.isEnabled() and ui.template_actions.isHidden()
        collapsed=ui.variants.height();selected=ui.current['id']
        ui.menu_toggle.click();app.processEvents();assert ui.template_actions.isVisible() and ui.variants.height()<collapsed and ui.current['id']==selected
        assert not ui.edit.isEnabled();ui.menu_toggle.click();app.processEvents();assert ui.template_actions.isHidden() and ui.variants.height()==collapsed
        ui.edit_carrier.click();assert ui.add_carrier.isEnabled() and not ui.remove_carrier.isEnabled()
        a=custom('Example Ocean','Draft');b=custom('Example Ocean','Final');assert ui.commit(dict(ui.data,drafts=[a,b]),a['id'],'create')
        assert ui.remove_carrier.isEnabled() and ui.variants.count()==2
        ui.menu_toggle.click();app.processEvents();assert ui.edit.isEnabled()
        ui.search.setText('No matching carrier');assert not ui.remove_carrier.isEnabled() and ui.add_carrier.isEnabled()
        ui.select_template(a['id']);assert ui.remove_carrier.isEnabled()
        monkeypatch.setattr(ui,'confirm_carrier_delete',lambda *args:False);ui.remove_carrier.click();assert ui.variants.count()==2
        monkeypatch.setattr(ui,'confirm_carrier_delete',lambda name,count:name=='Example Ocean' and count==2);ui.remove_carrier.click()
        assert a['profile'] not in labels(ui.data) and not ui.remove_carrier.isEnabled() and ui.carriers.count()==7
        ui.edit_carrier.click();assert not ui.add_carrier.isEnabled()
        ui.resize(780,520);app.processEvents();assert not ui.grab().isNull()
    finally:ui.close()


def test_qt_launcher_tooltip_and_hover(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtCore import QEvent,QPoint,Qt
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QApplication,QToolTip
    from PySide6.QtTest import QTest
    from docmatch_app.ui.patcher.launcher import LauncherWindow
    app=QApplication.instance() or QApplication([]);ui=LauncherWindow(lambda *_:None,ROOT/'assets');ui.show();app.processEvents()
    try:
        ui.motion_check.setChecked(False)
        for button in (ui.check_button,ui.template_button):
            assert not button.toolTip() and button.accessibleDescription()
            pos=button.rect().center();event=QHelpEvent(QEvent.Type.ToolTip,pos,button.mapToGlobal(pos))
            assert QApplication.sendEvent(button,event) and event.isAccepted()
            assert not QToolTip.isVisible()
            button._hovered=True;button.sync_hover();assert button.glow==1.
            button._hovered=False;button.sync_hover();assert button.glow==0.
        ui.motion_check.setChecked(True);ui.check_button._hovered=True;ui.check_button.sync_hover();QTest.qWait(230);assert ui.check_button.glow>.95
    finally:ui.close()

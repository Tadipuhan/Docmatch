import pytest
from docmatch_app.ui.template_studio.context_menu import menu_groups

def policy(mode='Extraction',loaded=True,field=True,hit=True,on_page=True,template=True,undo=False,redo=False):
    return dict(item for group in menu_groups(mode,loaded,field,hit,on_page,template,undo,redo) for item in group)

def test_exact_hit_required():
    assert policy()['delete'] and policy()['duplicate']
    assert not policy(hit=False)['delete'] and not policy(hit=False)['draw']
    assert policy(hit=False)['add']

def test_empty_document():
    p=policy(loaded=False); assert p['open'] and 'delete' not in p and 'zoom_in' not in p

def test_mode_isolation():
    assert 'annotation' in policy(mode='Annotation') and 'delete' not in policy(mode='Annotation')
    assert 'new_layout' in policy(mode='Layout') and 'draw' not in policy(mode='Layout')
    assert not policy(mode='Layout',hit=False)['delete_field']

def test_outside_page_and_history():
    p=policy(on_page=False,undo=True); assert 'draw' not in p and p['undo'] and not p['redo'] and p['fit']

def test_no_field():
    assert 'add' not in policy(field=False)

def test_qt_context_signal():
    pytest.importorskip('PySide6')
    import os
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_studio.workspace_window import StudioCanvas
    app=QApplication.instance() or QApplication([])
    canvas=StudioCanvas(); assert canvas.contextRequested is not None

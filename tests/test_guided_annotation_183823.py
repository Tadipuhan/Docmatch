import os
import pytest

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')

def test_guided_review_gate():
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.annotation_editor import AnnotationEditor
    app=QApplication.instance() or QApplication([])
    template={'name':'Test','profile':'gsl','fields':[{'name':'Quantity'}]}
    editor=AnnotationEditor(None,template,guided=True)
    try:
        assert not editor.guided_save.isEnabled()
        editor.export.setEnabled(True)
        editor.review.setEnabled(True)
        editor.review.setChecked(True)
        assert editor.guided_save.isEnabled()
        editor.mark_stale()
        assert not editor.guided_save.isEnabled()
        assert not editor.review.isChecked()
        assert not editor.export.isEnabled()
        assert template.get('annotation_layouts') is None
    finally:
        editor.reject()

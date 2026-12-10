"""Source-level regressions for the updated steps; Qt is tested on Windows."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def _window():
    tree = ast.parse((ROOT / 'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8'))
    return next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Window')

def test_run_stays_in_second_step():
    run = next(n for n in _window().body if isinstance(n, ast.FunctionDef) and n.name == 'run')
    calls = [c for c in ast.walk(run) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
             and c.func.attr == 'show_step']
    assert len(calls) == 2
    assert all(len(call.args) == 1 and isinstance(call.args[0], ast.Constant)
               and call.args[0].value == 1 for call in calls)

def test_third_step_owns_separate_review_page():
    source = (ROOT / 'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')
    assert 'self.workspace_pages.addWidget(split)' in source
    assert 'self.workspace_pages.addWidget(self.correction_preview)' in source
    assert 'self.workspace_pages.setCurrentIndex(1 if index == 2 else 0)' in source

def test_shared_pdf_note_geometry_used_by_writer_and_inline_preview():
    code = (ROOT / 'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')
    ui = (ROOT / 'src/docmatch_app/ui/inspection/correction_preview.py').read_text(encoding='utf-8')
    assert 'note_box_layout(notes, pno' in code
    assert 'note_box_layout(self.groups, self.page_index' in ui
    assert 'self.host.note_overrides[key] = new_text' in ui
    assert 'QPlainTextEdit(self.canvas)' in ui
    assert 'CATATAN DAPAT DIEDIT LANGSUNG' in ui


def test_original_editable_margin_mode_remains_available_when_switch_off():
    """v1.8.36.7 changes Step-3 UI intentionally; preserve the OFF behavior.

    The old AST-equality assertion against v1.8.34 is no longer valid after
    introducing a reversible switch. Check the actual invariants instead.
    """
    ui = (ROOT / 'src/docmatch_app/ui/inspection/correction_preview.py').read_text(encoding='utf-8')
    assert "self.inline_switch.setChecked(False)" in ui
    assert "self.host.export_waybill_notes_pdf(" in ui
    assert "if self.host.waybill_mode and not self.inline_switch.isChecked():" in ui
    assert 'note_box_layout(self.groups, self.page_index' in ui
    assert 'self._note_changed(k, e)' in ui
    assert 'editor.setGeometry(x, y, w, h)' in ui
    assert 'self._dispose_editors()' in ui
    assert 'QSplitter(Qt.Orientation.Horizontal)' not in ui


def test_notes_export_remains_non_destructive():
    source = (ROOT / 'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')
    writer = source.split('    def export_waybill_notes_pdf(', 1)[1].split('    def export_waybill_docx(', 1)[0]
    assert 'show_original(page,fitz.Rect(0, 0, bounds.width, bounds.height), source, pno)' in writer
    helper = (ROOT / 'src/docmatch_app/carriers/meratus/meratus_visual.py').read_text(encoding='utf-8').split('def show_original(', 1)[1]
    assert 'target.show_pdf_page(rect,source,pno)' in helper
    assert 'copy.insert_pdf(source' in helper
    assert 'source.save' not in helper
    assert 'page.apply_redactions(' not in writer
    assert 'source.saveIncr(' not in writer

"""Regression tests for non-blocking PDF preview and fast callout placement."""
from pathlib import Path
import ast
import sys
import time
import subprocess
import json

import pymupdf as fitz
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import _BoxIndex, write_inline_corrections, layout_callouts


def test_worker_owns_its_pdf_and_switch_does_not_render_synchronously():
    preview = (ROOT / 'src/docmatch_app/ui/inspection/correction_preview.py').read_text('utf-8')
    tree = ast.parse(preview)
    assert 'QProcess' in preview
    assert 'process.start(sys.executable, args)' in preview
    assert 'process.finished.connect(self._inline_process_finished)' in preview
    assert 'process.errorOccurred.connect(self._inline_process_error)' in preview
    assert "args = ['--inline-worker', str(manifest)]" in preview
    assert "'--worker', str(manifest)" in preview
    assert 'produced.replace(self._file)' in preview
    assert 'self._inline_pending = True' in preview
    assert 'self.host.export_waybill_notes_pdf(' in preview
    assert "self._preview_mode = 'inline'" in preview
    assert 'self._shutdown_process' in preview
    assert 'QThread' not in preview
    app = (ROOT / 'src/docmatch_app/ui/inspection/inspection_main.py').read_text('utf-8')
    assert "sys.argv[1] == '--inline-worker'" in app
    assert 'run_inline_worker(sys.argv[2])' in app


def test_bucket_index_preserves_collision_detection():
    words = [fitz.Rect(2, 3 + i * 17, 175, 13 + i * 17) for i in range(1000)]
    index = _BoxIndex(words)
    assert index.intersects(fitz.Rect(3, 5, 90, 11))
    assert index.intersects(fitz.Rect(170, 3, 180, 13))
    assert not index.intersects(fitz.Rect(200, 5, 210, 11))
    assert not index.intersects(fitz.Rect(3, 20000, 60, 20010))
    begin = time.perf_counter()
    for i in range(1500):
        index.intersects(fitz.Rect(201, i * 10, 225, i * 10 + 9))
    assert time.perf_counter() - begin < 3.0


def test_worker_style_source_open_in_different_thread_and_cancel(tmp_path):
    filename = tmp_path / 'original.pdf'
    with fitz.open() as source:
        page = source.new_page(width=500, height=800)
        page.insert_text((30, 40), 'CONSIGNEE ORIGINAL')
        source.save(filename)
    out = tmp_path / 'annotated.pdf'
    groups = [{'page': 0, 'field': 'Consignee', 'numbers': [1],
               'anchor': (30, 29, 150, 44),
               'text': 'CONSIGNEE CORRECTED\nSECOND LINE'}]
    # Exercise the actual headless worker contract; PyMuPDF runs in a
    # DIFFERENT process, not in an unsupported thread.
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'source': str(filename),
        'target': str(out), 'groups': groups, 'marks': []}), encoding='utf-8')
    ran = subprocess.run([sys.executable, str(ROOT / 'scripts/worker.py'),
                          '--worker', str(manifest)], capture_output=True,
                         text=True, timeout=15)
    assert ran.returncode == 0, ran.stderr
    assert out.exists()
    with fitz.open(filename) as unchanged, fitz.open(out) as annotated:
        assert 'CONSIGNEE ORIGINAL' in unchanged[0].get_text()
        assert 'CONSIGNEE CORRECTED' not in unchanged[0].get_text()
        assert 'CONSIGNEE CORRECTED' in annotated[0].get_text()
    with fitz.open(filename) as pdf:
        with pytest.raises(InterruptedError):
            write_inline_corrections(pdf, groups, [], tmp_path / 'cancelled.pdf',
                                     cancel_check=lambda: True)


def test_layout_dense_form_reserves_existing_words():
    with fitz.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        for y in range(20, 730, 14):
            page.insert_text((6, y), 'FIELD DESCRIPTION PACKAGES VALUE ORIGINAL 1234 A B C D E F', fontsize=8)
        anchor = page.search_for('DESCRIPTION')[0]
        groups = [{'page':0, 'field':'Cargo Description',
                   'numbers':[1], 'anchor':anchor,
                   'text':'CARGO REFERENCE\nADDITIONAL DETAIL'}]
        start = time.perf_counter()
        positions, height = layout_callouts(page, groups)
        assert time.perf_counter() - start < 3.0
        assert len(positions) == 1
        assert height >= 842
        if not positions[0].overflow:
            assert not any(positions[0].rect.intersects(fitz.Rect(w[:4]))
                           for w in page.get_text('words'))

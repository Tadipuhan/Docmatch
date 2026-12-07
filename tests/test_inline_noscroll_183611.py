"""v1.8.36.11: compact, readable inline callouts without scrollbars."""
from __future__ import annotations
from pathlib import Path
import ast
import json
import sys
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import (FONT_SIZE, LINE_HEIGHT,
                                       _measure_details, wrap_lines,
                                       write_inline_corrections)


def test_reference_keeps_all_whitespace_and_reduces_font():
    source = ('TONG SENG CO., LTD.\nFLAT 1106-7 NEW WORLD TOWER,\n'
              "16-18 QUEEN'S  ROAD CENTRAL,\nHK")
    lines, width, height, size, spacing = _measure_details({'text': source}, 595)
    assert size <= 6.0 < 7.25
    assert LINE_HEIGHT < 9.5
    assert height >= 17.7 + spacing * len(lines) + 3
    assert ''.join(lines) == source.replace('\n', '')
    assert '  ROAD' in ''.join(lines)
    assert 105 <= width <= 168


def test_editable_qt_has_no_scrollbars_and_text_metric_fit():
    ui = (ROOT / 'src/docmatch_app/ui/inspection/correction_preview.py').read_text('utf8')
    assert ast.parse(ui)
    assert 'def _fit_inline_editor_font(edit, preferred_px):' in ui
    assert 'edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)' in ui
    assert 'edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)' in ui
    assert 'edit.content_height_px()' in ui
    assert 'self.blockBoundingRect(block).height()' in ui
    assert 'self._fit_inline_editor_font(edit, preferred_px)' in ui
    assert 'edit.setPlainText(value)' in ui
    assert 'edit.textChanged.connect(lambda k=key, e=edit: self._note_changed(k, e))' in ui


def test_export_exact_multiline_and_metadata(tmp_path):
    raw = ('PT BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA,\n'
           'JL. SURYA UTAMA KAV. 8-13,\nON BEHALF OF\n'
           'BRIDGESTONE ASIA PACIFIC PTE. LTD.\n'
           'TIN No.: 001.000.118.8-092.000')
    original_path = tmp_path / 'input.pdf'
    output_path = tmp_path / 'output.pdf'
    layout_path = tmp_path / 'output.json'
    with fitz.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        page.insert_text((35, 35), 'SHIPPER')
        page.insert_text((35, 52), 'PT BRIDGESTONE TIRE INDONESIA')
        pdf.save(original_path)
    with fitz.open(original_path) as source:
        write_inline_corrections(source,
            [{'page': 0, 'field': 'Shipper', 'key': '0:shipper',
              'numbers': [1], 'text': raw, 'anchor': [35, 38, 190, 59]}],
            [], output_path, layout_target=layout_path)
    metadata = json.loads(layout_path.read_text('utf8'))
    assert len(metadata) == 1
    assert metadata[0]['text'] == raw
    assert metadata[0]['font_size'] <= 6
    assert metadata[0]['body_rect'][3] <= metadata[0]['rect'][3]
    assert 'line_height' in metadata[0]
    with fitz.open(output_path) as document:
        assert document[0].get_text().count('ON BEHALF OF') == 1
        for entry in raw.splitlines():
            # Wrapping may break long lines but must preserve the words.
            assert all(part in document[0].get_text().replace('\n', ' ')
                       for part in entry.split(' ') if part)

"""v1.8.36.10: source-faithful, directly editable ON callouts."""
from __future__ import annotations

from pathlib import Path
import ast
import json
import subprocess
import sys

import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections


SAMPLE_SOURCE = (
    'TONG SENG CO., LTD.\n'
    'FLAT 1106-7 NEW WORLD TOWER,\n'
    "16-18 QUEEN'S  ROAD CENTRAL,\n"
    'HK'
)


def build_source(tmp_path):
    path = tmp_path / 'swb.pdf'
    with fitz.open() as document:
        page = document.new_page(width=595, height=842)
        page.insert_text((20, 40), 'CONSIGNEE', fontsize=10)
        page.insert_text((20, 59), 'TONG SENG CO., LTD.', fontsize=9)
        page.insert_text((20, 73), 'ROOM 1106-07 NEW WORLD TOWER 1', fontsize=9)
        document.save(path)
    return path


def test_full_source_text_instead_of_compact_differences(tmp_path):
    path = build_source(tmp_path)
    with fitz.open(path) as source:
        group = {'page': 0, 'field': 'Consignee', 'numbers': [2],
                 'key': 'group:0:consignee', 'text': SAMPLE_SOURCE,
                 'anchor': (20, 49, 200, 75)}
        placements, height = layout_callouts(source[0], [group])
        assert len(placements) == 1
        placement = placements[0]
        # No line deleted merely because an identical substring was already
        # present in the examined PDF. Exact source remains in metadata.
        assert placement.group['inline_text'] == SAMPLE_SOURCE
        assert 'TONG SENG CO., LTD.' in placement.group['inline_text']
        assert "QUEEN'S  ROAD" in placement.group['inline_text']
        assert '\n' in placement.group['inline_text']
        assert height >= source[0].rect.height


def test_export_placement_metadata_and_full_text(tmp_path):
    path = build_source(tmp_path)
    note = {'page': 0, 'field': 'Consignee', 'numbers': [2],
            'key': 'group:0:consignee', 'text': SAMPLE_SOURCE,
            'anchor': (20, 49, 200, 75)}
    target = tmp_path / 'inline.pdf'
    metadata = tmp_path / 'inline.layout.json'
    with fitz.open(path) as source:
        write_inline_corrections(source, [note], [], target, layout_target=metadata)
    placement = json.loads(metadata.read_text(encoding='utf-8'))
    assert len(placement) == 1
    data = placement[0]
    assert data['key'] == 'group:0:consignee'
    assert data['text'] == SAMPLE_SOURCE
    assert len(data['body_rect']) == 4
    assert data['body_rect'][0] < data['body_rect'][2]
    with fitz.open(target) as document:
        content = document[0].get_text()
        assert 'TONG SENG CO., LTD.' in content
        assert 'FLAT 1106-7' in content
        assert 'HK' in content
        assert 'CONSIGNEE' in content


def test_worker_produces_editable_layout_manifest(tmp_path):
    path = build_source(tmp_path)
    output = tmp_path / 'worker.pdf'
    layout_output = tmp_path / 'worker.layout.json'
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({
        'source': str(path), 'target': str(output),
        'layout_target': str(layout_output),
        'groups': [{'page': 0, 'field': 'Consignee',
                    'numbers': [2], 'key': 'group:0:consignee',
                    'text': SAMPLE_SOURCE, 'anchor': [20, 49, 200, 75]}],
        'marks': []
    }), encoding='utf-8')
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/worker.py'),
                             '--worker', str(manifest)], text=True,
                            capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert output.exists()
    assert json.loads(layout_output.read_text(encoding='utf-8'))[0]['text'] == SAMPLE_SOURCE


def test_on_editor_reuses_off_override_and_preserves_all_characters():
    preview = (ROOT / 'src/docmatch_app/ui/inspection/correction_preview.py').read_text(encoding='utf-8')
    assert ast.parse(preview)
    assert "('page', 'field', 'numbers', 'text', 'key', 'leader_style')" in preview
    assert "'layout_target': str(target) + '.layout.json'" in preview
    assert 'self._render_inline_editors(display_zoom)' in preview
    assert 'value = str(self.host.note_overrides.get(key, original))' in preview
    assert 'edit.setPlainText(value)' in preview
    assert 'edit.textChanged.connect(lambda k=key, e=edit: self._note_changed(k, e))' in preview
    assert 'self.host.note_overrides[key] = new_text' in preview
    assert "if self.host.waybill_mode and not self.inline_switch.isChecked():" in preview
    assert 'self.host.export_waybill_inline_pdf(' in preview
    assert 'self.host.export_waybill_notes_pdf(' in preview
    # Worker remains a separate process; do not reintroduce UI blocking.
    assert 'process.start(sys.executable, args)' in preview

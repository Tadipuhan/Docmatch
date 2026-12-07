"""Compact, right-first inline notes; no changes to the editable OFF view."""
from pathlib import Path
import sys
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import (_measure,layout_callouts,
                                        write_inline_corrections,
                                        FONT_SIZE, MIN_BOX_WIDTH, MAX_BOX_WIDTH)


def test_compact_style_retains_full_text_and_readability():
    note = 'TIN No.: 001.000.118.8-092.000\nON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD.'
    lines, width, height = _measure({'text': note}, 595)
    assert 5.5 <= FONT_SIZE <= 6.5
    assert MIN_BOX_WIDTH <= width <= MAX_BOX_WIDTH < 175
    assert ''.join(lines).replace(' ', '') == note.replace('\n', '').replace(' ', '')
    assert '001.000.118.8-092.000' in '\n'.join(lines), 'Do not break the Tax ID'
    assert height < 90


def test_right_side_first_when_blank_and_still_avoids_words():
    with fitz.open() as doc:
        p = doc.new_page(width=595, height=842)
        p.insert_text((28, 75), 'CONSIGNEE ORIGINAL VALUE', fontsize=10)
        word = p.search_for('ORIGINAL')[0]
        groups = [{'page': 0, 'field':'Consignee', 'numbers':[1],
                   'text':'CONSIGNEE CORRECTED', 'anchor':tuple(word)}]
        layouts, height = layout_callouts(p, groups)
        assert height == 842
        b = layouts[0].rect
        assert b.x0 > word.x1, 'Primary callout should be on the RIGHT'
        assert b.x0 - word.x1 <= 55  # adjacent VALUE word also needs protection
        assert abs(b.y0 - word.y0) <= 20
        assert not layouts[0].overflow
        assert not any(b.intersects(fitz.Rect(w[:4])) for w in p.get_text('words'))


def test_fallback_does_not_cover_any_existing_text_or_truncate_note(tmp_path):
    note = 'ORIGINAL REPLACEMENT\nSECOND LINE\nTHIRD LINE'
    with fitz.open() as doc:
        p = doc.new_page(width=260, height=280)
        for y in range(18, 270, 14):
            p.insert_text((5,y),'DENSE FORM FIELD VALUE 123456789',fontsize=8)
        rect = p.search_for('VALUE')[0]
        groups = [{'page':0, 'field':'Cargo Description', 'numbers':[5],
                   'text':note, 'anchor':tuple(rect), 'manual_note':True}]
        layouts, height = layout_callouts(p,groups)
        assert layouts and layouts[0].overflow
        assert layouts[0].rect.y0 > 280
        assert height > 280
        path=tmp_path/'result.pdf'
        write_inline_corrections(doc,groups,[],path)
        with fitz.open(path) as out:
            assert out[0].rect.height > 280
            contents = out[0].get_text()
            for line in note.splitlines():
                assert line in contents


def test_off_editor_remains_untouched():
    p=(ROOT/'src/docmatch_app/ui/inspection/correction_preview.py').read_text('utf-8')
    assert "QPushButton('Anotasi Langsung: OFF')" in p
    assert 'self.inline_switch.setChecked(False)' in p
    assert 'not self.inline_switch.isChecked()' in p

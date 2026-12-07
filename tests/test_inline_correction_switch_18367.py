"""v1.8.36.7: editable margin mode OFF; on-page red callouts mode ON."""
from pathlib import Path
import ast
import sys
import pymupdf as fitz
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import (write_inline_corrections,layout_callouts,
                                        compact_correction,wrap_lines)


def test_switch_is_off_by_default_and_changes_both_preview_and_pdf_exports():
    preview=(ROOT/'src/docmatch_app/ui/inspection/correction_preview.py').read_text(encoding='utf-8')
    app=(ROOT/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')
    ast.parse(preview);ast.parse(app)
    assert "QPushButton('Anotasi Langsung: OFF')" in preview
    assert "self.inline_switch.setChecked(False)" in preview
    assert 'self.inline_switch.toggled.connect(self._change_note_style)' in preview
    assert 'if self.inline_switch.isChecked():' in preview
    assert 'self.host.export_waybill_inline_pdf(' in preview
    assert 'self.host.export_waybill_notes_pdf(' in preview
    assert 'not self.inline_switch.isChecked()' in preview  # Old editors only while OFF
    assert 'self.export_waybill_inline_pdf if' in app
    assert "'inline_correction_notes':self.correction_preview.inline_switch.isChecked()" in app


def test_compact_note_preserves_missed_lines_and_source_newlines():
    pdf="PT BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA\nKAB. KARAWANG"
    note="PT BRIDGESTONE TIRE INDONESIA\nON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD."
    assert compact_correction(note,pdf)=="ON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD."
    assert wrap_lines('A  B\nC',200)==['A  B','C']


def test_inline_writer_does_not_cover_existing_text_or_images(tmp_path):
    src=fitz.open()
    page=src.new_page(width=590,height=800)
    page.insert_text((36,60),'SHIPPER - ORIGINAL',fontsize=12)
    page.insert_text((36,108),'CONSIGNEE - ORIGINAL',fontsize=12)
    anchor=fitz.Rect(page.search_for('ORIGINAL')[0])
    original_text=page.get_text()
    original_page_count=len(src)
    groups=[{'page':0,'field':'Shipper','numbers':[1],
             'text':'NEW REFERENCE ADDRESS\nNEW STREET NO. 5',
             'anchor':anchor,'key':'group:0:shipper'}]
    marks=[{'page':0,'id':1,'kind':'Perubahan','rect':anchor}]
    placements,_=layout_callouts(page,groups)
    for p in placements:
        assert all(not p.rect.intersects(fitz.Rect(w[:4])) for w in page.get_text('words'))
    out=tmp_path/'inline.pdf'
    write_inline_corrections(src,groups,marks,out)
    assert len(src)==original_page_count
    assert src[0].get_text()==original_text
    with fitz.open(out) as doc:
        text=doc[0].get_text()
        assert 'SHIPPER - ORIGINAL' in text
        assert '#01  Shipper' in text
        assert 'NEW REFERENCE ADDRESS' in text
        assert len(doc)==1
    src.close()


def test_dense_page_uses_safe_extension_instead_of_covering_words(tmp_path):
    src=fitz.open()
    page=src.new_page(width=320,height=340)
    for y in range(15,340,13):
        page.insert_text((5,y),'A BUSY DOCUMENT LINE OCCUPIES THE AVAILABLE SPACE',fontsize=8)
    anchor=fitz.Rect(page.search_for('BUSY')[0])
    groups=[{'page':0,'field':'Cargo Description','numbers':[3],
             'text':'CORRECTED DESCRIPTION\nLINE 2','anchor':anchor}]
    placements,height=layout_callouts(page,groups)
    assert placements[0].overflow
    assert height>340
    out=tmp_path/'dense.pdf'
    write_inline_corrections(src,groups,[],out)
    with fitz.open(out) as annotated:
        assert annotated[0].rect.height>340
        assert 'CORRECTED DESCRIPTION' in annotated[0].get_text()
    src.close()

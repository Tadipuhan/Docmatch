"""Regression: ONE-style upper-right whitespace must beat distant cargo cells."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections


def test_one_shipper_prefers_upper_reference_space(tmp_path):
    text = 'PT. BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA\nJL. SURYA UTAMA KAV. 8-13\nKEL. KUTAMEKAR, KEC. CIAMPEL\nKAB. KARAWANG\nJAWA BARAT 41363'
    with fitz.open() as doc:
        page = doc.new_page(width=595, height=842)
        for y in range(45, 385, 12):
            page.insert_text((27,y), 'PT. BRIDGESTONE TIRE INDONESIA ORIGINAL FIELD VALUE', fontsize=9)
        for y in range(175, 810, 12):
            page.insert_text((335,y), 'CARRIER TERMS AND CONDITIONS ORIGINAL', fontsize=9)
        anchor = page.search_for('PT.')[0]
        groups = [{'page':0,'field':'Shipper','numbers':[1],'anchor':anchor,'text':text,'key':'group:0:shipper'}]
        placements, height = layout_callouts(page, groups)
        rect = placements[0].rect
        assert rect.x0 > 290 and rect.y0 < 100
        assert not placements[0].overflow and height == 842
        assert not any(rect.intersects(fitz.Rect(w[:4])) for w in page.get_text('words'))
        out = tmp_path/'one_inline.pdf'
        write_inline_corrections(doc, groups, [], out)
        with fitz.open(out) as result:
            assert '#01  Shipper' in result[0].get_text()
            assert 'JAWA BARAT 41363' in result[0].get_text()


def test_editor_pixel_fit_when_qt_available(monkeypatch):
    import pytest
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    if not hasattr(QApplication, 'instance'):
        pytest.skip('PySide6 test stub, not a real Qt runtime')
    from docmatch_app.ui.inspection.correction_preview import CompactEditor, CorrectionPreview
    app = QApplication.instance() or QApplication([])
    edit = CompactEditor()
    edit.resize(125, 90)
    edit.setPlainText('PT BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA\nJL SURYA UTAMA\nKARAWANG')
    edit.show()
    app.processEvents()
    assert CorrectionPreview._fit_inline_editor_font(edit, 20)
    assert edit.content_height_px() <= edit.viewport().height() - 2
    assert edit.font().pixelSize() < 20
    edit.close()

import json
from pathlib import Path
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections


def test_manual_layout_override_moves_callout(tmp_path):
    src = fitz.open()
    page = src.new_page(width=300, height=220)
    page.insert_text((30, 40), 'SHIPPER')
    page.insert_text((30, 60), 'PT TEST COMPANY')
    group = {
        'page': 0,
        'field': 'Shipper',
        'numbers': [1],
        'text': 'PT TEST COMPANY\nJAKARTA',
        'anchor': [30, 52, 130, 68],
        'outline': [30, 52, 130, 68],
        'profile': 'waybill_evergreen',
        'key': 'group:0:shipper',
    }
    target = tmp_path / 'out.pdf'
    layout = tmp_path / 'out.layout.json'
    write_inline_corrections(src, [group], [], target, layout_target=layout,
                             manual_layouts={'0|group:0:shipper': {'x0': 150, 'y0': 20}})
    items = json.loads(layout.read_text(encoding='utf-8'))
    assert items and abs(items[0]['rect'][0] - 150) < 0.1
    assert abs(items[0]['rect'][1] - 20) < 0.1
    src.close()

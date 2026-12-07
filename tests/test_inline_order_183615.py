"""v1.8.36.15: inline annotation cards follow top-to-bottom reading order."""
from pathlib import Path
import sys
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import layout_callouts


def test_inline_callouts_follow_top_to_bottom_field_order_even_if_input_is_reversed():
    with fitz.open() as doc:
        page = doc.new_page(width=595, height=842)
        page.insert_text((35, 70), 'SHIPPER ORIGINAL VALUE', fontsize=12)
        page.insert_text((35, 170), 'CONSIGNEE ORIGINAL VALUE', fontsize=12)
        shipper = fitz.Rect(page.search_for('ORIGINAL')[0])
        consignee = fitz.Rect(page.search_for('ORIGINAL')[1])
        groups = [
            {'page': 0, 'field': 'Consignee', 'numbers': [2],
             'text': 'TONG SENG CO., LTD.\nCENTRAL, HONG KONG', 'anchor': tuple(consignee)},
            {'page': 0, 'field': 'Shipper', 'numbers': [1],
             'text': 'PT BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA\nKARAWANG',
             'anchor': tuple(shipper)},
        ]
        placements, _ = layout_callouts(page, groups)
        ordered = [(p.group.get('numbers') or [0])[0] for p in placements]
        assert ordered == [1, 2]
        assert placements[0].rect.y0 <= placements[1].rect.y0

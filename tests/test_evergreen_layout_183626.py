import os
from pathlib import Path
import pytest
import pymupdf as fitz
from docmatch_app.core.comparison.waybill_rules import extract, compare_waybills
from docmatch_app.documents.references.pl_si_reference import extract_pl_si
from docmatch_app.annotations.inline_correction_callouts import layout_callouts


def test_evergreen_real_shipper_callout_prefers_near_field(tmp_path):
    base = Path(os.environ.get('DOCMATCH_EVERGREEN_SAMPLE_DIR', '/mnt/data'))
    si, pl, swb = [base / n for n in ['SI_26BY2MY1A.pdf', 'PL 26BY2MY1A.pdf', 'SWB 26BY2MY1A (DRAFT).pdf']]
    if not all(p.exists() for p in (si, pl, swb)):
        pytest.skip('Optional real Evergreen sample')
    ref, _ = extract_pl_si(si, pl)
    diffs, locations = compare_waybills(None, swb, profile='waybill_evergreen', reference_records=ref, matched_locations=[])
    shipper_group = None
    for i, d in enumerate(diffs, 1):
        if d.field != 'Shipper':
            continue
        hits = [h for h in locations[i-1][1]['hits'] if h['page'] == 0]
        if not hits:
            continue
        shipper_group = {'page': 0, 'field': d.field, 'numbers': [i], 'text': d.reference_text,
                         'anchor': hits[0]['rect'], 'profile': 'waybill_evergreen', 'key': d.field}
        break
    if shipper_group is None:
        pytest.skip('No shipper difference found in optional sample')
    with fitz.open(swb) as doc:
        placements, _ = layout_callouts(doc[0], [shipper_group])
    assert placements
    rect = placements[0].rect
    page_w = fitz.open(swb)[0].rect.width
    assert rect.x0 < page_w * 0.72, (rect.x0, page_w)

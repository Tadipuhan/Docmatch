"""Regression for the shared ANL/CNC/CMA annotation layout.

Optional real samples: set DOCMATCH_ANL_SAMPLE_DIR to the directory containing
four supplied SWBs. Source PDFs are intentionally not bundled in the archive.
"""
import os
from pathlib import Path
import sys
from collections import defaultdict
import pytest
import pymupdf as fitz
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docmatch_app.carriers.anl_cnc_cma.anl_form import extract_anl_form
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections, _segments_cross, _segment_hits_rect

SAMPLES = ['ANL_DRAFT SWB 26BX3AL1A.pdf','ANL_DRAFT SWB 26BX3AL5F.pdf','ANL_SWB_26B63EM4 (DRAFT).pdf','CNC_SWB 26B92HK1 (FINAL).pdf']

@pytest.mark.parametrize('name', SAMPLES)
def test_real_family_layout(name, tmp_path):
    base = os.environ.get('DOCMATCH_ANL_SAMPLE_DIR')
    if not base or not (Path(base)/name).is_file():
        pytest.skip('Optional real SWB sample not available')
    with fitz.open(Path(base)/name) as source:
        fields=['Shipper','Consignee','Notify Party','Cargo Description']
        records=extract_anl_form(source, fields)
        groups=[]; marks=[]
        for i,field in enumerate(fields,1):
            words=records[field]['words']; rows=defaultdict(list)
            for v in words:
                rows[round(v['rect'].y0/3)].append(v['word'])
            text='\n'.join(' '.join(r) for r in rows.values())
            if field=='Shipper': text+='\nINDONESIA\nON BEHALF OF BRIDGESTONE ASIA PACIFIC PTE. LTD.'
            if field=='Cargo Description': text='731 TIRES\nBRIDGESTONE BRAND TIRES\nREF NO. : TEST\nFREIGHT PREPAID'
            anchor=tuple(words[0]['rect'])
            groups.append(dict(page=0,field=field,numbers=[i],text=text,anchor=anchor,rectangles=[anchor],profile='waybill_anl',key=field))
            marks.append(dict(page=0,id=i,rect=anchor,kind='Perubahan'))
        page=source[0]; before=page.get_text(); placements,height=layout_callouts(page,groups)
        obstacles=[fitz.Rect(w[:4]) for w in page.get_text('words')]+[fitz.Rect(i['bbox']) for i in page.get_image_info()]
        assert len(placements)==4 and height==page.rect.height
        assert all(not p.rect.intersects(r) for p in placements for r in obstacles)
        assert all(not a.rect.intersects(b.rect) for i,a in enumerate(placements) for b in placements[i+1:])
        assert [p.group['numbers'][0] for p in placements]==[1,2,3,4]
        assert all(a.rect.y0<b.rect.y0 for a,b in zip(placements,placements[1:]))
        assert all(p.rect.y1 <= page.rect.height*.288+0.1 for p in placements[:3])
        assert all(not p.overflow for p in placements)
        assert placements[0].rect.x0 < page.rect.width*.474
        target=tmp_path/'annotated.pdf'; meta=tmp_path/'layout.json'
        write_inline_corrections(source,groups,marks,target,layout_target=meta)
        assert source[0].get_text()==before
        with fitz.open(target) as output:
            assert len(output)==len(source)
            for field in fields: assert field in output[0].get_text()
            assert 'ON BEHALF OF' in output[0].get_text()
        import json
        data=json.loads(meta.read_text(encoding="utf-8"))
        assert [d['text'] for d in data]==[g['text'] for g in groups]


def test_unsafe_leaders_are_detected():
    a,b,c,d=map(lambda xy:fitz.Point(*xy),[(0,0),(10,10),(0,10),(10,0)])
    assert _segments_cross(a,b,c,d)
    assert _segment_hits_rect(a,b,fitz.Rect(4,4,6,6))
    assert not _segment_hits_rect(a,b,fitz.Rect(4,0,6,2))

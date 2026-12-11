"""v1.8.36.14: ON never falls back to the old non-numbered layout."""
from pathlib import Path
import json
import sys
import pymupdf as fitz
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import (layout_callouts,write_inline_corrections,
                                        INLINE_LAYOUT_STYLE)

def test_single_and_multi_use_the_same_style(tmp_path):
    with fitz.open() as d:
        p=d.new_page(width=540,height=680)
        p.insert_text((15,65),'SHIPPER ORIGINAL',fontsize=10)
        p.insert_text((15,175),'CONSIGNEE ORIGINAL',fontsize=10)
        groups=[
            {'page':0,'field':'Shipper','numbers':[1],'key':'s',
             'anchor':[15,54,180,90], 'text':'PT BRIDGESTONE\nTAX ID 001'},
            {'page':0,'field':'Consignee','numbers':[2],'key':'c',
             'anchor':[15,165,190,200], 'text':'TONG SENG\nHONG KONG'},
        ]
        for selection in ([groups[0]], list(reversed(groups))):
            positions,height=layout_callouts(p,selection)
            assert all(x.right_lane and x.rect.x0>p.rect.width for x in positions)
            assert [x.group['field'] for x in positions]==[g['field'] for g in groups[:len(selection)]]
            assert all(x.rect.y1<y.rect.y0 for x,y in zip(positions,positions[1:]))
            assert height==680
            name=tmp_path/('one.pdf' if len(selection)==1 else 'two.pdf')
            write_inline_corrections(d,selection,[],name,layout_target=str(name)+'.layout.json')
            with fitz.open(name) as out:
                body=out[0].get_text()
                assert out[0].rect.width >= 540
                assert 'PT BRIDGESTONE' in body
                if len(selection)==2:
                    assert 'TONG SENG' in body
                # Targeted proofing no longer prints a full numbered sidebar.
                assert out.metadata.get('keywords')==INLINE_LAYOUT_STYLE
            rows=json.loads(Path(str(name)+'.layout.json').read_text(encoding="utf-8"))
            assert len(rows)==len(selection)
            assert all(x['style']==INLINE_LAYOUT_STYLE for x in rows)

def test_preview_rejects_stale_worker_outputs_and_off_mode_is_unchanged():
    src=(ROOT/'correction_preview.py').read_text(encoding='utf-8')
    assert "self.inline_switch.setChecked(False)" in src
    assert "self.host.export_waybill_notes_pdf(" in src
    assert "self.host.export_waybill_inline_pdf(" in src
    assert "INLINE_LAYOUT_STYLE not in" in src
    assert "self._preview_mode = 'inline'" in src

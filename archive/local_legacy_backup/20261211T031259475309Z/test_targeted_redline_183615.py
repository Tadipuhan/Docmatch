"""v1.8.36.15: the user's requested paper-proof corrections, not a right sidebar."""
from pathlib import Path
import sys, json
import pymupdf as fitz
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import (minimal_redline_text,layout_redline_callouts,
                                         write_inline_corrections,INLINE_LAYOUT_STYLE)


def source_with_footer():
    src=fitz.open()
    p=src.new_page(width=595,height=842)
    p.insert_text((25,24),'SHIPPER',fontsize=8)
    p.insert_text((25,38),'PT BRIDGESTONE TIRE INDONESIA',fontsize=8)
    p.insert_text((25,50),'KAWASAN INDUSTRI SURYACIPTA,',fontsize=8)
    p.insert_text((25,62),'KAB. KARAWANG',fontsize=8)
    p.insert_text((25,91),'CONSIGNEE',fontsize=8)
    p.insert_text((25,107),'TONG SENG CO., LTD.',fontsize=8)
    p.insert_text((25,120),'ROOM 1106-07 NEW WORLD TOWER',fontsize=8)
    p.insert_text((25,155),'NOTIFY PARTY',fontsize=8)
    # Similar language in an unrelated footer MUST NOT suppress a missing Shipper addition.
    p.insert_text((30,680),'ON BEHALF OF THE CARRIER',fontsize=8)
    return src


def test_minimal_redline_preserves_reference_line_format():
    source='PT BRIDGESTONE TIRE INDONESIA\nON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD.'
    examined='PT BRIDGESTONE TIRE INDONESIA\nKAB KARAWANG'
    assert minimal_redline_text(source,examined)=='ON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD.'


def test_legal_footer_not_confused_with_shipper_field():
    with source_with_footer() as src:
        p=src[0]
        groups=[dict(page=0,field='Shipper',numbers=[1],key='s',
                     text='PT BRIDGESTONE TIRE INDONESIA\nON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD.',
                     anchor=[25,25,190,42])]
        placements,height,expected_width=layout_redline_callouts(p,groups)
        assert 'ON BEHALF OF' in placements[0].group['inline_text']
        assert 'PT BRIDGESTONE' not in placements[0].group['inline_text']
        assert placements[0].rect.x0 < p.rect.width
        assert expected_width == p.rect.width
        assert height == p.rect.height


def test_export_only_changed_text_and_is_editable(tmp_path):
    with source_with_footer() as src:
        original = src[0].get_text()
        anchor=list(src[0].search_for('PT BRIDGESTONE')[0])
        groups=[dict(page=0,field='Shipper',numbers=[1],key='group:0:shipper',
                     text='PT BRIDGESTONE TIRE INDONESIA\nON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD.',
                     anchor=anchor)]
        pdf=tmp_path/'annotated.pdf'
        meta=tmp_path/'layout.json'
        write_inline_corrections(src,groups,[],pdf,layout_target=meta)
        assert src[0].get_text()==original
    with fitz.open(pdf) as d:
        assert d[0].rect.width==595
        assert d[0].get_text().count('PT BRIDGESTONE TIRE INDONESIA')==1
        assert 'ON BEHALF OF' in d[0].get_text()
        assert d.metadata['keywords']==INLINE_LAYOUT_STYLE
    data=json.loads(meta.read_text(encoding="utf-8"))
    assert data[0]['text']=='ON BEHALF OF\nBRIDGESTONE ASIA PACIFIC PTE. LTD.'
    assert data[0]['reference_text'].startswith('PT BRIDGESTONE TIRE INDONESIA')
    assert data[0]['rect'][0]<595
    assert data[0]['body_rect'][2]<=data[0]['rect'][2]


def test_inline_override_changes_only_micro_edit(tmp_path):
    with source_with_footer() as source:
        target=tmp_path/'override.pdf'
        meta=tmp_path/'override.json'
        write_inline_corrections(source,[dict(page=0,field='Consignee',numbers=[2],
          key='group:0:consignee',text='TONG SENG CO., LTD.\nFLAT 1106-7 NEW WORLD TOWER,',
          inline_override='GANTI: FLAT 1106-7',anchor=[25,98,145,115])],[],target,layout_target=meta)
    d=json.loads(meta.read_text(encoding="utf-8"))[0]
    assert d['text']=='GANTI: FLAT 1106-7'
    assert d['reference_text'].startswith('TONG SENG CO.')
    with fitz.open(target) as pdf:
        assert 'GANTI: FLAT 1106-7' in pdf[0].get_text()


def test_gui_edit_does_not_replace_complete_off_reference():
    app=(ROOT/'docmatch.py').read_text(encoding="utf-8")
    ui=(ROOT/'correction_preview.py').read_text(encoding="utf-8")
    assert "self.inline_micro_overrides=data.get('inline_micro_overrides',{})" in app
    assert "'inline_micro_overrides':self.inline_micro_overrides" in app
    assert "'inline_override'] = self.inline_micro_overrides.get" in app
    assert "self.host.inline_micro_overrides[key] = new_text" in ui
    assert "self.host.note_overrides[key] = new_text" in ui  # OFF remains independent

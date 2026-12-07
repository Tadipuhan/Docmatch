"""Regressions: no criss-cross connectors and CNC agent not confused with goods."""
from pathlib import Path
import sys
import pymupdf as fitz

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docmatch_app.annotations.inline_correction_callouts import layout_callouts,write_inline_corrections
from docmatch_app.carriers.anl_cnc_cma.anl_form import extract_anl_form


def groups_from_page(page):
    regions=[('Shipper',1,40),('Consignee',2,155),('Notify Party',3,280)]
    out=[]
    for name,number,y in regions:
        page.insert_text((25,y+12),name.upper()+': ORIGINAL',fontsize=9)
        out.append({'page':0,'field':name,'numbers':[number],
            'key':f'group:0:{name.lower()}',
            'anchor':[25,y,180,y+28],
            'text':name+' corrected\nline two\nline three'})
    return out


def test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order(tmp_path):
    with fitz.open() as source:
        page=source.new_page(width=595,height=842)
        groups=groups_from_page(page)
        placements,height=layout_callouts(page,[groups[2],groups[0],groups[1]])
        assert [p.group['field'] for p in placements]==['Shipper','Consignee','Notify Party']
        assert all(p.right_lane and p.rect.x0 > page.rect.width for p in placements)
        assert all(a.rect.y1 < b.rect.y0 for a,b in zip(placements,placements[1:]))
        assert height==842
        target=tmp_path/'review.pdf'
        write_inline_corrections(source,[groups[2],groups[0],groups[1]],[],target)
    with fitz.open(target) as out:
        paper=out[0]
        assert paper.rect.width>=595
        assert paper.rect.height==842
        assert 'line two' in paper.get_text()
        assert 'line three' in paper.get_text()
        # The new annotation style does not automatically create a sidebar.


def test_agent_is_not_cargo_but_is_retained_separately():
    with fitz.open() as source:
        page=source.new_page(width=595,height=842)
        # Build synthetic CNC word positions inside the actual goods cell.
        page.insert_text((177,330),'731 PIECE(S)',fontsize=9)
        page.insert_text((177,345),'731 TIRES',fontsize=9)
        page.insert_text((177,390),'DISCHARGE PORT AGENT:',fontsize=9)
        page.insert_text((177,405),'CMA CGM (HONG KONG) LIMITED',fontsize=9)
        page.insert_text((177,420),'RM 1801A&1805-1808 18F TOWER B',fontsize=9)
        result=extract_anl_form(source,{'Cargo Description'})['Cargo Description']
        assert '731 PIECE(S)' in result['text']
        assert 'DISCHARGE' not in result['text']
        assert 'CMA CGM' in result['auxiliary_sections']['Discharge Port Agent']['text']
        assert len(result['auxiliary_sections']['Discharge Port Agent']['words'])>3


def test_actual_cnc_if_present():
    path=Path('/mnt/data/SWB 26BX2HK1.pdf')
    if not path.exists():
        return
    with fitz.open(path) as doc:
        record=extract_anl_form(doc,{'Cargo Description'})['Cargo Description']
    assert '731 PIECE(S)' in record['text']
    assert 'DISCHARGE PORT AGENT' not in record['text']
    assert 'CMA CGM (HONG KONG) LIMITED' in record['auxiliary_sections']['Discharge Port Agent']['text']

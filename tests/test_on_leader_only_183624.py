import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, _leader_path, Callout, _segment_hits_rect

def test_blocked_direct_route_uses_alternative():
    p=Callout({},fitz.Rect(100,30,150,70),[],fitz.Rect(10,30,30,70))
    obstacle=fitz.Rect(45,45,75,55)
    path=_leader_path(p,[obstacle],[])
    assert all(not _segment_hits_rect(a,b,obstacle) for a,b in zip(path,path[1:]))

def test_on_export_has_leader_and_no_standalone_badge(tmp_path):
    with fitz.open() as src:
        page=src.new_page(width=595,height=842)
        page.insert_text((20,55),'ORIGINAL ADDRESS')
        a=page.search_for('ORIGINAL ADDRESS')[0]
        target=tmp_path/'out.pdf'
        write_inline_corrections(src,[dict(page=0,profile='waybill_anl',field='Shipper',numbers=[1],anchor=tuple(a),text='UPDATED ADDRESS')],[],target)
        with fitz.open(target) as out:
            p=out[0]
            assert p.get_text().count('#01')==1
            assert any(i[0]=='l' for d in p.get_drawings() for i in d['items'])

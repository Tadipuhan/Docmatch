import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, _legacy_anl_layout, _should_strike_mark

def test_simple_anl_uses_legacy_geometry():
    with fitz.open() as d:
        p=d.new_page(width=595,height=842)
        p.insert_text((20,55),'ORIGINAL ADDRESS')
        a=p.search_for('ORIGINAL ADDRESS')[0]
        g=[dict(profile='waybill_anl',field='Shipper',numbers=[1],anchor=tuple(a),text='UPDATED ADDRESS')]
        old,h=_legacy_anl_layout(p,g)
        actual,h2=layout_callouts(p,g)
        assert h==h2 and old[0].rect==actual[0].rect
        assert _should_strike_mark(g[0],{'kind':'Perubahan'})

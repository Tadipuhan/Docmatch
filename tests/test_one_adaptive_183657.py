import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections


def test_one_dense_addresses_and_cargo(tmp_path):
    with fitz.open() as doc:
        page=doc.new_page(width=595,height=842)
        data=[('Shipper',30,80,'SHIPPER COMPANY'),('Consignee',30,150,'CONSIGNEE COMPANY'),('Notify Party',30,215,'NOTIFY COMPANY'),('Booking Number',350,80,'JKTG1234'),('Vessel / Voyage',30,300,'VESSEL 123N'),('Container & Seal',30,380,'CAJU1234567'),('Quantity',160,410,'2200 PCS'),('Cargo Description',220,430,'CARGO CONTENT'),('Gross Weight',450,410,'12000 KGS'),('Gross Measurement',530,410,'65 CBM'),('Invoice Number',220,460,'INV 123')]
        groups=[]
        for i,(field,x,y,text) in enumerate(data,1):
            page.insert_text((x,y),text,fontsize=9)
        for i,(field,x,y,text) in enumerate(data,1):
            a=page.search_for(text)[0]
            groups.append(dict(page=0,field=field,profile='waybill_one',numbers=[i],text='Corrected '+field,anchor=a,rectangles=[a],key=field))
        cards,h=layout_callouts(page,groups)
        assert h==page.rect.height
        assert len(cards)==len(groups)
        assert all(page.rect.contains(c.rect) and not c.overflow for c in cards)
        assert not any(c.rect.intersects(d.rect) for i,c in enumerate(cards) for d in cards[i+1:])
        for c in cards[:3]:
            assert 0<c.rect.x0-c.anchor.x1<=12
            assert min(c.rect.y1,c.anchor.y1)>max(c.rect.y0,c.anchor.y0)
        assert all(not c.rect.intersects(fitz.Rect(g['anchor'])) for c in cards for g in groups)
        out=tmp_path/'one.pdf'
        write_inline_corrections(doc,groups,[],out)
        with fitz.open(out) as result:
            assert result[0].rect==page.rect
            assert '#01' in result[0].get_text()

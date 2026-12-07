import fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts

def test_evergreen_dense_independent_cards():
    with fitz.open() as d:
        page=d.new_page(width=595,height=842)
        groups=[]
        for i,(field,x,y) in enumerate([('Shipper',20,90),('Consignee',20,160),('Notify Party',20,230),('Vessel',20,315),('Voyage Number',120,315),('Container & Seal',20,410),('Cargo Description',210,440),('Weight & Measurement',450,380),('Invoice Number',210,475)],1):
            page.insert_text((x,y),'VALUE')
            groups.append(dict(page=0,field=field,numbers=[i],text='Corrected value '+str(i),anchor=[x,y-10,x+40,y+2],profile='waybill_evergreen',key=field))
        cards,height=layout_callouts(page,groups)
        assert len(cards)==len(groups) and height==842
        assert all(page.rect.contains(c.rect) and not c.overflow for c in cards)
        assert all(not a.rect.intersects(b.rect) for i,a in enumerate(cards) for b in cards[i+1:])
        assert all(not c.rect.intersects(fitz.Rect(g['anchor'])) for c in cards for g in groups)

import fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts
from docmatch_app.core.comparison.waybill_rules import meratus_layout

def test_meratus_bl_dense_cards():
    with fitz.open() as doc:
        p=doc.new_page(width=641,height=828)
        p.insert_text((60,20),'Shipper',fontsize=9)
        assert meratus_layout(p)=='bl'
        groups=[]
        for n,(x,y) in enumerate([(60,40),(60,120),(60,190),(60,290),(165,290),(60,320),(260,380),(260,420),(205,570),(305,700)],1):
            p.insert_text((x,y),'VALUE',fontsize=9)
            a=fitz.Rect(x,y-10,x+32,y+2)
            groups.append(dict(page=0,field=f'Field {n}',numbers=[n],text='CORRECT VALUE',anchor=list(a),profile='waybill_meratus',key=str(n)))
        placements,h=layout_callouts(p,groups,protected_marks=[fitz.Rect(g['anchor']) for g in groups])
        assert h==828 and len(placements)==10
        assert all(p.rect.contains(a.rect) and a.group.get('_maersk_dense') for a in placements)
        assert all(not a.rect.intersects(b.rect) for i,a in enumerate(placements) for b in placements[i+1:])
        assert all(not a.rect.intersects(fitz.Rect(g['anchor'])) for a in placements for g in groups)

import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, CARD_GAP


def test_number_order_and_clearance_for_many_cards():
    with fitz.open() as doc:
        page=doc.new_page(width=595,height=842)
        groups=[]
        for i in range(1,9):
            y=35+i*55
            page.insert_text((20,y),f'VALUE {i}',fontsize=10)
            groups.append({'page':0,'field':f'Field {i}','numbers':[i], 'text':'CORRECT VALUE\nDETAIL', 'anchor':(20,y-10,70,y+2)})
        cards,h=layout_callouts(page,list(reversed(groups)))
        assert [c.group['numbers'][0] for c in cards]==list(range(1,9))
        assert all(b.rect.y0-a.rect.y0>=CARD_GAP-.01 for a,b in zip(cards,cards[1:]))
        for i,a in enumerate(cards):
            assert not any(a.rect.intersects(fitz.Rect(w[:4])) for w in page.get_text('words'))
            for b in cards[i+1:]:
                assert not a.rect.intersects(b.rect)
        assert h==842


def test_ids_not_changed_when_anchor_order_differs():
    with fitz.open() as doc:
        page=doc.new_page(width=595,height=842)
        groups=[{'page':0,'field':'A','numbers':[4],'text':'A','anchor':(20,40,70,52)}, {'page':0,'field':'B','numbers':[2],'text':'B','anchor':(20,110,70,122)}]
        cards,_=layout_callouts(page,groups)
        assert [c.group['numbers'] for c in cards]==[[2],[4]]
        assert cards[1].rect.y0>=cards[0].rect.y0+CARD_GAP

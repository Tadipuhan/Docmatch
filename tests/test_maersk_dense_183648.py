import fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections

def test_dense_maersk_cards_not_forced_down(tmp_path):
    with fitz.open() as source:
        p=source.new_page(width=595,height=842)
        groups=[]; marks=[]
        for n,(x,y) in enumerate([(25,80),(305,80),(25,150),(305,150),(25,220),(305,220),(25,290),(305,290)],1):
            p.insert_text((x,y),'ORIGINAL VALUE',fontsize=10)
            anchor=fitz.Rect(x,y-11,x+85,y+3)
            groups.append(dict(page=0,field=f'Field {n}',numbers=[n],text='CORRECT VALUE\nSecond line',anchor=list(anchor),profile='waybill_maersk',key=str(n)))
            marks.append(dict(page=0,id=n,rect=list(anchor),kind='Perubahan'))
        placements,height=layout_callouts(p,groups,protected_marks=[fitz.Rect(m['rect']) for m in marks])
        assert len(placements)==len(groups)
        assert height==842
        for i,a in enumerate(placements):
            assert p.rect.contains(a.rect)
            assert not any(a.rect.intersects(fitz.Rect(g['anchor'])) for g in groups)
            assert not any(a.rect.intersects(b.rect) for b in placements[i+1:])
        out=tmp_path/'out.pdf'
        write_inline_corrections(source,groups,marks,out)
        with fitz.open(out) as result:
            assert len(result)==1
            assert result[0].get_text().count('CORRECT VALUE')==len(groups)

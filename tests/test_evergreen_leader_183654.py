import fitz
from docmatch_app.annotations.selective_strikes import _decoded_strikes, strike_rects
from docmatch_app.annotations.inline_correction_callouts import Callout, _leader_path, _segment_hits_rect

def test_decoded_character_only():
    chars=[fitz.Rect(i*6,10,(i+1)*6,20) for i in range(5)]
    words=[dict(word='12345',rect=fitz.Rect(0,10,30,20),chars=chars)]
    marks=[dict(id=1,kind='Perubahan',rect=[0,10,30,20])]
    pairs=[dict(id=1,kind='Perubahan',old='12345',new='12395')]
    assert _decoded_strikes(None,pairs,marks,words)==[chars[3]]

def test_native_evergreen_preserves_equal_words():
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((30,50),'EVER ORIGIN 0525-064N')
        words=p.get_text('words')
        marks=[dict(id=1,kind='Perubahan',rect=w[:4]) for w in words]
        pairs=[dict(id=1,kind='Perubahan',old='EVER ORIGIN 0525-064N',new='EVER OCEAN 0525-064N')]
        rs=strike_rects(p,pairs,marks,evergreen=True)
        assert rs
        assert all(fitz.Rect(words[1][:4]).contains(r) for r in rs)

def test_alternative_leader_avoids_block():
    a=fitz.Rect(20,40,60,70);b=fitz.Rect(110,40,180,70)
    c=Callout(dict(field='Shipper'),b,['note'],a,False,6,7)
    block=fitz.Rect(75,50,90,60)
    path=_leader_path(c,[block],[])
    assert len(path)>=2
    assert not any(_segment_hits_rect(u,v,block) for u,v in zip(path,path[1:]))

import hashlib
import json
import pymupdf as fitz
from docmatch_app.annotations import inline_correction_callouts as engine
from docmatch_app.annotations import page_render_cache as cache

def test_incremental_pages(tmp_path, monkeypatch):
    source=tmp_path/'source.pdf'
    with fitz.open() as doc:
        for i in range(2):
            page=doc.new_page(width=641,height=828)
            page.insert_text((200,200),'904 PIECES')
        doc.save(source)
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    with fitz.open(source) as doc:
        groups=[dict(page=i,key='qty',field='Quantity',text='549 PIECES',numbers=[i+1],
                     anchor=list(doc[i].search_for('904 PIECES')[0]),profile='waybill_meratus',
                     leader_style='hybrid') for i in range(2)]
        calls=[]
        original=engine.layout_callouts
        def counted(*a,**kw):
            calls.append(a[0].number)
            return original(*a,**kw)
        monkeypatch.setattr(engine,'layout_callouts',counted)
        def run(i, enabled=True):
            target=tmp_path/f'{i}.pdf'; meta=tmp_path/f'{i}.json'
            engine.write_inline_corrections(doc,groups,[],target,layout_target=meta,
                preview_only=True,source_digest=digest,page_cache_dir=tmp_path/'cache' if enabled else None)
            with fitz.open(target) as result:
                return json.loads(meta.read_text()),[p.get_pixmap().samples for p in result]
        first=run(1)
        assert calls==[0,1]
        assert run(2)==first and calls==[0,1]
        groups[1]['text']='550 PIECES'
        changed=run(3)
        assert calls==[0,1,1]
        assert changed==run(4,False)
        assert calls==[0,1,1,0,1]
        for p in (tmp_path/'cache').glob('*.page'):p.write_bytes(b'broken')
        assert run(5)==changed
        assert calls[-2:]==[0,1]

import hashlib
import json
import pymupdf as fitz
from docmatch_app.annotations import inline_correction_callouts as engine

def test_worker_cache_reuse_and_invalidation(tmp_path, monkeypatch):
    source=tmp_path/'source.pdf'
    with fitz.open() as doc:
        page=doc.new_page(width=641,height=828)
        page.insert_text((200,200),'904 PIECES')
        rect=list(page.search_for('904 PIECES')[0])
        doc.save(source)
    group=dict(page=0,key='qty',field='Quantity',text='549 PIECES',numbers=[1],anchor=rect,profile='waybill_meratus',leader_style='hybrid',strike_pairs=[dict(id=1,kind='Perubahan',old='904 PIECES',new='549 PIECES')])
    manifest=dict(source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),groups=[group],marks=[dict(page=0,id=1,kind='Perubahan',rect=rect)])
    calls=[]
    original=engine.layout_callouts
    def counted(*a,**kw):
        calls.append(1)
        return original(*a,**kw)
    monkeypatch.setattr(engine,'layout_callouts',counted)
    def run(i):
        manifest.update(target=str(tmp_path/f'{i}.pdf'),layout_target=str(tmp_path/f'{i}.json'))
        path=tmp_path/'manifest.json';path.write_text(json.dumps(manifest))
        engine.run_inline_worker(path)
        with fitz.open(manifest['target']) as doc:
            pixels=doc[0].get_pixmap().samples
        return json.loads((tmp_path/f'{i}.json').read_text()),pixels
    first=run(1)
    assert run(2)==first and len(calls)==1
    group['leader_style']='curved'
    run(3);assert len(calls)==2
    group['text']='550 PIECES'
    run(4);assert len(calls)==3
    for p in (tmp_path/'annotation_layout_cache').glob('*.json'):p.write_text('broken')
    for p in (tmp_path/'annotation_page_cache').glob('*.page'):p.unlink()
    run(5);assert len(calls)==4
    manifest['protected_regions']={'0':[[20,20,40,40]]}
    run(6);assert len(calls)==5
    with fitz.open(source) as doc:
        doc[0].insert_text((50,50),'Changed')
        doc.saveIncr()
    manifest['source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
    run(7);assert len(calls)==6

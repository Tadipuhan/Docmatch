import json
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, _apply_manual_layouts, Callout, _text_width, BOX_PADDING, BODY_BASELINE


def test_resize_preserves_text_and_minimum_height():
    text='FIRST LINE\nSECOND LINE WITH MANY WORDS\nTHIRD LINE'
    group=dict(key='g',field='Shipper',numbers=[1],text=text)
    p=Callout(group,fitz.Rect(100,40,240,140),[],fitz.Rect(10,40,80,60))
    _apply_manual_layouts([p],{'0|g':dict(x0=100,y0=40,width=70,height=26)},0,300,400)
    assert p.rect.width==70
    assert p.rect.height>=BODY_BASELINE+len(p.lines)*p.line_height+4-.001
    assert ''.join(p.lines).replace(' ','')==text.replace('\n','').replace(' ','')
    assert all(_text_width(line,p.font_size)<=p.rect.width-2*BOX_PADDING+.01 for line in p.lines)


def test_resize_export_geometry(tmp_path):
    with fitz.open() as src:
        page=src.new_page(width=400,height=400)
        page.insert_text((20,50),'SOURCE')
        group=dict(page=0,key='g',field='Shipper',numbers=[1],text='FIRST LINE\nSECOND LINE',anchor=[20,39,65,52])
        target=tmp_path/'out.pdf'; meta=tmp_path/'out.json'
        write_inline_corrections(src,[group],[],target,layout_target=meta,manual_layouts={'0|g':dict(x0=120,y0=30,width=160,height=85)})
        item=json.loads(meta.read_text(encoding="utf-8"))[0]
        assert item['rect']==[120,30,280,115]
        with fitz.open(target) as output:
            assert 'FIRST LINE' in output[0].get_text() and 'SECOND LINE' in output[0].get_text()

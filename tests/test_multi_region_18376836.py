import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import test_field as read
from docmatch_app.core.extraction.region_aggregation import aggregate_regions

def test_order_overlap_and_missing():
    with fitz.open() as d:
        for text in ('FIRST','SECOND'):
            p=d.new_page();p.insert_text((30,40),text)
        r=read(d,'custom',[[1,0,0,1,1],[0,0,0,1,1],[0,0,0,.5,.5],[2,0,0,1,1]])
        assert r['text']=='SECOND\nFIRST'
        assert r['aggregate_status']=='partial' and not r['read']
        assert r['instances'][2]['duplicates']==1
        assert r['summary']==dict(total=4,read=3,review=0,unavailable=1)

def test_ocr_review_and_page_identity():
    def report(page,status):
        w=dict(word='SAME',rect=fitz.Rect(10,10,40,20),page=page)
        return dict(page=page,status=status,method='test',text='SAME',words=[w] if status=='read' else [],ocr_words=[w],coordinate_status='complete')
    r=aggregate_regions([report(0,'read'),report(1,'ocr_review'),report(1,'ocr_review')])
    assert r['text']=='SAME\nSAME' and len(r['words'])==1 and not r['read']
    assert r['instances'][2]['duplicates']==1

def test_incomplete_ocr_retains_candidate():
    r=aggregate_regions([dict(page=0,status='ocr_review',method='OCR',text='FULL TEXT',words=[],ocr_words=[dict(word='FULL',rect=fitz.Rect(1,1,10,10),page=0)],coordinate_status='incomplete')])
    assert r['text']=='FULL TEXT' and not r['read'] and not r['words']

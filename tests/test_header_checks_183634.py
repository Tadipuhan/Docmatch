import pymupdf as fitz
from docmatch_app.annotations.matched_values import draw_match_checks

def test_checks_align_with_header_not_previous_row():
    with fitz.open() as doc:
        p=doc.new_page(width=400,height=200)
        for x,label,value in [(10,'VESSEL','EVER OCEAN'),(150,'PORT OF LOADING','JAKARTA')]:
            p.insert_text((x,45),label,fontsize=9)
            p.insert_text((x,65),value,fontsize=10)
        marks=[dict(field=f,page=0,kind='Sama',rect=p.search_for(v)[0]) for f,v in [('Vessel','EVER OCEAN'),('Port of Loading','JAKARTA')]]
        results=draw_match_checks(p,p,marks)
        assert len(results)==2
        for result in results:
            header=p.search_for(result['field'].upper())[0]
            box=result['rect']
            assert 0 < box.x0-header.x1 <= 4.1
            assert abs((box.y0+box.y1-header.y0-header.y1)/2)<.1

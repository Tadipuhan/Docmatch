from types import SimpleNamespace
import pymupdf as fitz
from docmatch_app.annotations.correction_markers import draw_number_marker, marker_rect, marker_label
from test_review_pdf_writer import _writer


def test_retries_other_highlight_fragment_without_covering_text():
    with fitz.open() as doc:
        page = doc.new_page(width=510, height=300)
        first = fitz.Rect(35, 45, 55, 55)
        last = fitz.Rect(150, 100, 195, 110)
        blocked = fitz.Rect(0, 0, 110, 85)
        assert marker_rect(first, '#02', 200, 300, text_boxes=[blocked], protected=[first,last]) is None
        box = draw_number_marker(page, first, [2], 200, 300,
                                  text_boxes=[blocked], protected=[first,last],
                                  alternate_anchors=[first,last], ensure_visible=True)
        assert box.x1 <= 200
        assert not box.intersects(blocked)
        assert not box.intersects(last)
        assert '#02' in page.get_text()


def test_dense_source_has_reserved_strip_markers_without_overlap():
    with fitz.open() as doc:
        page = doc.new_page(width=510, height=300)
        source = fitz.Rect(0,0,200,300)
        occupied = []
        for n in (1,2,3):
            box = draw_number_marker(page, fitz.Rect(50,50,80,65), [n], 200,300,
                                     text_boxes=[source], occupied=occupied,
                                     ensure_visible=True)
            assert 200 < box.x0 < box.x1 < 214
        assert all(not a.intersects(b) for i,a in enumerate(occupied) for b in occupied[i+1:])
        assert all(f'#{n:02d}' in page.get_text() for n in (1,2,3))


def test_compact_marker_in_tight_gap():
    with fitz.open() as doc:
        page=doc.new_page(width=510,height=120)
        anchor=fitz.Rect(50,45,100,60)
        blocked=[fitz.Rect(0,0,200,32),fitz.Rect(0,44,200,120),fitz.Rect(0,32,50,44),fitz.Rect(73,32,200,44)]
        assert marker_rect(anchor,'#02',200,120,text_boxes=blocked) is None
        box=draw_number_marker(page,anchor,[2],200,120,text_boxes=blocked,ensure_visible=True)
        assert box.x1 <= 200 and box.height < 13
        assert not any(box.intersects(r) for r in blocked)


def test_off_writer_has_matching_numbers_for_selected_notes(tmp_path):
    with fitz.open() as source:
        page=source.new_page(width=300,height=400)
        for y in range(20,160,10):
            page.insert_text((5,y),'SHIPPER / CONSIGNEE ORIGINAL CONTENT '*2,fontsize=8)
        groups=[]
        marks=[]
        for n,field,y in [(1,'Shipper',20),(2,'Consignee',80)]:
            rects=[fitz.Rect(5,y-8,45,y+2),fitz.Rect(100,y+2,140,y+12)]
            groups.append(dict(page=0,field=field,numbers=[n],text='Corrected '+field,anchor=rects[0],rectangles=rects))
            marks.extend(dict(id=n,page=0,rect=r,kind='Perubahan') for r in rects)
        host=SimpleNamespace(exam_view=SimpleNamespace(pdf=source),diffs=[SimpleNamespace(apply=True)]*2,exam_marks=marks,waybill_mode=True,rule_mode=SimpleNamespace(currentData=lambda:'waybill_one'),grouped_correction_notes=lambda **kw:groups)
        dest=tmp_path/'off.pdf'
        original=page.get_text()
        _writer()(host,dest)
        with fitz.open(dest) as out:
            for n in (1,2):
                hits=out[0].search_for(f'#{n:02d}')
                assert len(hits)==2
                assert min(r.x0 for r in hits)<314
                assert max(r.x0 for r in hits)>314
        assert page.get_text()==original

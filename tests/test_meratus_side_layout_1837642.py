import fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections

def test_meratus_rail_geometry(tmp_path):
    with fitz.open() as doc:
        page=doc.new_page(width=641,height=828)
        page.insert_text((50,100),"SOURCE VALUE")
        groups=[dict(page=0,key=str(i),field="Field "+str(i),text="Replacement value",numbers=[i],anchor=[50,90+i*40,110,105+i*40],profile="waybill_meratus") for i in range(1,11)]
        placements,height=layout_callouts(page,groups[::-1])
        assert height==828
        assert [p.group["numbers"][0] for p in placements]==list(range(1,11))
        assert all(page.rect.contains(p.rect) and not p.overflow for p in placements)
        assert all(not a.rect.intersects(b.rect) for i,a in enumerate(placements) for b in placements[i+1:])
        target=tmp_path/"output.pdf"
        write_inline_corrections(doc,groups,[],target)
        with fitz.open(target) as result:
            assert result[0].rect.width==641
            assert result[0].rect.height==828
            assert result[0].search_for("SOURCE VALUE")==page.search_for("SOURCE VALUE")


def test_meratus_legacy_positions_do_not_override_rail(tmp_path):
    import json
    with fitz.open() as doc:
        page=doc.new_page(width=641,height=828)
        groups=[dict(page=0,key=str(i),field="Field "+str(i),text="Replacement value",numbers=[i],anchor=[50,90+i*40,110,105+i*40],profile="waybill_meratus") for i in range(1,11)]
        overrides={f"0|{i}":dict(x0=50+i*20,y0=900+i*40) for i in range(1,11)}
        target=tmp_path/"output.pdf"
        layout=tmp_path/"layout.json"
        write_inline_corrections(doc,groups,[],target,manual_layouts=overrides,layout_target=layout)
        positions=json.loads(layout.read_text(encoding="utf-8"))
        assert all(r["rect"][0]>=0 and r["rect"][2]<=641 and r["rect"][3]<828 for r in positions)
        assert all(not fitz.Rect(a["rect"]).intersects(fitz.Rect(b["rect"])) for i,a in enumerate(positions) for b in positions[i+1:])
        assert all(r["layout_schema"]=="meratus_local_v5" for r in positions)
        with fitz.open(target) as result:
            assert result[0].rect.height==828

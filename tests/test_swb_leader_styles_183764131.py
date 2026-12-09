import json
import pytest
import pymupdf as fitz
from docmatch_app.annotations import inline_correction_callouts as engine

@pytest.mark.parametrize("profile", ["waybill_anl","waybill_evergreen","waybill_one","waybill_msc","waybill_maersk","waybill_gsl","waybill_custom"])
def test_non_meratus_route_style(profile,tmp_path,monkeypatch):
    source=tmp_path/"source.pdf"
    with fitz.open() as doc:
        page=doc.new_page(width=641,height=828)
        page.insert_text((200,200),"904 PIECES")
        rect=list(page.search_for("904 PIECES")[0])
        doc.save(source)
    group=dict(page=0,key="qty",field="Quantity",text="549 PIECES",numbers=[1],anchor=rect,profile=profile,leader_style="curved")
    calls=[]
    original=engine._meratus_variant_route
    def counted(*a,**kw):
        calls.append(a[0].group["leader_style"])
        return original(*a,**kw)
    monkeypatch.setattr(engine,"_meratus_variant_route",counted)
    for style in ("curved","hybrid"):
        group["leader_style"]=style
        manifest=dict(source=str(source),groups=[group],marks=[dict(page=0,id=1,kind="Perubahan",rect=rect)],target=str(tmp_path/f"{style}.pdf"),layout_target=str(tmp_path/f"{style}.json"))
        path=tmp_path/"manifest.json";path.write_text(json.dumps(manifest))
        engine.run_inline_worker(path)
        assert style in calls
        assert (tmp_path/f"{style}.pdf").exists()

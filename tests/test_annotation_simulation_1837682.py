import pymupdf as fitz
import pytest
from docmatch_app.services.annotation_preview import render_preview
from docmatch_app.carriers.custom.custom_shipping import profile_id
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_integration import select_override_fields

@pytest.mark.parametrize("mode,note,boxes,checks",[("normal","",1,0),("partial","550 CARTONS",1,0),("full","OTHER GOODS",1,0),("extra","",1,0),("missing","550 CARTONS",1,0),("matched","",0,2),("custom","550 CARTONS",1,0)])
def test_modes(tmp_path,mode,note,boxes,checks):
    p=tmp_path/"source.pdf"
    with fitz.open() as d:
        page=d.new_page(width=600,height=800)
        page.insert_text((40,120),"500 CARTONS")
        d.save(p)
    t=select_override_fields(new_template(profile_id("New Ocean"),"Standard","BL / SWB",shipping_line="New Ocean"),["Waybill Number"])
    t["fields"][0]["regions"]=[[0,.05,.12,.35,.17]]
    before=p.read_bytes()
    out=tmp_path/"preview.pdf"
    r=render_preview(p,t,{},"Waybill Number",False,note,out,simulation_mode=mode)
    assert r["boxes"]==boxes and r["matched_marks"]==checks
    assert p.read_bytes()==before
    with fitz.open(out) as d:
        assert "500 CARTONS" in d[0].get_text()
        if mode=="partial":
            # Red horizontal stroke intersects only the changed digit.
            words=d[0].get_text("words")
            word=next(x for x in words if x[4]=="500")
            strokes=[item for path in d[0].get_drawings() for item in path["items"] if item[0]=="l" and abs(item[1].y-item[2].y)<.1 and word[0]<=item[1].x<item[2].x<=word[2]+.1 and word[1]<=item[1].y<=word[3]]
            assert strokes
            assert max(x[2].x-x[1].x for x in strokes)<(word[2]-word[0])*.8

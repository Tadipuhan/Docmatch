import pymupdf as fitz
import pytest
from docmatch_app.services.annotation_preview import render_preview
from docmatch_app.carriers.custom.custom_shipping import profile_id
from docmatch_app.templates.template_lifecycle import new_template
from docmatch_app.templates.template_integration import select_override_fields

def test_unvalidated_custom_preview(tmp_path,monkeypatch):
    from docmatch_app.core.comparison import waybill_rules
    def forbidden(*a,**k):raise AssertionError("preset must not run")
    monkeypatch.setattr(waybill_rules,"extract",forbidden)
    p=tmp_path/"new.pdf"
    with fitz.open() as d:
        page=d.new_page(width=600,height=800)
        page.insert_text((40,120),"NEW123")
        page.insert_text((40,300),"OUTSIDE")
        d.save(p)
    t=select_override_fields(new_template(profile_id("New Ocean"),"Standard","BL / SWB",shipping_line="New Ocean"),["Waybill Number","Shipper"])
    t["fields"][0]["regions"]=[[0,.05,.12,.35,.17]]
    before=p.read_bytes()
    out=tmp_path/"preview.pdf"
    r=render_preview(p,t,{},"Waybill Number",True,"",out)
    assert r["boxes"]==1 and r["skipped"]==["Shipper"]
    assert r["region_status"]=={"Waybill Number":["read"],"Shipper":["unmapped"]}
    assert r["extraction_mode"]=="regions"
    assert "NEW123" in r["placements"][0]["text"] and "OUTSIDE" not in r["placements"][0]["text"]
    assert p.read_bytes()==before and "validation" not in t
    with pytest.raises(ValueError):render_preview(p,t,{},"Shipper",False,"",out)
    with pytest.raises(ValueError):render_preview(p,t,{},"Waybill Number",False,"",p)
    t["profile"]="waybill_gsl"
    assert render_preview(p,t,{},"Waybill Number",False,"",out,use_regions=True)["boxes"]==1

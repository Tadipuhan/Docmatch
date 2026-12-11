import pytest
from docmatch_app.annotations.multi_annotation import production_parts
from docmatch_app.templates.comparison_settings import default_rule
from docmatch_app.templates.annotation_settings import default_settings,validate_settings

def rec(text,regions):
    return dict(text=text,valid=True,words=[dict(word=w,page=0,region_id=i,rect=[10,10+j*20,50,20+j*20]) for j,(w,i) in enumerate(zip(text.split(),regions))])

@pytest.mark.parametrize("mode,count",[("single",0),("grouped",1),("individual",2)])
def test_modes(mode,count):
    a=rec("ALPHA 550 BETA 700",[1,1,2,2]);b=rec("ALPHA 551 BETA 701",[1,1,2,2])
    parts=production_parts(a,b,mode,default_rule("Cargo Description"),"Cargo Description")
    assert len(parts or [])==count
    if mode=="individual":assert [p["new"] for p in parts]==["ALPHA 550","BETA 700"]

@pytest.mark.parametrize("text",["ALPHA 551 BETA","BETA 700 ALPHA 550","ALPHA 551 ALPHA 701"])
def test_ambiguous(text):
    assert production_parts(rec("ALPHA 550 BETA 700",[1,1,2,2]),rec(text,[1,1,2,2]),"individual",default_rule("Cargo Description"),"Cargo Description") is None

def test_layout_mode():
    cfg=default_settings("Cargo Description");validate_settings(cfg)
    cfg["annotation_mode"]="individual";validate_settings(cfg)
    cfg["annotation_mode"]="bad"
    with pytest.raises(ValueError):validate_settings(cfg)

def test_engine_split(monkeypatch):
    from docmatch_app.core.comparison import waybill_rules as w
    from docmatch_app.templates import template_integration as ti
    field="Main - Cargo Description"
    left=rec("ALPHA 550 BETA 700",[1,1,2,2]);right=rec("ALPHA 551 BETA 701",[1,1,2,2])
    monkeypatch.setattr(w,"detect_flexible_pdf",lambda *a:False)
    monkeypatch.setattr(w,"extract",lambda *a:{field:left})
    monkeypatch.setattr(ti,"override_records",lambda *a:{field:dict(right,extraction_status="native",reason="",extraction_validation={})})
    cfg=default_settings(field);cfg["annotation_mode"]="individual"
    template=dict(id="test",fields=[dict(name=field)],annotation_layouts={field:cfg})
    diffs,locations=w.compare_waybills("A.pdf","B.pdf",[field],profile="waybill_gsl",template_override=template)
    assert len(diffs)==2
    assert [d.reference_text for d in diffs]==["ALPHA 550","BETA 700"]
    assert [l[1]["hits"][0]["template_part"] for l in locations]==["individual:0:1","individual:0:2"]
    assert all(l[1]["hits"][0].get("template_position_key") for l in locations)

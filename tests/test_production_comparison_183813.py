import pytest
from docmatch_app.templates.comparison_settings import default_rule, compare_production_records

def record(text, valid=True):
    return dict(text=text, valid=valid, words=[dict(word=text,page=0,rect=[0,0,10,10])])

@pytest.mark.parametrize("field,opts,left,right,status",[
    ("Cargo Description",dict(ignore_case=True,collapse_whitespace=True),"CARGO  550","cargo 550","match"),
    ("Cargo Description",{},"CARGO","cargo","different"),
    ("Cargo Description",dict(ignore_punctuation=True,collapse_whitespace=True),"A-B","A B","match"),
    ("Gross Weight",dict(mode="weight",reference_format="comma"),"1.500,00 KG","1.5 MT","match"),
    ("Gross Weight",dict(mode="weight",tolerance=1),"100 KG","101 KG","within_tolerance"),
    ("Gross Weight",dict(mode="weight"),"100 KG","100 CBM","invalid"),
    ("Seal No.",{},"AB-12","AB12","different"),
])
def test_production_rules(field,opts,left,right,status):
    rule=default_rule(field);rule.update(opts)
    assert compare_production_records(field,rule,record(left),record(right))["status"]==status

@pytest.mark.parametrize("bad",[record("CARGO",False),record("\ufffd"),dict(text="CARGO",words=[]),record("")])
def test_unverified_never_matches(bad):
    assert compare_production_records("Cargo Description",default_rule("Cargo Description"),record("CARGO"),bad)["status"]=="review"

def test_identifier_punctuation_guard():
    rule=default_rule("Seal No.");rule["ignore_punctuation"]=True
    with pytest.raises(ValueError):
        compare_production_records("Seal No.",rule,record("AB-12"),record("AB12"))

def test_engine_uses_rule_and_diagnostics(monkeypatch):
    from docmatch_app.core.comparison import waybill_rules as w
    from docmatch_app.templates import template_integration as ti
    field="Main - Cargo Description"
    left=record("CARGO");right=record("cargo")
    rule=default_rule(field);rule["ignore_case"]=True
    monkeypatch.setattr(w,"detect_flexible_pdf",lambda *a:False)
    monkeypatch.setattr(w,"extract",lambda *a:{field:left})
    monkeypatch.setattr(ti,"override_records",lambda *a:{field:dict(right,extraction_status="native",reason="",extraction_validation={})})
    template=dict(id="test",fields=[dict(name=field)],comparison_rules={field:rule})
    w.compare_waybills("A.pdf","B.pdf",[field],profile="waybill_gsl",template_override=template)
    assert w.REFERENCE_EXTRACTION_DIAGNOSTICS["template_comparison"][field]["outcome"]["status"]=="match"
    rule["ignore_case"]=False
    w.compare_waybills("A.pdf","B.pdf",[field],profile="waybill_gsl",template_override=template)
    assert w.REFERENCE_EXTRACTION_DIAGNOSTICS["template_comparison"][field]["outcome"]["status"]=="different"

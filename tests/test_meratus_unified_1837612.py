import fitz
from types import SimpleNamespace
from docmatch_app.annotations import inline_correction_callouts as engine

def test_style_is_per_group_and_defaults_to_hybrid(monkeypatch):
    base=[fitz.Point(0,0),fitz.Point(40,20)]
    monkeypatch.setattr(engine,"_leader_path",lambda *args:base)
    monkeypatch.setattr(engine,"_leader_geometry_safe",lambda *args:True)
    p=SimpleNamespace(group={},anchor=fitz.Rect(0,0,1,1),rect=fitz.Rect(40,20,60,40))
    assert engine._meratus_variant_route(p,[],[]) == base
    p.group["leader_style"]="curved"
    assert len(engine._meratus_variant_route(p,[],[])) > 2
    p.group["leader_style"]="hybrid"
    assert engine._meratus_variant_route(p,[],[]) == base

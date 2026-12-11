import pytest
from docmatch_app.core.comparison.region_selection import normalize_selection, restrict_records
from test_production_multi_183814 import rec

@pytest.mark.parametrize('ids,expected,partial', [({1,2},{'Cargo'},{}),({1},{'Cargo'},{'Cargo':{1}}),(set(),set(),{})])
def test_selection(ids,expected,partial):
    assert normalize_selection({'fields':[{'name':'Cargo','regions':[[],[]]}]}, {'Cargo'}, {'Cargo':ids})==(expected,partial)

def test_invalid():
    with pytest.raises(ValueError):normalize_selection({'fields':[{'name':'Cargo','regions':[[]]}]}, {'Cargo'}, {'Cargo':{2}})

def test_restrict():
    a,b=restrict_records(rec('ALPHA 550 BETA 700',[1,1,2,2]),rec('ALPHA 551 BETA 701',[1,1,2,2]),{2})
    assert a['text']=='BETA 700' and b['text']=='BETA 701'

def test_ambiguous():
    assert restrict_records(rec('ALPHA 550 BETA 700',[1,1,2,2]),rec('ALPHA 551 BETA',[1,1,2]),{1}) is None

def test_engine_partial(monkeypatch):
    from docmatch_app.core.comparison import waybill_rules as w
    from docmatch_app.templates import template_integration as ti
    from docmatch_app.templates.annotation_settings import default_settings
    field='Main - Cargo Description'
    left=rec('ALPHA 550 BETA 700',[1,1,2,2]);right=rec('ALPHA 551 BETA 701',[1,1,2,2])
    monkeypatch.setattr(w,'detect_flexible_pdf',lambda *a:False)
    monkeypatch.setattr(w,'extract',lambda *a:{field:left})
    monkeypatch.setattr(ti,'override_records',lambda *a:{field:dict(right,extraction_status='native',reason='',extraction_validation={})})
    cfg=default_settings(field);cfg['annotation_mode']='individual'
    template=dict(id='test',fields=[dict(name=field,regions=[[],[]])],annotation_layouts={field:cfg})
    diffs,locations=w.compare_waybills('A.pdf','B.pdf',[field],profile='waybill_gsl',template_override=template,region_selection={field:{2}})
    assert len(diffs)==1 and diffs[0].reference_text=='BETA 700'
    assert locations[0][1]['hits'][0]['template_part']=='individual:0:2'

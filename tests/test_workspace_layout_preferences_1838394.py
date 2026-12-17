import json
from docmatch_app.ui.template_studio.layout_preferences import decode, DEFAULTS

def test_defaults_and_corruption():
    for raw in ('', '{', '[]', '{"schema":2}', None):
        assert decode(raw)==DEFAULTS

def test_roundtrip():
    p=dict(DEFAULTS,sidebar=250,inspector=450,visible=[True,False,True,False],panel=False,tab=2)
    assert decode(json.dumps(p))==p

def test_bounds_and_types():
    p=decode(json.dumps(dict(DEFAULTS,sidebar=999,inspector=-1,tab=99,sections=[0,True,99999,80],visible=[1]*4,panel=0)))
    assert (p['sidebar'],p['inspector'],p['tab'])==(360,240,2)
    assert p['sections']==[30,280,4000,80]
    assert p['visible']==[True]*4 and p['panel'] is True

def test_defaults_not_mutated():
    p=decode('');p['sections'][0]=99;assert decode('')['sections'][0]==160

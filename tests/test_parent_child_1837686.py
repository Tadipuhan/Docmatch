from types import SimpleNamespace
from docmatch_app.ui.inspection.parent_child import finding_labels, ordered_locations

def test_stable_hierarchy():
    diffs=[SimpleNamespace(field=f) for f in ("Cargo","Vessel","Cargo","Cargo")]
    assert finding_labels(diffs)=={0:"1.1",1:"2",2:"1.2",3:"1.3"}

def test_locations_order_and_scope():
    marks=[dict(id=1,page=1,rect=(0,5,10,15)),dict(id=2,page=0,rect=(0,0,10,10)),dict(id=1,page=0,rect=(0,20,10,30))]
    assert ordered_locations(marks,1)==[marks[2],marks[0]]
    assert ordered_locations(marks,3)==[]

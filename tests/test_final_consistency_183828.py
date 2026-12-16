from types import SimpleNamespace
from docmatch_app.annotations.final_consistency import selection_by_key, finding_key
from docmatch_app.annotations.render_snapshot import capture
from docmatch_app.core.comparison.waybill_rules import WaybillDifference

def test_selection_identity():
    a=WaybillDifference('Perubahan',None,None,'A','B','detail',True,'Quantity')
    b=WaybillDifference('Perubahan',None,None,'A','C','detail',False,'Shipper')
    saved=selection_by_key([a,b])
    assert [saved[finding_key(d)] for d in [b,a]]==[False,True]

def test_snapshot_excludes_unselected_marks():
    host=SimpleNamespace(grouped_correction_notes=lambda **kw:[{'numbers':[2]}],note_overrides={},exam_marks=[{'id':1},{'id':2}],inline_manual_ops=[],inline_manual_layouts={},active_annotation_settings=lambda:None)
    assert capture(host)['marks']==[{'id':2}]

def test_note_remap():
    from docmatch_app.annotations.final_consistency import remap_notes
    a=WaybillDifference('Perubahan',None,None,'A','B','detail',True,'Quantity')
    b=WaybillDifference('Perubahan',None,None,'A','C','detail',False,'Shipper')
    assert remap_notes([a,b],[b,a],{1:'quantity',2:'shipper','group:0:quantity':'old'}, {'Quantity'})=={1:'shipper'}

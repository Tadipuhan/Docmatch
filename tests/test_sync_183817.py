import pytest
import pymupdf as fitz
from docmatch_app.annotations.render_snapshot import fingerprint, protect_destination

def test_fingerprint_geometry():
    assert fingerprint({'r':fitz.Rect(1,2,3,4),'x':1}) == fingerprint({'x':1,'r':[1.,2.,3.,4.]})

@pytest.mark.parametrize('key,value',[('groups',[{'text':'edited'}]),('manual_layouts',{'a':{'x0':20}}),('marks',[{'id':2}]),('annotation_settings',{'font':12}),('manual_checks',[{'page':0}])])
def test_state_changes(key,value):
    assert fingerprint({key:[]}) != fingerprint({key:value})

def test_source_protection(tmp_path):
    source=tmp_path/'source.pdf'; source.write_bytes(b'original')
    alias=tmp_path/'alias.pdf'; alias.hardlink_to(source)
    for target in (source,alias):
        with pytest.raises(ValueError): protect_destination(target,source)
    protect_destination(tmp_path/'export.pdf',source)
    assert source.read_bytes()==b'original'

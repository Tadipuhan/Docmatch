import pytest
from docmatch_app.ui.template_studio.properties_geometry import region_to_xywh,xywh_to_region

def test_roundtrip():
    r=[1,.1,.2,.5,.8]; assert xywh_to_region(1,*region_to_xywh(r))==pytest.approx(r)
@pytest.mark.parametrize('values',[(0,0,0,.2),(.9,0,.2,.1),(-.1,0,.2,.2),(0,0,float('nan'),.2)])
def test_invalid(values):
    with pytest.raises(ValueError): xywh_to_region(0,*values)

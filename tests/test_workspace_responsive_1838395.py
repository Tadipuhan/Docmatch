import pytest
from docmatch_app.ui.template_studio.responsive_layout import toolbar_mode, window_bounds, inspector_width

@pytest.mark.parametrize('width,height',[(1366,768),(1920,1080),(2560,1440)])
@pytest.mark.parametrize('scale',[1,1.25,1.5])
def test_logical_screen_bounds(width,height,scale):
    w,h=int(width/scale),int(height/scale)
    mw,mh,iw,ih=window_bounds(w,h)
    assert 0<mw<=iw<=w-24 and 0<mh<=ih<=h-48

def test_toolbar_modes():
    assert toolbar_mode(900,480,350)=='wide'
    assert toolbar_mode(600,480,350)=='stacked'
    assert toolbar_mode(400,480,350)=='scroll'

def test_inspector_clamp():
    assert inspector_width(800,700)==535
    assert inspector_width(800,320)==320
    assert inspector_width(600,240)==300

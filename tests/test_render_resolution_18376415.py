import math
import pytest
from docmatch_app.utils.render_resolution import preview_pixel_ratio, MAX_RASTER_PIXELS

@pytest.mark.parametrize("dpr,expected", [(1,1.25),(1.5,1.5),(2,2),(3,2.5)])
def test_display_density(dpr, expected):
    assert preview_pixel_ratio(595,842,1,dpr) == expected

def test_large_page_budget():
    w,h,z = 4000,6000,1.65
    r = preview_pixel_ratio(w,h,z,2)
    assert (math.ceil(w*z*r)+2)*(math.ceil(h*z*r)+2) <= MAX_RASTER_PIXELS

def test_logical_geometry():
    import pymupdf as fitz
    with fitz.open() as doc:
        page = doc.new_page(width=595,height=842)
        for zoom in (.36,1,1.65):
            r=preview_pixel_ratio(595,842,zoom,1)
            pix=page.get_pixmap(matrix=fitz.Matrix(zoom*r,zoom*r),alpha=False)
            assert abs(pix.width/r-595*zoom) <= 1/r
            assert abs(pix.height/r-842*zoom) <= 1/r

@pytest.mark.parametrize("bad", [0,-1,float("nan"),float("inf")])
def test_invalid_input(bad):
    with pytest.raises(ValueError):
        preview_pixel_ratio(595,842,bad,1)

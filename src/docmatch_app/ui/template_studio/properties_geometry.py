"""Normalized region conversion for the inspector; no Qt dependency."""
import math

def region_to_xywh(region):
    _, x0,y0,x1,y1=region
    return x0,y0,x1-x0,y1-y0

def xywh_to_region(page,x,y,w,h):
    if not all(math.isfinite(v) for v in (x,y,w,h)) or min(x,y)<0 or min(w,h)<=0 or x+w>1+1e-9 or y+h>1+1e-9:
        raise ValueError('Region harus berada dalam halaman dan memiliki lebar serta tinggi positif.')
    return [page,x,y,min(1,x+w),min(1,y+h)]

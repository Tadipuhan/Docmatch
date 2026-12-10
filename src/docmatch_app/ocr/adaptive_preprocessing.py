"""Conservative, bounded OCR preprocessing. No geometric transforms."""
from PIL import Image, ImageOps
import math


def raster_plan(width, height):
    if min(width, height) < 2:
        raise ValueError('Area OCR terlalu kecil.')
    dpi = 400 if height <= 32 else 300
    # Account for raster rounding at both edges.
    while dpi >= 100 and (math.ceil(width*dpi/72)+2)*(math.ceil(height*dpi/72)+2)>16_000_000:
        dpi -= 1
    if dpi < 100:
        raise ValueError('Area terlalu besar untuk OCR aman.')
    return dpi, 7 if height <= 32 and width/height >= 4 else 6


def enhance(image):
    """Return a same-size contrast candidate only for low-contrast input."""
    gray = image.convert('L')
    hist = gray.histogram()
    total = sum(hist)
    def quantile(q):
        count = 0
        for i,n in enumerate(hist):
            count += n
            if count >= total*q:
                return i
        return 255
    low, high = quantile(.01), quantile(.99)
    if 12 <= high-low < 150:
        return ImageOps.autocontrast(gray, cutoff=1)
    return None

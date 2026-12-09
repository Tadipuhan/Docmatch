"""Resolution policy for interactive correction previews (not PDF export)."""
import math

MAX_RASTER_PIXELS = 8_000_000

def preview_pixel_ratio(width, height, zoom, device_ratio=1.0):
    """Return raster pixels per logical pixel, bounded by a page pixel budget."""
    width, height, zoom, device_ratio = map(float, (width, height, zoom, device_ratio))
    if not all(math.isfinite(v) and v > 0 for v in (width, height, zoom, device_ratio)):
        raise ValueError("Invalid preview dimensions")
    preferred = min(2.5, max(1.25, device_ratio))
    # Reserve two pixels per axis for PDF bounding-box rounding.
    w, h = width * zoom, height * zoom
    budget = math.sqrt(MAX_RASTER_PIXELS / (w * h))
    ratio = min(preferred, budget)
    while (math.ceil(w * ratio) + 2) * (math.ceil(h * ratio) + 2) > MAX_RASTER_PIXELS:
        ratio *= 0.99
    return ratio

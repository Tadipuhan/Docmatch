"""Bounded offline OCR candidates; never certify extracted values."""
import io
import pymupdf as fitz
from PIL import Image
from .coordinate_mapping import map_words
from .adaptive_preprocessing import raster_plan, enhance
from .region_ocr_recovery import _ocr_one
from .gsl_ocr import OCRError, tesseract_path


def read_candidate(page, rect):
    if page.rotation:
        raise ValueError("OCR coordinate mapping requires an unrotated page.")
    clip = fitz.Rect(rect) & page.rect
    if clip.is_empty:
        raise ValueError('Area OCR terlalu kecil.')
    dpi, mode = raster_plan(clip.width, clip.height)
    exe = tesseract_path()
    pix = page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72), clip=clip,
                          alpha=False, colorspace=fitz.csGRAY, annots=False)
    if pix.width*pix.height > 16_000_000:
        raise ValueError('Area raster terlalu besar.')
    origin, size = (pix.x,pix.y), (pix.width,pix.height)
    def mapped(candidate):
        return map_words(candidate, origin=origin, size=size, dpi=dpi, clip=clip, page_no=page.number)
    raw = pix.tobytes('png')
    del pix
    first = _ocr_one(exe, raw, mode)
    first.update(dpi=dpi, variant='grayscale')
    # Keep original candidate when confidence is already adequate.
    if first['text'].strip() and first['confidence'] >= 85:
        return mapped(first)
    with Image.open(io.BytesIO(raw)) as image:
        improved = enhance(image)
    if improved is not None:
        with io.BytesIO() as buf:
            improved.save(buf, format='PNG')
            try:
                second = _ocr_one(exe, buf.getvalue(), mode)
            except OCRError:
                if first['text'].strip():
                    return mapped(first)
                raise
        second.update(dpi=dpi, variant='adaptive_contrast')
        if second['text'].strip() and (not first['text'].strip() or second['confidence'] > first['confidence'] + 5):
            return mapped(second)
    return mapped(first) if first['text'].strip() else None

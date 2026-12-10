"""Bounded offline OCR candidates; never certify extracted values."""
import pymupdf as fitz
from .region_ocr_recovery import read_region_candidates
from .gsl_ocr import OCRError


def read_candidate(page, rect):
    clip = fitz.Rect(rect) & page.rect
    if clip.is_empty or clip.width < 2 or clip.height < 2:
        raise ValueError('Area OCR terlalu kecil.')
    candidates = read_region_candidates(page, clip, dpi=300, modes=(6,), variants=('grayscale',), annots=False)
    return candidates[0] if candidates else None

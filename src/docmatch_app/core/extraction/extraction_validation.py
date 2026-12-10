"""Advisory validation for draft extraction; never authorizes production correction."""
import math
import re
import pymupdf as fitz
from .document_detection import suspect_text


def score_ok(value, minimum):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and minimum <= value <= 100


def validate_extraction(result, parameter=None):
    regions = []
    for report in result['regions']:
        reasons = []
        text = report['text']
        status = report['status']
        if not text.strip(): reasons.append('empty_value')
        if suspect_text(text.replace('\n', '').replace('\t', '')): reasons.append('suspect_character')
        if status != 'read': reasons.append('source_requires_review')
        if status == 'ocr_review':
            if not score_ok(report.get('confidence'), 85): reasons.append('ocr_mean_below_threshold_or_invalid')
            words = report.get('ocr_words', [])
            if not words or any(not score_ok(w.get('confidence'), 70) for w in words): reasons.append('ocr_word_below_threshold_or_invalid')
            if report.get('coordinate_status') != 'complete': reasons.append('incomplete_geometry')
        else:
            words = report.get('words', [])
        if text.strip() and not words: reasons.append('missing_word_geometry')
        for word in words:
            try:
                r = fitz.Rect(word['rect'])
                if not all(math.isfinite(v) for v in r) or r.is_empty or word.get('page') != report['page']:
                    raise ValueError('invalid geometry')
            except (KeyError, TypeError, ValueError):
                reasons.append('invalid_word_geometry'); break
        state = 'unavailable' if not text.strip() else 'review' if reasons else 'candidate'
        regions.append(dict(region_id=report['region_id'], status=state, reasons=reasons))
    # Advisory format check only; carrier-specific identifiers may differ.
    reasons = []
    if parameter and parameter.strip().casefold() == 'container number' and result['text'].strip():
        tokens = result['text'].upper().split()
        if not all(re.fullmatch(r'[A-Z]{3}[UJZ][0-9]{7}', t) for t in tokens):
            reasons.append('container_format_review')
    state = 'unavailable' if not any(r['status'] != 'unavailable' for r in regions) else 'review' if reasons or any(r['status'] != 'candidate' for r in regions) else 'candidate'
    return dict(status=state, reasons=reasons, regions=regions, production_allowed=False)

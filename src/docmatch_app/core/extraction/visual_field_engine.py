"""Draft-only spatial extraction. No writes to PDF or production presets."""
from __future__ import annotations
import math
import pymupdf as fitz
from .document_detection import classify_region, page_evidence, suspect_text


def validate_pdf(doc):
    if doc.needs_pass or not 1 <= len(doc) <= 10:
        raise ValueError('Pilih PDF tanpa password dengan 1–10 halaman.')
    if any(p.rotation or not (150 <= p.rect.width <= 2000 and 150 <= p.rect.height <= 2000) for p in doc):
        raise ValueError('Halaman harus tanpa rotasi dan berukuran 150–2000 pt.')


def normalize_rect(page_no, rect, width, height):
    if type(page_no) is not int or not 0 <= page_no < 1000 or not all(math.isfinite(v) and v > 0 for v in (width,height)):
        raise ValueError('Ukuran atau halaman tidak valid.')
    r=fitz.Rect(rect)
    if not all(math.isfinite(v) for v in r):raise ValueError('Koordinat tidak valid.')
    r.normalize();r &= fitz.Rect(0,0,width,height)
    if r.width < 2 or r.height < 2:raise ValueError('Area terlalu kecil (minimum 2 pt).')
    return [page_no,r.x0/width,r.y0/height,r.x1/width,r.y1/height]


def page_rect(region,width,height):
    n,a,b,c,d=region
    if type(n) is not int or n<0 or not all(math.isfinite(v) and 0<=v<=1 for v in (a,b,c,d)) or not (a<c and b<d):
        raise ValueError('Region tidak valid.')
    return fitz.Rect(a*width,b*height,c*width,d*height)


def moved_rect(rect,dx,dy,width,height):
    r=fitz.Rect(rect);dx=max(-r.x0,min(dx,width-r.x1));dy=max(-r.y0,min(dy,height-r.y1))
    return fitz.Rect(r.x0+dx,r.y0+dy,r.x1+dx,r.y1+dy)


def page_words(page,profile):
    type3=any(f[2]=='Type3' for f in page.get_fonts())
    if type3:
        if profile=='waybill_evergreen':
            from docmatch_app.carriers.evergreen.evergreen_form import value_words
            words=value_words(page);method='Evergreen Type3'
        elif profile=='waybill_msc':
            from docmatch_app.carriers.msc.msc_form import value_words,is_msc_type3
            if not is_msc_type3(page.parent[0]):raise ValueError('Template MSC Type3 tidak terverifikasi.')
            words=value_words(page);method='MSC Type3'
        elif profile=='waybill_gsl':
            from docmatch_app.carriers.gsl.gsl_font_recovery import recover_page_words
            words=recover_page_words(page.parent,page.number);method='GSL Type3'
        else:
            from .glyph_recovery import recover_words
            words=recover_words(page);method='Universal Type3 (review)' 
        return words,method
    words=[{'word':w[4],'rect':fitz.Rect(w[:4]),'page':page.number} for w in page.get_text('words')]
    return words,'Native text'


def line_text(words):
    rows=[]
    for w in sorted(words,key=lambda w:(fitz.Rect(w['rect']).y0,fitz.Rect(w['rect']).x0)):
        r=fitz.Rect(w['rect']);cy=(r.y0+r.y1)/2
        row=next((row for row in reversed(rows[-4:]) if abs(row[0]-cy)<=max(2,min(4,r.height*.35))),None)
        if row is None:row=[cy,[]];rows.append(row)
        row[1].append(w)
    return '\n'.join(' '.join(w['word'] for w in sorted(row[1],key=lambda w:fitz.Rect(w['rect']).x0)) for row in rows)


def test_field(doc,profile,regions,cache=None, *, regional_ocr=False, parameter=None):
    """Only read words centered within explicitly drawn regions, in region order.
    Report missing regions/unknown glyphs; never infer from SI/PL or call production extraction.
    """
    cache={} if cache is None else cache
    from .extraction_cache import ExtractionCache
    managed = isinstance(cache, ExtractionCache)
    if managed: cache.bind(doc, profile)
    reports=[]
    for region in regions:
        n=region[0]
        if not 0<=n<len(doc):
            reports.append(dict(page=n,text='',status='missing_page',method='—',words=[]));continue
        page=doc[n];rect=page_rect(region,page.rect.width,page.rect.height)
        detection=None
        try:
            key=('detection',n)
            if managed: evidence=cache.get_or_compute(key, lambda: page_evidence(page))
            else:
                if key not in cache:cache[key]=page_evidence(page)
                evidence=cache[key]
            detection=classify_region(page,rect,evidence=evidence)
        except (ValueError,RuntimeError):
            detection={'kind':'unavailable','recommended_route':'manual_review'}
        decoder_failed=False
        try:
            if managed: words,method=cache.get_or_compute(('words',n), lambda: page_words(page,profile))
            else:
                if n not in cache:cache[n]=page_words(page,profile)
                words,method=cache[n]
        except (ValueError,RuntimeError) as exc:
            decoder_failed=True
            words,method=[],str(exc)
            if not regional_ocr:
                reports.append(dict(page=n,text='',status='unsupported',method=method,words=[],detection=detection));continue
        selected=[w for w in words if rect.contains((fitz.Rect(w['rect']).tl+fitz.Rect(w['rect']).br)*.5)]
        text=line_text(selected)
        bad=any(suspect_text(w['word']) for w in selected)
        if bad and detection is not None:
            detection=dict(detection,recommended_route='regional_ocr')
        status='unsupported' if decoder_failed else 'unknown_glyph' if bad else 'read' if text.strip() else 'empty'
        if method == 'Universal Type3 (review)' and status == 'read':
            status='unverified_glyph'
            if detection is not None: detection=dict(detection,recommended_route='manual_review')
        # OCR is explicitly enabled by the editor; production callers retain old behavior.
        if regional_ocr and (status in ('unknown_glyph','unverified_glyph','unsupported') or
                             (status == 'empty' and detection and detection.get('kind') in ('image_only','suspect_text','mixed'))):
            from docmatch_app.ocr.universal_region import read_candidate, OCRError
            try:
                candidate=cache.get_or_compute(('ocr',n,tuple(rect)), lambda: read_candidate(page,rect)) if managed else read_candidate(page,rect)
                if candidate:
                    reports.append(dict(page=n,text=candidate['text'],status='ocr_review',method='Regional OCR',words=[],detection=detection,confidence=candidate['confidence'],native_candidate=text,ocr_words=candidate.get('mapped_words',[]),coordinate_status=candidate.get('coordinate_status','incomplete')))
                    continue
                ocr_error='OCR tidak menemukan teks.'
            except (OCRError,ValueError,RuntimeError) as exc:
                ocr_error=str(exc)
            reports.append(dict(page=n,text=text,status='ocr_unavailable',method=ocr_error,words=selected,detection=detection))
            continue
        reports.append(dict(page=n,text=text,status=status,method=method,words=selected,detection=detection))
    from .region_aggregation import aggregate_regions
    result = aggregate_regions(reports)
    from .extraction_validation import validate_extraction
    result["validation"] = validate_extraction(result, parameter)
    if managed: result["cache_stats"] = cache.stats()
    return result

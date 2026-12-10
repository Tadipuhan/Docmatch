"""Read-only content diagnostics; not an OCR engine or accuracy guarantee."""
from __future__ import annotations
import pymupdf as fitz

def suspect_text(text):
    return any(c == "\ufffd" or ord(c)<32 or 0xe000<=ord(c)<=0xf8ff or 0xf0000<=ord(c)<=0xffffd or 0x100000<=ord(c)<=0x10fffd for c in text)

def page_evidence(page):
    words=[(tuple(w[:4]),w[4]) for w in page.get_text("words")]
    images=[tuple(i["bbox"]) for i in page.get_image_info()]
    type3=any(f[2]=="Type3" for f in page.get_fonts())
    return words,images,type3

def classify_region(page, rect=None, *, evidence=None):
    """Classify visible image overlap and native word centers, not semantic accuracy."""
    rect=fitz.Rect(page.rect if rect is None else rect) & page.rect
    words,images,type3=page_evidence(page) if evidence is None else evidence
    selected=[t for b,t in words if rect.contains((fitz.Rect(b).tl+fitz.Rect(b).br)*.5)]
    # Ignore tiny image intersections; logos can still count as image evidence.
    image_overlap=max(((rect & fitz.Rect(b)).get_area()/rect.get_area() for b in images),default=0) if rect.get_area()>0 else 0
    image_present=image_overlap>=.05
    bad=sum(suspect_text(t) for t in selected)
    if bad:
        kind="suspect_text";route="glyph_or_ocr" if type3 else "ocr_review"
    elif selected:
        kind="mixed" if image_present else "digital";route="native_review" if type3 or image_present else "native"
    elif image_present:
        kind="image_only";route="regional_ocr"
    else:
        kind="no_text_evidence";route="manual_review"
    return dict(kind=kind,recommended_route=route,native_words=len(selected),suspect_words=bad,
                page_has_type3=type3,image_overlap=round(image_overlap,4))

def classify_document(doc):
    pages=[classify_region(p) for p in doc]
    kinds={p["kind"] for p in pages}
    return dict(kind=next(iter(kinds)) if len(kinds)==1 else "mixed_pages" if kinds else "empty",pages=pages)

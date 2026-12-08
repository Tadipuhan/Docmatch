"""Offline OCR fallback for outline-only Meratus Way Bill; no shipment data constants."""
import hashlib
import re
import fitz
from docmatch_app.ocr.gsl_ocr import PageOCR, OCRError
from docmatch_app.documents.references.pl_si_reference import _record

# Coordinates calibrated on a 612 x 792 form; scaled to page dimensions.
ZONES = {'Waybill Number':(410,77,520,90),'Shipper':(55,40,305,96),
 'Consignee':(55,124,305,160),'Notify Party':(55,208,305,244),
 'Vessel':(182,292,242,311),'Voyage Number':(249,292,300,310),
 'Port of Loading':(182,330,307,341),'Port of Discharge':(310,330,432,341),
 'Place of Receipt':(55,330,181,341),'Place of Delivery':(438,330,559,341),
 'Container & Seal':(55,388,179,400),'Container Count':(349,375,405,386),
 'Quantity':(188,388,244,400),'Cargo Description':(273,406,428,415),
 'Invoice Number':(326,414,428,424),'Net Weight':(327,432,371,441),'Freight & Charges':(273,423,430,433),
 'Gross Weight':(434,564,500,576),'Gross Measurement':(514,564,563,576),
 'Freight Payable At':(55,711,210,722),'Term':(440,292,490,310),
 'Original Bills':(225,711,370,723),'Shipped on Board Date':(378,440,430,451)}
HEADERS={'Waybill Number':(385,69,410,78),'Shipper':(55,29,100,39),'Consignee':(55,114,110,123),'Notify Party':(55,198,110,207),'Vessel':(182,281,240,291),'Voyage Number':(246,281,300,291),'Port of Loading':(182,319,307,330),'Port of Discharge':(310,319,432,330),'Place of Receipt':(55,319,181,330),'Place of Delivery':(438,319,560,330),'Gross Weight':(434,548,500,565),'Gross Measurement':(501,548,563,565),'Cargo Description':(273,348,430,358),'Quantity':(182,348,244,367)}
_cache={}
def sparse(page):
    return not page.get_fonts() and len(page.get_text('words'))<10

def words(page):
    key=hashlib.sha256(page.get_pixmap(matrix=fitz.Matrix(1,1),alpha=False).samples).digest()
    if key not in _cache:
        if len(_cache)>=8:_cache.clear()
        _cache[key]=PageOCR(page.parent,300,annots=False).words(page.number)
    return _cache[key]

def region(page, zone):
    a,b,c,d=zone; W,H=page.rect.width,page.rect.height
    r=fitz.Rect(a*W/612,b*H/792,c*W/612,d*H/792)
    return [w for w in words(page) if r.contains((w['rect'].tl+w['rect'].br)*.5) and w['word']!='|']

def is_visual_meratus(page):
    if not sparse(page):return False
    try: ws=words(page)
    except OCRError: return False
    text=' '.join(w['word'] for w in ws).casefold()
    return all(s in text for s in ('meratus','way bill','received by the carrier','shipper','consignee','notify party')) and all(region(page,HEADERS[f]) for f in ('Shipper','Consignee','Notify Party','Vessel','Port of Loading'))

def extract_visual(page, chosen):
    words(page) # report missing OCR runtime explicitly
    if not is_visual_meratus(page):raise ValueError('Layout visual Meratus belum terverifikasi.')
    out={}
    for f in chosen:
        ws=region(page,ZONES[f]) if f in ZONES else []
        if f=='Shipper':ws=[w for w in ws if w['word']!='*']+ [w for w in region(page,(275,458,430,485)) if w['word']!='*']
        r=_record(ws,source='Meratus OCR offline')
        # Never mark ambiguous OCR as verified. No correction of O/0 by guessing.
        if ws and min(w['confidence'] for w in ws)<85:
            r.update(valid=False,reason='OCR confidence rendah; verifikasi manual')
        if f=='Net Weight':r.update(valid=False,reason='Koreksi merah pada dokumen; nilai perlu verifikasi manual')
        out[f]=r
    return out

def header_rect(page, field):
    ws=region(page,HEADERS[field]) if field in HEADERS else []
    if not ws:return None
    r=fitz.Rect(ws[0]['rect'])
    for w in ws[1:]:r|=w['rect']
    return r


def show_original(target, rect, source, pno):
    """Preserve pre-existing annotations on outline-only Meratus exports."""
    original=source[pno]
    if sparse(original) and is_visual_meratus(original) and any(original.annots() or []):
        with fitz.open() as copy:
            copy.insert_pdf(source,from_page=pno,to_page=pno,annots=True)
            if hasattr(copy,'bake'):
                copy.bake(annots=True,widgets=False)
                target.show_pdf_page(rect,copy,0)
            else:
                target.insert_image(rect,pixmap=original.get_pixmap(matrix=fitz.Matrix(3,3),annots=True,alpha=False))
    else:
        target.show_pdf_page(rect,source,pno)

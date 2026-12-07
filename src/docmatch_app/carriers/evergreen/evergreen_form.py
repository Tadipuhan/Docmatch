"""Evergreen Type3 value extraction using visually verified glyph hashes.
Unknown glyphs remain unknown, never inferred from reference values.
"""
import pymupdf as fitz
from docmatch_app.carriers.gsl.gsl_font_recovery import read_type3_font, glyph_hash, tight_char_rect
from docmatch_app.carriers.evergreen.evergreen_glyph_table import GLYPHS

# Normalized value-only zones, calibrated on the supplied Evergreen draft.
CELLS = {
 'Shipper':[(0,.067,.090,.55,.157)], 'Consignee':[(0,.067,.175,.55,.241)],
 'Notify Party':[(0,.067,.250,.55,.315)], 'Also Notify Party':[(0,.555,.275,.94,.338)],
 'Document Number':[(0,.555,.090,.94,.105)], 'Export References':[(0,.555,.119,.94,.140)],
 'Pre-Carriage':[(0,.067,.344,.33,.365)], 'Place of Receipt':[(0,.33,.344,.55,.365)],
 'Vessel':[(0,.067,.373,.185,.390)], 'Voyage Number':[(0,.185,.373,.33,.390)],
 'Port of Loading':[(0,.33,.373,.55,.390)], 'Port of Discharge':[(0,.067,.398,.33,.417)],
 'Place of Delivery':[(0,.33,.398,.55,.417)], 'Container & Seal':[(0,.067,.480,.325,.505)],
 'Cargo Description':[(0,.36,.505,.755,.548),(0,.36,.638,.755,.650)], 'Attached List':[(1,.36,.125,.85,.17)],
 'Weight & Measurement':[(0,.755,.451,.94,.475)], 'Freight & Charges':[(0,.36,.638,.755,.650)],
 'Waybill Number':[(0,.067,.845,.26,.872)], 'Place & Date of Issue':[(0,.26,.872,.58,.887)],
 'Additional Clauses':[],
}

def value_words(page):
    fonts=[f for f in page.get_fonts() if f[2]=='Type3']
    if len(fonts)!=1:return []
    streams=read_type3_font(page.parent,fonts[0][0]); mapping={k:GLYPHS.get(glyph_hash(v),'�') for k,v in streams.items()}
    # Data uses monospaced Type3 glyphs of ~10 pt; exclude labels/watermark.
    out=[]
    for b in page.get_text('rawdict')['blocks']:
        for line in b.get('lines',[]):
            pending=[]
            def flush():
                if pending:
                    r=fitz.Rect(pending[0][1]);
                    for _,rr in pending[1:]:r|=rr
                    out.append({'word':''.join(c for c,_ in pending),'rect':r,'page':page.number,'chars':[rr for _,rr in pending]});pending.clear()
            for span in line['spans']:
                size=span['size']
                if not 9.5<=size<=11:flush();continue
                for c in span['chars']:
                    val=mapping.get(ord(c['c']),'�')
                    if val==' ':flush();continue
                    r=fitz.Rect(tight_char_rect(c['bbox'],c['origin'],size,force=True))
                    if pending and r.x0-pending[-1][1].x1>size*.6:flush()
                    pending.append((val,r))
            flush()
    return out

def extract_evergreen(doc, chosen):
    cache={p.number:value_words(p) for p in doc}; result={}
    for name in chosen:
        words=[]
        for n,x0,y0,x1,y1 in CELLS.get(name,[]):
            if n>=len(doc):continue
            p=doc[n]; rect=fitz.Rect(x0*p.rect.width,y0*p.rect.height,x1*p.rect.width,y1*p.rect.height)
            words.extend(w for w in cache[n] if rect.contains((w['rect'].tl+w['rect'].br)*.5))
        words.sort(key=lambda w:(w['page'],round(w['rect'].y0/3),w['rect'].x0))
        text=' '.join(w['word'] for w in words)
        result[name]={'text':text,'words':words,'valid':bool(words) and '�' not in text,'source':'Evergreen Type3', 'reason':'Periksa manual jika glyph/field tidak terverifikasi'}
    # Explicit continuation markers in the cargo column belong to addresses.
    # Resolve only when both marker and its associated address are present.
    def rows(n, low, high, left=.36, right=.755):
        p=doc[n]; r=fitz.Rect(left*p.rect.width,low*p.rect.height,right*p.rect.width,high*p.rect.height)
        return sorted([w for w in cache[n] if r.contains((w['rect'].tl+w['rect'].br)*.5)],key=lambda w:(round(w['rect'].y0/3),w['rect'].x0))
    for field,marker,lo,hi in [('Shipper','*',.548,.586),('Consignee','**',.586,.608)]:
        if field in result and result[field]['words'] and result[field]['words'][-1]['word']==marker:
            tail=rows(0,lo,hi)
            if tail and tail[0]['word']==marker:
                rec=result[field]; rec['words']=rec['words'][:-1]+tail[1:]
                rec['text']=' '.join(w['word'] for w in rec['words']);rec['valid']='�' not in rec['text']
    if 'Notify Party' in result:
        rec=result['Notify Party']; extra=rows(0,.275,.338,.555,.94)
        if extra and extra[-1]['word']=='***' and len(doc)>1:
            tail=rows(1,.125,.17)
            if tail and tail[0]['word']=='***': extra=extra[:-1]+tail[1:]
        if extra:
            rec['words']+=extra;rec['text']=' '.join(w['word'] for w in rec['words']);rec['valid']=bool(rec['text']) and '�' not in rec['text'] and '***' not in rec['text']
    return result

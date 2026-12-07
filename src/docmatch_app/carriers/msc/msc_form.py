"""Offline MSC Type3 front-page decoder. Never decode unknown glyphs by guessing.
Calibrated against the original visually inspected MSC SWB (01/2017 layout).
Coordinates below are normalized to the page; no shipment values are embedded.
"""
from functools import lru_cache
import re
import pymupdf as fitz
from docmatch_app.carriers.gsl import gsl_font_recovery as recovery
from docmatch_app.carriers.msc.msc_glyph_table import GLYPHS

# Baseline-value zones in the 612x792 reference geometry, normalized on use.
ZONES = {
 'Waybill Number': (450,20,566,35), 'Document Type':(312,20,440,47),
 'Shipper':(48,78,309,116), 'Consignee':(48,122,309,163),
 'Notify Party':(48,181,309,220), 'Vessel / Voyage':(48,238,225,246),
 'Booking Number':(48,263,151,273), 'Port of Loading':(228,237,370,245),
 'Port of Discharge':(228,263,370,273), 'Shipper Reference':(153,263,225,273),
 'Place of Receipt':(371,237,566,245), 'Place of Delivery':(371,263,566,273),
 'Container Count':(207,705,250,716), 'Freight & Charges':(49,557,200,567),
 'Place of Issue':(150,725,204,734), 'Date of Issue':(120,739,205,747),
 'Shipped on Board Date':(206,730,360,739), 'Number of Rider Pages':(470,60,510,66),
 'Gross Weight':(476,430,514,438), 'Gross Measurement':(525,430,568,438),
 'Quantity':(160,307,209,315), 'Container & Seal':(46,308,140,340),
 'Cargo Description':(160,307,466,331), 'Invoice Number':(202,315,250,322),
 'Discharge Port Agent':(312,181,444,211),
}
# Header text regions, not guessed positions of matching values.
HEADERS={
 'Shipper':(48,70,110,77), 'Consignee':(48,117,110,125),
 'Notify Party':(48,168,309,179), 'Vessel / Voyage':(48,229,225,237),
 'Booking Number':(48,249,151,258), 'Port of Loading':(228,229,370,237),
 'Port of Discharge':(228,249,370,258), 'Place of Receipt':(371,229,566,237),
 'Place of Delivery':(371,249,566,258), 'Waybill Number':(312,26,440,35),
 'Container & Seal':(46,288,155,302), 'Cargo Description':(160,287,466,301),
 'Gross Weight':(465,287,514,303), 'Gross Measurement':(514,287,566,303),
 'Quantity':(160,307,209,315), 'Invoice Number':(160,315,201,322),
 'Container Count':(207,689,360,701), 'Freight & Charges':(49,542,360,553),
 'Discharge Port Agent':(312,174,444,181),
}

def _font(page):
    fonts=[f for f in page.get_fonts() if f[2]=='Type3']
    if len(fonts)!=1:return None
    streams=recovery.read_type3_font(page.parent,fonts[0][0]);
    if sum(isinstance(v,bytes) and recovery.glyph_hash(v) in GLYPHS and not recovery.glyph_is_blank(v) for v in streams.values())<35:return None
    return streams

@lru_cache(maxsize=512)
def _ink_bounds(stream):
    # MSC outline uses 0.01-scale font units and positive y above baseline.
    # Control points bound the painted curve conservatively.
    pts=[]
    for line in stream.decode('ascii',errors='ignore').splitlines():
        t=line.split()
        if not t or t[-1] not in ('m','l','c','v','y'):continue
        try:nums=[float(x) for x in t[:-1]]
        except ValueError:continue
        pts.extend(zip(nums[::2],nums[1::2]))
    if not pts:return None
    xs,ys=zip(*pts)
    return min(xs)*.01,min(ys)*.01,max(xs)*.01,max(ys)*.01

def _characters(page):
    streams=_font(page)
    if streams is None:return []
    mapping={k:(' ' if recovery.glyph_is_blank(v) else GLYPHS.get(recovery.glyph_hash(v),'\ufffd')) for k,v in streams.items()}
    out=[]
    for b in page.get_text('rawdict')['blocks']:
        for line in b.get('lines',[]):
            if abs(line.get('dir',(1,0))[1])>.01:continue
            for span in line['spans']:
                size=span['size']
                for c in span['chars']:
                    x,y=c['origin'];code=ord(c['c']);val=mapping.get(code,'\ufffd')
                    bounds=_ink_bounds(streams[code]) if code in streams else None
                    if bounds:
                        a,b,d,e=bounds;r=fitz.Rect(x+a*size,y-e*size,x+d*size,y-b*size)
                    else:r=fitz.Rect(x,y-size*.75,x+size*.28,y)
                    out.append((x,y,size,val,r))
    return out

def value_words(page):
    chars=_characters(page)
    # Raw PDF spans often split every space and each fragment. Assemble by
    # baseline, not span, and split large horizontal gaps between columns.
    rows=[]
    for c in sorted(chars,key=lambda q:(q[1],q[0])):
        row=next((r for r in reversed(rows[-5:]) if abs(r[0]-c[1])<.38),None)
        if row is None:row=[c[1],[]];rows.append(row)
        row[1].append(c)
    out=[]
    for y,items in rows:
        pending=[]
        def flush():
            if not pending:return
            r=fitz.Rect(pending[0][4]); cr=[]
            for c in pending:r|=c[4];cr.append(c[4])
            out.append({'word':''.join(c[3] for c in pending),'rect':r,'page':page.number,'baseline':y,'chars':cr})
            pending.clear()
        for c in sorted(items,key=lambda q:q[0]):
            if c[3]==' ':flush();continue
            if pending and (c[0]-pending[-1][4].x1>max(c[2],pending[-1][2])*.42 or abs(c[2]-pending[-1][2])>1.2):flush()
            pending.append(c)
        flush()
    return out

def _in_zone(words,page,zone):
    a,b,c,d=zone;W,H=page.rect.width,page.rect.height
    return [w for w in words if a<=((w['rect'].x0+w['rect'].x1)/2)*612/W<=c and b<=w['baseline']*792/H<=d]

def _text(words):return ' '.join(w['word'] for w in words)

def is_msc_type3(page):
    if _font(page) is None:return False
    words=value_words(page)
    top=re.sub(r'\W','',_text(_in_zone(words,page,(88,20,310,37)))).upper()
    title=re.sub(r'\W','',_text(_in_zone(words,page,(311,20,440,37)))).upper()
    # Independent readable carrier/title and address labels. Font match alone is insufficient.
    return ('MEDITERRANEANSHIPPINGCOMPANY' in top and 'SEAWAYBILL' in title and
            any(w['word'].upper()=='SHIPPER:' for w in _in_zone(words,page,HEADERS['Shipper'])) and
            'CONSIGNEE:' in _text(_in_zone(words,page,HEADERS['Consignee'])).upper() and
            'VESSEL' in _text(_in_zone(words,page,HEADERS['Vessel / Voyage'])).upper() and
            'PORTOFLOADING' in _text(_in_zone(words,page,HEADERS['Port of Loading'])).upper().replace(' ',''))

def extract_msc(doc,chosen):
    if not is_msc_type3(doc[0]):raise ValueError('Format/encoding Type3 MSC belum terverifikasi; periksa manual.')
    page=doc[0]; words=value_words(page); result={}
    for field in chosen:
        ws=_in_zone(words,page,ZONES[field]) if field in ZONES else []
        # Remove placeholder-only fields, never interpret X as actual values.
        ws=[w for w in ws if not re.match(r'^X{3,}',w['word'],re.I)]
        if field in ('Shipper','Consignee','Notify Party'):
            # Separate main address from email, which can wrap in a right-side subcolumn.
            main=[w for w in ws if w['rect'].x0<.35*page.rect.width]
            email=[w for w in ws if w not in main]
            if email:
                email_text=''.join(w['word'] for w in email)
                if '@' in email_text and '\ufffd' not in email_text:
                    r=fitz.Rect(email[0]['rect'])
                    for w in email[1:]:r|=w['rect']
                    main+=email # keep the real boxes for each line, not a large rectangle
                    text=_text([w for w in main if w not in email])+' '+email_text
                else:text=_text(main+email)
            else:text=_text(main)
            ws=main
            if field=='Shipper':
                # MSC prints shipper phone and tax ID below cargo, preceded by '*PHONE'.
                extra=_in_zone(words,page,(160,339,465,354))
                if extra and re.search(r'PHONE',_text(extra),re.I):
                    ws+=extra;text+=' '+_text(extra).lstrip('*')
        else:text=_text(ws)
        if field=='Document Type':text='SEA WAYBILL DRAFT' if 'DRAFT' in text and 'WAYBILL' in text.replace(' ','') else text
        if field=='Cargo Description':
            if len(ws)>=3 and ws[0]['word'].isdigit() and re.fullmatch(r'PACKAGE\(S\)',ws[1]['word'],re.I) and ws[2]['word'].casefold()=='of':
                ws=ws[3:]
            text=_text(ws)
        result[field]={'text':text,'words':ws,'valid':bool(text) and '\ufffd' not in text,'source':'MSC Type3','reason':'Field kosong atau glyph tidak terverifikasi' if not text or '\ufffd' in text else ''}
    return result

def header_rect(page,field):
    if field not in HEADERS:return None
    ws=_in_zone(value_words(page),page,HEADERS[field]);
    if not ws or any('\ufffd' in w['word'] for w in ws):return None
    # Only the first printed header line, not the full explanatory paragraph.
    y=min(w['baseline'] for w in ws); ws=[w for w in ws if abs(w['baseline']-y)<.5]
    if not ws:return None
    r=fitz.Rect(ws[0]['rect'])
    for w in ws[1:]:r|=w['rect']
    return r

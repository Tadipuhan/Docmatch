"""Conservative, opt-in native-layout reuse. Never infer a new validation pass.

Only fixed first-page fields with a known printed heading and independent
carrier extraction agreement qualify. No OCR, auto-shifting, or shipment values
in the persisted signature. Other PDFs retain the exact-sample gate.
"""
from __future__ import annotations
import math
import re
import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import validate_pdf, test_field, page_rect
from docmatch_app.templates.template_detection import detect_pdf, VARIANTS

# Canonical printed headings, not shipment values. Restrict v1 to stable fields.
LABELS={
    'shipper':r'shipper(?:\s*/\s*exporter)?(?:\s*\(.*\))?',
    'consignee':r'consignee(?:\s*\(.*\))?',
    'notify':r'notify party(?:\s*\(.*\)|,\s*carrier not to be responsible for failure to notify)?',
    'loading':r'port of loading', 'discharge':r'port of discharge',
    'receipt':r'place of receipt', 'delivery':r'(?:final )?place of delivery',
    'vessel':r'vessel(?:\s*/\s*voyage(?: no\.?)?)?',
    'waybill':r'(?:sea )?waybill (?:number|no\.?)|(?:bill of lading|b/l|bl) (?:number|no\.?)',
    'document':r'document (?:number|no\.?)', 'booking':r'booking (?:number|no\.?)',
    'export':r'export references?',
}
FIELDS={'Shipper':'shipper','Consignee':'consignee','Notify Party':'notify',
        'Port of Loading':'loading','Port of Discharge':'discharge','Place of Receipt':'receipt',
        'Place of Delivery':'delivery','Final Place of Delivery':'delivery','Vessel':'vessel',
        'Vessel / Voyage':'vessel','Waybill Number':'waybill','Document Number':'document',
        'Booking Number':'booking','Export References':'export'}
SUPPORTED=set(VARIANTS)-{'evg-type3','msc-type3','gsl-standard','meratus-visual'}
ANCHOR_TOL=1.5 # pt, no coordinate shifting; boundaries checked separately
SIZE_TOL=.5


def _fail(message):raise ValueError('Reuse layout ditolak: '+message)


def _layout(pdf, profile):
    detected=detect_pdf(pdf,allow_visual=False)
    if detected.status!='recognized' or detected.profile!=profile or detected.variant not in SUPPORTED:
        _fail('profil/varian native belum didukung atau tidak pasti.')
    with fitz.open(pdf) as doc:
        validate_pdf(doc)
        p=doc[0]
        if any(f[2]=='Type3' for f in p.get_fonts()):_fail('Type3 belum didukung untuk reuse.')
        sizes=[[round(v,3) for v in (*page.rect,*page.cropbox,*page.mediabox)] for page in doc]
        anchors={}
        for b in p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
            for line in b.get('lines',[]):
                if line['bbox'][1]>.48*p.rect.height or abs(line.get('dir',(1,0))[1])>.01:continue
                text=' '.join(' '.join(s['text'] for s in line['spans']).casefold().split())
                text=re.sub(r'^\(\d+\)\s*','',text).rstrip(' *:')
                for key,pattern in LABELS.items():
                    if re.fullmatch(pattern,text):
                        box=[round(float(v),3) for v in line['bbox']]
                        if key in anchors and anchors[key]!=box:_fail('label ganda: '+key)
                        anchors[key]=box
        if not {'shipper','consignee','notify'}<=anchors.keys() or len(anchors)<5:
            _fail('label tetap tidak cukup untuk sidik layout.')
        return dict(version=1,variant=detected.variant,pages=sizes,anchors=anchors)


def validate_signature(sig,profile):
    from docmatch_app.templates.template_catalog import default_catalog
    if not isinstance(sig,dict) or set(sig)!={'version','variant','pages','anchors'} or type(sig['version']) is not int or sig['version']!=1:
        _fail('struktur sidik layout tidak valid.')
    if not isinstance(sig['variant'],str) or sig['variant'] not in SUPPORTED or not any(t['id']==sig['variant'] and t['profile']==profile for t in default_catalog()):_fail('varian tidak sesuai.')
    def coords(v,n):return isinstance(v,list) and len(v)==n and all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=10000 for x in v)
    pages=sig['pages'];anchors=sig['anchors']
    if not isinstance(pages,list) or not 1<=len(pages)<=10 or any(not coords(p,12) for p in pages):_fail('ukuran halaman tidak valid.')
    if not isinstance(anchors,dict) or not {'shipper','consignee','notify'}<=anchors.keys() or len(anchors)<5 or not anchors.keys()<=LABELS.keys() or any(not coords(r,4) or not (r[0]<r[2] and r[1]<r[3]) for r in anchors.values()):_fail('label sidik layout tidak valid.')


def _field_guard(pdf,template,layout):
    """Check ALL mapped fields, not only selected subset, against preset engine.
    The independent engine is a cross-check, not independent human ground truth.
    """
    from docmatch_app.core.comparison.waybill_rules import extract, profile_field_names
    names={f['name'] for f in template['fields']}
    if not names or not names<=set(profile_field_names(template['profile'])) or not names<=FIELDS.keys():_fail('field dinamis atau tidak didukung; validasi per PDF diperlukan.')
    with fitz.open(pdf) as doc:
        validate_pdf(doc);p=doc[0];cache={};records={}
        for field in template['fields']:
            name=field['name'];regions=field['regions'];key=FIELDS[name]
            if len(regions)!=1 or regions[0][0]!=0 or key not in layout['anchors']:_fail('region/label tetap tidak tersedia: '+name)
            rect=page_rect(regions[0],p.rect.width,p.rect.height);label=fitz.Rect(layout['anchors'][key])
            # Region must be immediately below its own heading, not a distant cell.
            if rect.y0<label.y1-2 or rect.y0-label.y1>35 or rect.x0>label.x1+10 or rect.x1<label.x0-2:
                _fail('region tidak dekat dengan label: '+name)
            if any(rect.intersects(fitz.Rect(v)) and (rect & fitz.Rect(v)).get_area()>2 for v in layout['anchors'].values()):_fail('region menyentuh label: '+name)
            result=test_field(doc,template['profile'],regions,cache)
            if not result['read'] or not result['words']:_fail('value tidak terbaca: '+name)
            # Do not allow words clipped by the fixed region or near its edge.
            # Ignore native font bounding-box rounding of at most 0.5 pt.
            safe=fitz.Rect(rect.x0-.5,rect.y0-.5,rect.x1+.5,rect.y1+.5)
            for word in cache[0][0]:
                wr=fitz.Rect(word['rect'])
                if rect.intersects(wr) and (rect & wr).get_area()>1 and not safe.contains(wr):_fail('teks terpotong di batas region: '+name)
            records[name]=result
    baseline=extract(pdf,names,template['profile'])
    for name,result in records.items():
        ref=baseline.get(name,{})
        if ref.get('valid',True) is False or not ref.get('words') or ' '.join(ref.get('text','').split())!=' '.join(result['text'].split()):_fail('hasil berbeda dari pembacaan preset: '+name)
        # Same text elsewhere in the document must not pass.
        def locations(words):return sorted((w['page'],w['word'],*(round(v,1) for v in w['rect'])) for w in words)
        if locations(ref['words'])!=locations(result['words']):_fail('lokasi value berbeda dari preset: '+name)
    return records


def build_signature(pdf,template):
    from docmatch_app.templates.template_validation import file_hash
    digest=file_hash(pdf);sig=_layout(pdf,template['profile']);validate_signature(sig,template['profile']);_field_guard(pdf,template,sig)
    if file_hash(pdf)!=digest:_fail('PDF berubah selama pembuatan sidik.')
    return sig


def compare_signatures(old,new):
    if old['variant']!=new['variant'] or len(old['pages'])!=len(new['pages']):_fail('varian atau jumlah halaman berbeda.')
    if any(abs(a-b)>SIZE_TOL for p,q in zip(old['pages'],new['pages']) for a,b in zip(p,q)):_fail('ukuran/crop halaman berbeda.')
    if old['anchors'].keys()!=new['anchors'].keys() or any(abs(a-b)>ANCHOR_TOL for k in old['anchors'] for a,b in zip(old['anchors'][k],new['anchors'][k])):_fail('label hilang, bertambah, atau bergeser.')


def verify_reuse(pdf,template):
    from docmatch_app.templates.template_validation import file_hash
    digest=file_hash(pdf);proof=template['validation'];old=proof.get('layout')
    if not old:_fail('template masih terikat sampel asli.')
    new=_layout(pdf,template['profile'])
    signatures=[s['layout'] for s in proof['samples']] if 'samples' in proof else [old]
    for signature in signatures:
        validate_signature(signature,template['profile']);compare_signatures(signature,new)
    records=_field_guard(pdf,template,new)
    if file_hash(pdf)!=digest:_fail('PDF berubah selama pemeriksaan layout.')
    return records

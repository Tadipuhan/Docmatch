"""Shared comparison settings for template preview and production."""
from __future__ import annotations
from decimal import Decimal, localcontext
import re
import unicodedata
import math

MODES=('text','weight','volume','count')
FORMATS=('dot','comma')
VALIDATORS=('none','identifier','hs_code')
STRICT_FIELDS={'booking number','waybill number','document number','invoice number','container & seal','container no.','seal no.','hs code','service contract number','reference number','shipper reference','export references','voyage number','vessel / voyage'}

from docmatch_app.utils.performance import measure as _perf_measure

def strict_field(field):
    f=field.casefold()
    return f in STRICT_FIELDS or 'container & seal' in f or 'cont & seal' in f or 'seal.no' in f or 'container details' in f

def allowed_modes(field):
    f=field.casefold()
    if f in ('gross weight','net weight'):return ('text','weight')
    if f=='gross measurement':return ('text','volume')
    if f in ('quantity','container count','number of original waybills','original bills','number of rider pages'):return ('text','count')
    return ('text',)

def default_rule(field):
    return dict(mode='text',ignore_case=False,collapse_whitespace=False,ignore_punctuation=False,
                reference_format='dot',examined_format='dot',tolerance=0.0,required=True,
                validator='none',aliases=[])

def alias_key(text):
    return ' '.join(unicodedata.normalize('NFKC',text).casefold().strip().rstrip(':').split())

def validate_rule(rule,field):
    if not isinstance(rule,dict) or set(rule)!=set(default_rule(field)):
        raise ValueError('Struktur aturan pembandingan tidak valid.')
    if rule['mode'] not in allowed_modes(field):raise ValueError('Mode pembandingan tidak didukung untuk '+field)
    for k in ('ignore_case','collapse_whitespace','ignore_punctuation','required'):
        if type(rule[k]) is not bool:raise ValueError('Opsi tidak valid: '+k)
    if strict_field(field) and rule['ignore_punctuation']:raise ValueError('Tanda baca identifier wajib dipertahankan.')
    if rule['reference_format'] not in FORMATS or rule['examined_format'] not in FORMATS or rule['validator'] not in VALIDATORS:raise ValueError('Format / validator tidak dikenal.')
    t=rule['tolerance']
    if type(t) not in (float,int) or not 0<=t<=100000 or not math.isfinite(t) or (rule['mode'] not in ('weight','volume') and t!=0):raise ValueError('Toleransi hanya untuk berat atau volume; harus 0–100000.')
    if rule['mode']!='text' and (rule['validator']!='none' or rule['ignore_punctuation'] or rule['collapse_whitespace'] or rule['ignore_case']):raise ValueError('Opsi normalisasi teks hanya berlaku pada mode teks.')
    aliases=rule['aliases']
    if not isinstance(aliases,list) or len(aliases)>30 or any(not isinstance(a,str) or not alias_key(a) or len(a)>120 or '\n' in a or '\r' in a for a in aliases):raise ValueError('Alias tidak valid (maksimal 30, masing-masing 120 karakter).')
    keys=[alias_key(a) for a in aliases]
    if len(keys)!=len(set(keys)) or alias_key(field) in keys:raise ValueError('Alias duplikat atau sama dengan nama field.')
    return rule

def validate_rules(rules,fields):
    if not isinstance(rules,dict) or not set(rules)<=set(fields):raise ValueError('Field pembandingan tidak dikenal.')
    names={}
    for f in fields:
        k=alias_key(f)
        if k in names and names[k]!=f:raise ValueError('Nama field ambigu: '+f)
        names[k]=f
    for field,rule in rules.items():
        validate_rule(rule,field)
        for alias in rule['aliases']:
            k=alias_key(alias)
            if k in names and names[k]!=field:raise ValueError(f'Alias {alias!r} bertabrakan dengan {names[k]}.')
            names[k]=field
    return rules

def resolve_alias(label,rules,fields):
    validate_rules(rules,fields)
    key=alias_key(label)
    return next((f for f in fields if key in [alias_key(f)]+[alias_key(a) for a in rules.get(f,{}).get('aliases',[])]),None)

def normalize_text(value,rule):
    # Punctuation becomes a separator, not concatenation. Never used for identifiers.
    if rule['ignore_punctuation']:value=''.join(' ' if unicodedata.category(c).startswith('P') else c for c in value)
    if rule['collapse_whitespace']:value=' '.join(value.split())
    if rule['ignore_case']:value=value.casefold()
    return value

UNITS={'weight':{'KG':('kg','1'),'KGS':('kg','1'),'G':('kg','0.001'),'MT':('kg','1000'),'TONNE':('kg','1000'),'TONNES':('kg','1000')},
       'volume':{'CBM':('m³','1'),'M3':('m³','1'),'M³':('m³','1'),'L':('m³','0.001')},
       'count':{'':('tanpa satuan','1'),'PCS':('pieces','1'),'PIECE':('pieces','1'),'PIECES':('pieces','1'),'PACKAGE':('packages','1'),'PACKAGES':('packages','1'),'PKGS':('packages','1'),'PKG':('packages','1'),'CONTAINER':('containers','1'),'CONTAINERS':('containers','1')}}

def parse_numeric(value,mode,style):
    # Require one scalar. Explicit locale; do not guess 1,500 vs 1.500.
    m=re.fullmatch(r'\s*([0-9][0-9.,]{0,39})\s*([A-Za-z0-9³]*)\s*',value)
    if not m:raise ValueError('Harus satu angka non-negatif dengan satuan yang sesuai.')
    number,unit=m.groups();unit=unit.upper();dec,group=('.',',') if style=='dot' else (',','.')
    pattern=rf'(?:[0-9]+|[0-9]{{1,3}}(?:{re.escape(group)}[0-9]{{3}})+)(?:{re.escape(dec)}[0-9]+)?'
    if not re.fullmatch(pattern,number):raise ValueError('Pemisah angka tidak sesuai format yang dipilih.')
    if unit not in UNITS[mode]:raise ValueError('Satuan tidak didukung atau belum dicantumkan.')
    dimension,factor=UNITS[mode][unit]
    with localcontext() as ctx:
        ctx.prec=60
        n=Decimal(number.replace(group,'').replace(dec,'.'))*Decimal(factor)
    if mode=='count' and n!=n.to_integral_value():raise ValueError('Jumlah harus bilangan bulat.')
    return n,dimension

def _format_valid(value,validator):
    if validator=='identifier':return bool(re.fullmatch(r'[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)*',value))
    if validator=='hs_code':return all(6<=len(re.sub(r'[.-]','',v.strip()))<=10 and re.fullmatch(r'(?:[0-9]{6,10}|[0-9]{4}(?:[.-][0-9]{2,3}){1,3}|[0-9]{2}(?:[.-][0-9]{2}){2,4})',v.strip()) for v in value.split(','))
    return True

@_perf_measure("comparison.comparison_settings.compare_values")
def compare_values(field,rule,reference,examined):
    validate_rule(rule,field)
    result=dict(status='invalid',reference='',examined='',difference=None,unit='',message='')
    if any(not isinstance(v,str) or len(v)>20000 for v in (reference,examined)):
        result['message']='Value harus berupa teks maksimal 20000 karakter.';return result
    if not reference.strip() or not examined.strip():
        result['status']='not_compared' if not rule['required'] and not reference.strip() and not examined.strip() else 'missing'
        result['message']='Value kosong; tidak dianggap sesuai.';return result
    if rule['mode']=='text':
        a,b=(normalize_text(v,rule) for v in (reference,examined));result.update(reference=a,examined=b)
        if not a.strip() or not b.strip() or not all(_format_valid(v,rule['validator']) for v in (a,b)):
            result['message']='Value kosong setelah normalisasi atau format tidak valid.';return result
        result['status']='match' if a==b else 'different';result['message']='Perbandingan teks setelah normalisasi.';return result
    try:
        a,au=parse_numeric(reference,rule['mode'],rule['reference_format']);b,bu=parse_numeric(examined,rule['mode'],rule['examined_format'])
    except ValueError as exc:result['message']=str(exc);return result
    result.update(reference=f'{a:f} {au}',examined=f'{b:f} {bu}')
    if au!=bu:result['message']='Satuan/jenis jumlah berbeda; tidak dapat dibandingkan.';return result
    with localcontext() as ctx:
        ctx.prec=70;delta=abs(a-b)
    tolerance=Decimal(str(rule['tolerance']));result.update(unit=au,difference=f'{delta:f}',status='match' if delta==0 else 'within_tolerance' if delta<=tolerance else 'different',message=f'Toleransi absolut: {tolerance:f} {au}.')
    return result

def compare_production_records(field, rule, reference, examined):
    """Apply the same rule as preview, but require verified PDF provenance."""
    validate_rule(rule, field)
    if not examined.get('valid'):
        return dict(status='review', message='Ekstraksi Dokumen B belum terverifikasi.')
    for record in (reference, examined):
        if (record.get('valid') is False or not record.get('words')
                or not isinstance(record.get('text'), str)
                or not record['text'].strip()
                or '\ufffd' in record['text']
                or any('\ufffd' in str(w.get('word','')) for w in record['words'])):
            return dict(status='review', message='Value atau koordinat belum terverifikasi.')
    return compare_values(field, rule, reference['text'], examined['text'])

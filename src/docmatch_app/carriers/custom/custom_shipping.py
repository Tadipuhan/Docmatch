"""Local custom shipping line identity. No carrier-specific fallback or auto detection."""
from __future__ import annotations
import hashlib
import re
import unicodedata

PREFIX='waybill_custom_'
# Canonical parameters shared with the existing independent reference readers.
FIELDS=('Shipper','Consignee','Notify Party','Waybill Number','Booking Number',
        'Vessel / Voyage','Vessel','Voyage Number','Place of Receipt','Port of Loading',
        'Port of Discharge','Place of Delivery','Final Place of Delivery','Container & Seal',
        'Container Count','Quantity','No & Kind of Packages','Cargo Description',
        'Gross Weight','Gross Measurement','Net Weight','Invoice Number','Freight & Charges',
        'Place & Date of Issue','Date of Issue','Discharge Port Agent')
INITIAL_FIELDS=('Shipper','Consignee','Notify Party','Waybill Number','Port of Loading','Port of Discharge')


def is_custom(profile):
    return isinstance(profile,str) and re.fullmatch(PREFIX+r'[0-9a-f]{32}',profile) is not None


def name_key(name):
    return ' '.join(unicodedata.normalize('NFKC',name).casefold().split())


def clean_name(name):
    if not isinstance(name,str) or any(unicodedata.category(c).startswith('C') for c in name):
        raise ValueError('Nama shipping line tidak valid.')
    name=' '.join(unicodedata.normalize('NFKC',name).split())
    if not name or len(name)>80:raise ValueError('Nama shipping line wajib diisi (maksimal 80 karakter).')
    from docmatch_app.core.comparison.cross_carrier import PROFILES
    reserved={name_key(n) for _,n in PROFILES}|{'anl','cnc','cma cgm','gsl','msc','ocean network express','mediterranean shipping company','evergreen line','golden star line'}
    if name_key(name) in reserved:raise ValueError('Nama shipping line sudah digunakan oleh profil bawaan.')
    return name


def profile_id(name):
    return PREFIX+hashlib.sha256(name_key(clean_name(name)).encode('utf-8')).hexdigest()[:32]


def labels(data):
    from docmatch_app.core.comparison.cross_carrier import PROFILES
    result=dict(PROFILES)
    for d in data['drafts']:
        if is_custom(d['profile']):result.setdefault(d['profile'],d['shipping_line'])
    return result


def display_name(d):
    from docmatch_app.core.comparison.cross_carrier import PROFILE_LABELS
    return d['shipping_line'] if is_custom(d['profile']) else PROFILE_LABELS[d['profile']]


def available_fields(data,profile,pdf=None):
    from docmatch_app.templates.template_multi_validation import sample_hashes
    from docmatch_app.templates.template_validation import file_hash
    digest=file_hash(pdf) if pdf else None
    drafts=[d for d in data['drafts'] if d['profile']==profile and d.get('validation') and (digest is None or digest in sample_hashes(d['validation']))]
    names={f['name'] for d in drafts for f in d['fields']}
    return [n for n in FIELDS if n in names]

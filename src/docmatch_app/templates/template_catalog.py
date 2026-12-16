"""Offline draft catalog. Production uses explicit validated sample-bound snapshots only.
Built-in descriptions are derived from existing preset definitions, not PDF guesses.
"""
from __future__ import annotations
import copy
import json
import os
import tempfile
import uuid
from pathlib import Path
from docmatch_app.core.comparison.cross_carrier import PROFILES
from docmatch_app.templates.annotation_settings import validate_layouts
from docmatch_app.templates.comparison_settings import validate_rules
from docmatch_app.carriers.custom.custom_shipping import is_custom, clean_name, profile_id, FIELDS as CUSTOM_FIELDS

SCHEMA_VERSION = 1
PROFILE_IDS = dict(PROFILES)
KINDS = ('BL / SWB', 'Bill of Lading', 'Sea Waybill', 'Rider / Attached List', 'Lainnya')


def default_catalog():
    from docmatch_app.core.comparison import waybill_rules as w
    from docmatch_app.carriers.evergreen.evergreen_form import CELLS as evg_type3
    from docmatch_app.carriers.msc.msc_form import ZONES as msc_type3
    definitions = [
        ('anl-standard','waybill_anl','Standard ANL / CNC / CMA CGM','BL / SWB', {n:[(0,*b)] for n,b in w.FIELDS},'Aturan native + pemetaan dinamis ANL.'),
        ('evg-native','waybill_evergreen','Native text','BL / SWB',w.EVERGREEN_CELLS,'Koordinat dasar native; aturan lanjutan tetap di engine.'),
        ('evg-type3','waybill_evergreen','Type3','BL / SWB',evg_type3,'Decoding glyph khusus Evergreen.'),
        ('gsl-standard','waybill_gsl','Standard GSL','BL / SWB',w.GSL_CELLS,'Pemetaan garis formulir dan recovery font/OCR.'),
        ('one-standard','waybill_one','Standard ONE','BL / SWB',w.ONE_CELLS,'BL dan SWB berbagi layout; lampiran tercakup.'),
        ('maersk-draft','waybill_maersk','DRAFT','BL / SWB',w.MAERSK_DRAFT_CELLS,'Varian posisi Notify Party kiri.'),
        ('maersk-final','waybill_maersk','FINAL','BL / SWB',w.MAERSK_FINAL_CELLS,'Varian posisi Notify Party kanan.'),
        ('meratus-bl','waybill_meratus','Bill of Lading','Bill of Lading',w.MERATUS_BL_CELLS,'Layout native BL.'),
        ('meratus-swb','waybill_meratus','Waybill','Sea Waybill',w.MERATUS_SWB_CELLS,'Layout native SWB.'),
        ('meratus-visual','waybill_meratus','Visual PDF','BL / SWB',{},'Engine visual khusus; koordinat tidak disalin pada tahap foundation.'),
        ('msc-front','waybill_msc','Native front','BL / SWB',w.MSC_FRONT_CELLS,'Formulir utama native.'),
        ('msc-rider','waybill_msc','Native + Rider','BL / SWB',w.MSC_RIDER_CELLS,'Formulir utama dan rider.'),
        ('msc-type3','waybill_msc','Type3','BL / SWB',{n:[(0,a/612,b/792,c/612,d/792)] for n,(a,b,c,d) in msc_type3.items()},'Zona dasar decoder Type3; bukan seluruh aturan ekstraksi.'),
    ]
    result=[]
    for key, profile, name, kind, cells, notes in definitions:
        names=list(cells) if cells else w.profile_field_names(profile)
        result.append(dict(id=key,profile=profile,name=name,kind=kind,notes=notes,
            fields=[dict(name=n,regions=[list(r) for r in cells.get(n,[])]) for n in names], builtin=True))
    return result


def default_path():
    return Path.home()/'Documents'/'DocMatch'/'templates'/'catalog.json'


def empty_catalog():
    return {'schema_version':SCHEMA_VERSION,'drafts':[]}


def validate_catalog(data):
    if not isinstance(data,dict) or not {'schema_version','drafts'}<=set(data)<= {'schema_version','drafts','history','active_templates'} or type(data['schema_version']) is not int or data['schema_version']!=SCHEMA_VERSION:
        raise ValueError('Format atau versi katalog tidak didukung.')
    drafts=data['drafts']
    if not isinstance(drafts,list) or len(drafts)>500: raise ValueError('Daftar draft tidak valid.')
    ids=set()
    for d in drafts:
        if not isinstance(d,dict) or not {'id','profile','name','kind','notes','fields','builtin'}<=set(d) or not set(d)<={'id','profile','name','kind','notes','fields','builtin','annotation_layouts','comparison_rules','validation','shipping_line'} or d['builtin'] is not False:
            raise ValueError('Struktur draft tidak valid; template bawaan tidak boleh ditimpa.')
        ident=d['id']
        if not isinstance(ident,str) or not ident.startswith('draft-') or len(ident)>80 or ident in ids: raise ValueError('ID draft tidak valid atau duplikat.')
        ids.add(ident)
        if not isinstance(d['profile'],str) or d['kind'] not in KINDS: raise ValueError('Profil/jenis dokumen tidak dikenal.')
        custom=is_custom(d['profile'])
        if custom:
            name=d.get('shipping_line')
            if clean_name(name)!=name or profile_id(name)!=d['profile']:raise ValueError('Identitas shipping line custom tidak valid.')
        elif d['profile'] not in PROFILE_IDS or 'shipping_line' in d:raise ValueError('Profil shipping line tidak dikenal.')
        if not isinstance(d['name'],str) or not d['name'].strip() or len(d['name'])>120 or not isinstance(d['notes'],str) or len(d['notes'])>4000: raise ValueError('Nama atau catatan draft tidak valid.')
        if not isinstance(d['fields'],list) or len(d['fields'])>200: raise ValueError('Daftar field tidak valid.')
        names=set()
        for f in d['fields']:
            if not isinstance(f,dict) or set(f)!={'name','regions'} or not isinstance(f['name'],str) or not f['name'].strip() or len(f['name'])>150 or f['name'] in names: raise ValueError('Field tidak valid atau duplikat.')
            names.add(f['name'])
            if not isinstance(f['regions'],list) or len(f['regions'])>100: raise ValueError('Daftar region tidak valid.')
            for r in f['regions']:
                if not isinstance(r,list) or len(r)!=5 or type(r[0]) is not int or not 0<=r[0]<1000 or any(type(x) not in (float,int) or not 0<=x<=1 for x in r[1:]) or not (r[1]<r[3] and r[2]<r[4]): raise ValueError('Koordinat region tidak valid.')
        if custom and not names<=set(CUSTOM_FIELDS):raise ValueError('Parameter shipping line custom tidak didukung.')
        validate_layouts(d.get('annotation_layouts',{}),names)
        validate_rules(d.get('comparison_rules',{}),names)
        if 'validation' in d:
            from docmatch_app.templates.template_validation import fingerprint
            import re
            v=d['validation']
            if not isinstance(v,dict) or not {'fingerprint','sample_sha256','warnings'}<=set(v)<={'fingerprint','sample_sha256','warnings','layout','samples','references'} or any(not isinstance(v[k],str) or not re.fullmatch(r'[0-9a-f]{64}',v[k]) for k in ('fingerprint','sample_sha256')) or type(v['warnings']) is not int or v['warnings']<0 or v['fingerprint']!=fingerprint(d):
                raise ValueError('Bukti validasi tidak valid atau sudah kedaluwarsa.')
            if 'references' in v:
                refs=v['references']
                if 'samples' in v or not isinstance(refs,dict) or set(refs)!=names or any(not isinstance(x,str) or len(x)>20000 for x in refs.values()):
                    raise ValueError('Acuan validasi tidak valid.')
            if 'layout' in v:
                if custom:raise ValueError('Reuse layout custom belum didukung.')
                from docmatch_app.templates.template_reusability import validate_signature
                validate_signature(v['layout'],d['profile'])
            if 'samples' in v:
                from docmatch_app.templates.template_multi_validation import validate_multi_evidence
                validate_multi_evidence(v,d['profile'])
    if 'history' in data:
        from docmatch_app.templates.template_lifecycle import validate_history
        validate_history(data['history'])
    from docmatch_app.templates.template_activation import validate_active
    validate_active(data)
    return data


def read_catalog(path):
    path=Path(path)
    if not path.exists(): return empty_catalog()
    from docmatch_app.templates.template_lifecycle import read_json
    return validate_catalog(read_json(path))


def write_catalog(path,data):
    dest=Path(path); content=json.dumps(validate_catalog(data),ensure_ascii=False,indent=2,allow_nan=False)
    from docmatch_app.templates.template_lifecycle import MAX_BYTES
    if len(content.encode('utf-8'))>MAX_BYTES:raise ValueError('Katalog melebihi 32 MiB. Arsipkan riwayat terlebih dahulu.')
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=dest.parent,delete=False) as stream:
            temp=Path(stream.name);stream.write(content);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,dest)
    finally:
        if temp is not None and temp.exists():temp.unlink()
    return dest


def duplicate_template(template,name=None):
    d=copy.deepcopy(template);d.pop('validation',None);d.update(id='draft-'+uuid.uuid4().hex,builtin=False,name=(name or (template['name']+' — Salinan'))[:120])
    validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[d]})
    return d

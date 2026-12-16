"""Explicit validated sample or compatible-layout overrides; no global preset mutation."""
from __future__ import annotations
import copy
from docmatch_app.templates.template_catalog import validate_catalog, read_catalog, default_path
from docmatch_app.templates.template_validation import file_hash
from docmatch_app.templates.template_multi_validation import sample_hashes
from docmatch_app.core.extraction.visual_field_engine import validate_pdf, test_field, page_rect
from docmatch_app.templates.comparison_settings import default_rule
import pymupdf as fitz
from docmatch_app.carriers.custom.custom_shipping import is_custom


def eligible_templates(profile, path=None):
    data=read_catalog(path or default_path())
    from docmatch_app.templates.template_activation import is_active
    choices=[t for t in data['drafts'] if t['profile']==profile and 'validation' in t]
    return copy.deepcopy(sorted(choices,key=lambda t:not is_active(data,t)))


def compatible_templates(profile, pdf, selected, path=None):
    """Offer exact samples and opt-in compatible layouts; never unvalidated drafts."""
    from docmatch_app.core.comparison.waybill_rules import profile_field_names
    allowed=set(profile_field_names(profile));selected=set(selected) if is_custom(profile) else set(selected)&allowed
    if is_custom(profile) and not selected<=allowed:return []
    data=read_catalog(path or default_path())
    choices=[copy.deepcopy(t) for t in data['drafts'] if t['profile']==profile and 'validation' in t]
    if not choices or not selected:return []
    digest=file_hash(pdf);result=[]
    for t in choices:
        names={f['name'] for f in t['fields']}
        if not names or not names<=allowed or not names & selected:continue
        if is_custom(profile) and not selected<=names:continue
        if digest in sample_hashes(t['validation']):result.append(t);continue
        if 'layout' not in t['validation']:continue
        try:check_template(t,profile,pdf)
        except (ValueError,OSError,RuntimeError):continue
        result.append(t)
    if file_hash(pdf)!=digest:raise ValueError('PDF berubah selama pemilihan template.')
    from docmatch_app.templates.template_activation import is_active
    preferred=[t for t in result if is_active(data,t)]
    # Exact sample evidence outranks compatible-layout inference within the active pool.
    pool=preferred or result
    exact=[t for t in pool if digest in sample_hashes(t['validation'])]
    return exact or pool


def check_template(template, profile, pdf):
    # Runtime snapshot is never a catalog entry; only binds the current session.
    clean=copy.deepcopy(template);bound=clean.pop('_runtime_pdf_sha256',None)
    validate_catalog({'schema_version':1,'drafts':[clean]})
    if clean['profile']!=profile or not clean.get('validation'):
        raise ValueError('Template harus lulus validasi dan sesuai preset Dokumen B.')
    from docmatch_app.core.comparison.waybill_rules import profile_field_names
    if not clean['fields'] or not {f['name'] for f in clean['fields']}<=set(profile_field_names(profile)):
        raise ValueError('Template tidak memiliki field yang seluruhnya didukung preset produksi. Sesuaikan subset parameter.')
    digest=file_hash(pdf)
    if bound is not None and bound!=digest:raise ValueError('PDF B berubah sejak template dipilih. Bandingkan ulang.')
    if digest not in sample_hashes(clean['validation']):
        if is_custom(profile):raise ValueError('PDF custom belum lulus validasi sampel.')
        from docmatch_app.templates.template_reusability import verify_reuse
        verify_reuse(pdf,clean)
        if file_hash(pdf)!=digest:raise ValueError('PDF berubah selama pemeriksaan layout.')
    if 'samples' in clean['validation'] or digest!=clean['validation']['sample_sha256']:
        clean['_runtime_pdf_sha256']=digest
    return clean


def override_records(template, profile, pdf, selected):
    template=check_template(template,profile,pdf)
    digest=template.get('_runtime_pdf_sha256',template['validation']['sample_sha256'])
    if is_custom(profile) and (not selected or not set(selected)<={f['name'] for f in template['fields']}):
        raise ValueError('Seluruh parameter custom harus dipetakan dalam template.')
    from docmatch_app.core.extraction.extraction_cache import ExtractionCache
    records={};cache=ExtractionCache()
    with fitz.open(pdf) as doc:
        validate_pdf(doc)
        for f in template['fields']:
            name=f['name']
            if name not in selected:continue
            result=test_field(doc,profile,f['regions'],cache,regional_ocr=True,parameter=name)
            required=template.get('comparison_rules',{}).get(name,default_rule(name))['required']
            valid=bool(f['regions']) and bool(result['words']) and result['read'] and result['validation']['status']=='candidate'
            # An empty value has no physical anchor; never claim it is a match.
            records[name]=dict(text=result['text'],words=result['words'] if valid else [],valid=valid,extraction_status=result['aggregate_status'],extraction_validation=result['validation'],instances=result['instances'],source='Compatible layout region' if digest not in sample_hashes(template['validation']) else 'Validated template region',reason='' if valid else ('Value wajib perlu tinjauan ekstraksi' if required else 'Value opsional perlu tinjauan'))
            for region in f['regions']:
                if region[0]>=len(doc):raise ValueError('Halaman region tidak tersedia: '+name)
                p=doc[region[0]];r=page_rect(region,p.rect.width,p.rect.height)
                if r.width<2 or r.height<2:raise ValueError('Region terlalu kecil: '+name)
    if file_hash(pdf)!=digest:raise ValueError('PDF berubah selama ekstraksi.')
    return records


def active_pdf_digest(template):
    if not template:return None
    return template.get('_runtime_pdf_sha256',template['validation']['sample_sha256'])


def ensure_active_pdf(template,pdf):
    digest=active_pdf_digest(template)
    if digest is not None and file_hash(pdf)!=digest:
        raise ValueError('PDF B berubah sejak pemeriksaan. Pilih ulang dokumen dan bandingkan kembali.')
    return digest


def annotation_overrides(template):
    # Only use the draft planner if explicit layout settings have been saved.
    return copy.deepcopy(template.get('annotation_layouts') or None) if template else None


def protected_words(template, pdf, selected):
    if not template:return {}
    records=override_records(template,template['profile'],pdf,selected)
    by_page={}
    for rec in records.values():
        for w in rec['words']:by_page.setdefault(w['page'],[]).append(list(w['rect']))
    return by_page


def select_override_fields(template, names):
    """Explicit field subset; removed fields revert to the unchanged carrier preset."""
    from docmatch_app.core.comparison.waybill_rules import profile_field_names
    allowed=set(profile_field_names(template['profile']))
    names=list(dict.fromkeys(names))
    if not names or not set(names)<=allowed:raise ValueError('Pilih minimal satu parameter yang didukung preset produksi.')
    draft=copy.deepcopy(template);draft.pop('validation',None)
    existing={f['name']:f for f in draft['fields']}
    draft['fields']=[existing.get(n,{'name':n,'regions':[]}) for n in names]
    for key in ('annotation_layouts','comparison_rules'):
        if key in draft:draft[key]={n:v for n,v in draft[key].items() if n in names}
    validate_catalog({'schema_version':1,'drafts':[draft]})
    return draft

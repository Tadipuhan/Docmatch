"""Validated multi-layout activation; legacy profile-keyed entries remain readable."""
import copy
import hashlib
import json


def proof_digest(draft):
    return hashlib.sha256(json.dumps(draft['validation'],sort_keys=True,separators=(',',':')).encode()).hexdigest()


def valid_entry(draft, entry):
    return bool(draft and draft.get('validation') and entry == {'id':draft['id'], 'proof':proof_digest(draft)})


def validate_active(data):
    active=data.get('active_templates',{})
    if not isinstance(active,dict):raise ValueError('Daftar template aktif tidak valid.')
    seen=set()
    for key,entry in active.items():
        draft=next((d for d in data['drafts'] if isinstance(entry,dict) and d['id']==entry.get('id') and key in (d['profile'],d['id'])),None)
        if not valid_entry(draft,entry) or draft['id'] in seen:raise ValueError('Template aktif tidak valid atau bukti berubah.')
        seen.add(draft['id'])


def prune_active(data):
    if 'active_templates' not in data:return data
    data['active_templates']={key:entry for key,entry in data['active_templates'].items()
        if any(key in (d['profile'],d['id']) and valid_entry(d,entry) for d in data['drafts'])}
    return data


def overlaps(a,b):
    """Replace conflicting sample scopes or matching reusable signatures."""
    from docmatch_app.templates.template_multi_validation import sample_hashes
    from docmatch_app.templates.template_reusability import compare_signatures
    x,y=a['validation'],b['validation']
    if set(sample_hashes(x)) & set(sample_hashes(y)):return True
    if 'layout' in x and 'layout' in y:
        try:compare_signatures(x['layout'],y['layout'])
        except ValueError:return False
        return True
    return False


def set_active(data, template_id, enabled=True):
    from docmatch_app.templates.template_catalog import validate_catalog
    validate_catalog(data)
    result=copy.deepcopy(data)
    draft=next((d for d in result['drafts'] if d['id']==template_id),None)
    if draft is None:raise ValueError('Pilih draft lokal.')
    active=result.setdefault('active_templates',{})
    if enabled:
        if not draft.get('validation') or not draft['fields'] or any(not f['regions'] for f in draft['fields']):
            raise ValueError('Template harus lulus validasi dan memiliki region lengkap.')
        from docmatch_app.core.comparison.waybill_rules import profile_field_names
        if not {f['name'] for f in draft['fields']} <= set(profile_field_names(draft['profile'])):
            raise ValueError('Parameter tidak didukung pemeriksaan.')
        for key,entry in list(active.items()):
            other=next(d for d in result['drafts'] if d['id']==entry['id'])
            if other['id']==template_id or (other['profile']==draft['profile'] and overlaps(draft,other)):
                del active[key]
        active[template_id]={'id':template_id,'proof':proof_digest(draft)}
    else:
        for key,entry in list(active.items()):
            if entry['id']==template_id:del active[key]
    return validate_catalog(result)


def is_active(data,draft):
    return bool(draft and any(valid_entry(draft,e) for e in data.get('active_templates',{}).values()))


def activation_blockers(draft):
    if not draft:return ['Pilih template.']
    if draft.get('builtin'):return ['Duplikasi template bawaan terlebih dahulu.']
    reasons=[]
    if not draft.get('validation'):reasons.append('Simpan bukti validasi lengkap terlebih dahulu.')
    missing=[f['name'] for f in draft['fields'] if not f['regions']]
    if not draft['fields']:reasons.append('Template tidak memiliki parameter.')
    if missing:reasons.append('Region belum lengkap: '+', '.join(missing))
    from docmatch_app.core.comparison.waybill_rules import profile_field_names
    unsupported={f['name'] for f in draft['fields']}-set(profile_field_names(draft['profile']))
    if unsupported:reasons.append('Parameter tidak didukung: '+', '.join(sorted(unsupported)))
    return reasons

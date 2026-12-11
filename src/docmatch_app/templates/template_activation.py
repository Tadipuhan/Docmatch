"""Local activation of a validated revision; never bypass PDF compatibility."""
import copy
import hashlib
import json

def proof_digest(draft):
    return hashlib.sha256(json.dumps(draft['validation'],sort_keys=True,separators=(',',':')).encode()).hexdigest()

def valid_entry(draft, entry):
    return bool(draft and draft.get('validation') and entry == {
        'id':draft['id'], 'proof':proof_digest(draft)})

def validate_active(data):
    active=data.get('active_templates',{})
    if not isinstance(active,dict):raise ValueError('Daftar template aktif tidak valid.')
    for profile,entry in active.items():
        draft=next((d for d in data['drafts'] if d['profile']==profile and isinstance(entry,dict) and d['id']==entry.get('id')),None)
        if not valid_entry(draft,entry):raise ValueError('Template aktif tidak valid atau bukti berubah.')

def prune_active(data):
    if 'active_templates' not in data:return data
    active=data['active_templates']
    data['active_templates']={profile:entry for profile,entry in active.items()
        if any(d['profile']==profile and valid_entry(d,entry) for d in data['drafts'])}
    return data

def set_active(data, template_id, enabled=True):
    from docmatch_app.templates.template_catalog import validate_catalog
    validate_catalog(data)
    result=copy.deepcopy(data)
    draft=next((d for d in result['drafts'] if d['id']==template_id),None)
    if draft is None:raise ValueError('Pilih draft lokal.')
    active=result.setdefault('active_templates',{})
    profile=draft['profile']
    if enabled:
        if not draft.get('validation') or not draft['fields'] or any(not f['regions'] for f in draft['fields']):
            raise ValueError('Template harus lulus validasi dan memiliki region lengkap.')
        from docmatch_app.core.comparison.waybill_rules import profile_field_names
        if not {f['name'] for f in draft['fields']} <= set(profile_field_names(profile)):
            raise ValueError('Parameter tidak didukung pemeriksaan.')
        active[profile]={'id':template_id,'proof':proof_digest(draft)}
    elif active.get(profile,{}).get('id')==template_id:
        active.pop(profile)
    return validate_catalog(result)

def is_active(data,draft):
    return bool(draft and valid_entry(draft,data.get('active_templates',{}).get(draft['profile'])))

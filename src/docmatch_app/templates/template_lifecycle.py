"""Local template lifecycle. Catalog and revision history are committed together.
No production extraction imports this module. Imported/restored drafts require revalidation.
"""
from __future__ import annotations
import copy
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from docmatch_app.templates.template_catalog import (SCHEMA_VERSION, PROFILE_IDS, default_catalog,
                              validate_catalog, read_catalog, write_catalog, duplicate_template)

MAX_BYTES = 32 * 1024 * 1024
MAX_HISTORY = 1000
ACTIONS = {'baseline','create','duplicate','import','edit','validate','delete','restore_revision','restore_backup','publish','deactivate'}
FORMAT_VERSION = 1


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _clean(draft):
    result = copy.deepcopy(draft)
    result.pop('validation', None)
    return result


def validate_history(history):
    if not isinstance(history,list) or len(history)>MAX_HISTORY:
        raise ValueError('Riwayat tidak valid atau melebihi 1000 entri.')
    ids=set()
    for event in history:
        if not isinstance(event,dict) or set(event)!={'event_id','timestamp','action','snapshot'}:
            raise ValueError('Struktur riwayat tidak valid.')
        key=event['event_id']
        if not isinstance(key,str) or not re.fullmatch(r'[0-9a-f]{32}',key) or key in ids:
            raise ValueError('ID riwayat tidak valid/duplikat.')
        ids.add(key)
        if not isinstance(event['action'],str) or event['action'] not in ACTIONS:
            raise ValueError('Aksi riwayat tidak valid.')
        try:
            stamp=event['timestamp']; parsed=datetime.fromisoformat(stamp)
            if len(stamp)>40 or parsed.tzinfo is None:raise ValueError()
        except (TypeError,ValueError):raise ValueError('Tanggal riwayat tidak valid.') from None
        if not isinstance(event['snapshot'],dict) or 'validation' in event['snapshot']:
            raise ValueError('Snapshot riwayat tidak boleh membawa bukti kelulusan.')
        validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[event['snapshot']]})
    return history


def _event(draft, action):
    return {'event_id':uuid.uuid4().hex,'timestamp':_now(),'action':action,'snapshot':_clean(draft)}


def new_template(profile, name, kind, notes='', shipping_line=None):
    from docmatch_app.carriers.custom.custom_shipping import is_custom, clean_name, profile_id, INITIAL_FIELDS
    if is_custom(profile):
        shipping_line=clean_name(shipping_line)
        if profile_id(shipping_line)!=profile:raise ValueError('Identitas shipping line custom tidak cocok.')
        names=list(INITIAL_FIELDS)
    else:
        if profile not in PROFILE_IDS or shipping_line is not None:raise ValueError('Shipping line tidak dikenal.')
        names=list(dict.fromkeys(f['name'] for t in default_catalog() if t['profile']==profile for f in t['fields']))
    d={'id':'draft-'+uuid.uuid4().hex,'profile':profile,'name':name,'kind':kind,'notes':notes,
       'fields':[{'name':n,'regions':[]} for n in names],'builtin':False}
    if is_custom(profile):d['shipping_line']=shipping_line
    validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[d]})
    return d


def remove_custom_carrier(data, profile):
    """Prepare a group deletion; caller commits once to retain each variant's history."""
    from docmatch_app.carriers.custom.custom_shipping import is_custom
    validate_catalog(data)
    if not is_custom(profile):raise ValueError('Shipping Line bawaan tidak dapat dihapus.')
    result=copy.deepcopy(data)
    result['drafts']=[d for d in result['drafts'] if d['profile']!=profile]
    if len(result['drafts'])==len(data['drafts']):raise ValueError('Shipping Line custom tidak ditemukan.')
    from docmatch_app.templates.template_activation import prune_active
    return validate_catalog(prune_active(result))


def read_json(path):
    with Path(path).open('rb') as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('File melebihi batas 32 MiB.')
    def pairs(items):
        obj={}
        for k,v in items:
            if k in obj:raise ValueError('Key JSON duplikat: '+k)
            obj[k]=v
        return obj
    def constant(value):raise ValueError('Konstanta JSON tidak valid: '+value)
    return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=pairs,parse_constant=constant)


def _atomic_json(path, data):
    dest=Path(path); raw=json.dumps(data,ensure_ascii=False,indent=None if data.get('format')=='docmatch-template-backup' else 2,allow_nan=False).encode('utf-8')
    if len(raw)>MAX_BYTES:raise ValueError('File melebihi batas 32 MiB. Ekspor backup atau arsipkan riwayat.')
    dest.parent.mkdir(parents=True,exist_ok=True); temp=None
    try:
        with tempfile.NamedTemporaryFile('wb',dir=dest.parent,delete=False) as f:
            temp=Path(f.name); f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(temp,dest)
    finally:
        if temp is not None and temp.exists():temp.unlink()
    return dest


def _distinct(path, catalog_path):
    if Path(path).resolve()==Path(catalog_path).resolve():
        raise ValueError('Pilih file terpisah dari katalog aktif.')
    if Path(path).exists() and Path(catalog_path).exists() and os.path.samefile(path,catalog_path):
        raise ValueError('File tidak boleh merujuk ke katalog aktif.')


def export_template(path, template, catalog_path):
    _distinct(path,catalog_path)
    # Builtins can be exported, but payload is always a transferable draft.
    d=duplicate_template(template,template['name']) if template['builtin'] else _clean(template)
    validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[d]})
    return _atomic_json(path,{'format':'docmatch-template','version':FORMAT_VERSION,'template':d})


def _envelope(data, name, payload):
    if not isinstance(data,dict) or set(data)!={'format','version',payload} or data['format']!=name or type(data['version']) is not int or data['version']!=FORMAT_VERSION:
        raise ValueError('Format atau versi file tidak didukung.')
    return data[payload]


def import_template(path):
    d=_envelope(read_json(path),'docmatch-template','template')
    validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[d]})
    # New id even when importing the same file multiple times; never overwrite.
    return duplicate_template(d,d['name'])


def export_backup(path, data, catalog_path):
    _distinct(path,catalog_path)
    validate_catalog(data)
    return _atomic_json(path,{'format':'docmatch-template-backup','version':FORMAT_VERSION,'catalog':data})


def read_backup(path):
    data=_envelope(read_json(path),'docmatch-template-backup','catalog')
    return validate_catalog(data)


def _merge_history(first, second):
    events={}
    for event in first+second:
        key=event['event_id']
        if key in events and events[key]!=event:raise ValueError('Konflik ID riwayat backup.')
        events[key]=event
    return list(events.values())


def prepare_commit(old, new, action='edit'):
    if action not in ACTIONS:raise ValueError('Aksi tidak dikenal.')
    validate_catalog(old); result=copy.deepcopy(new)
    # Discard stale proofs rather than silently retaining them.
    from docmatch_app.templates.template_validation import fingerprint
    for d in result['drafts']:
        if d.get('validation') and d['validation']['fingerprint']!=fingerprint(d):d.pop('validation')
    from docmatch_app.templates.template_activation import prune_active
    prune_active(result)
    validate_catalog(result)
    history=_merge_history(old.get('history',[]),result.get('history',[]))
    before={d['id']:d for d in old['drafts']}; after={d['id']:d for d in result['drafts']}
    existing={e['snapshot']['id'] for e in history}
    # Lazy migration: older drafts get a baseline before their first recorded change.
    for key,d in before.items():
        if key not in existing:history.append(_event(d,'baseline'))
    for key,d in after.items():
        if key not in before or d!=before[key]:
            history.append(_event(d,action))
    for key,d in before.items():
        if key not in after:history.append(_event(d,'delete' if action!='restore_backup' else action))
    if action in ('publish','deactivate'):
        previous={e['id']:e for e in old.get('active_templates',{}).values()}
        current={e['id']:e for e in result.get('active_templates',{}).values()}
        for profile in previous.keys() | current.keys():
            if previous.get(profile)==current.get(profile):continue
            if profile in previous and previous[profile]['id'] in before:
                history.append(_event(before[previous[profile]['id']],'deactivate'))
            if profile in current:
                history.append(_event(after[current[profile]['id']],'publish'))
    if len(history)>MAX_HISTORY:
        raise ValueError('Riwayat mencapai batas 1000 entri. Buat backup lalu gunakan Arsipkan Riwayat.')
    result['history']=history
    return validate_catalog(result)


def commit_catalog(path, old, new, action='edit'):
    # Protect against stale workspace snapshots (not a cross-process locking guarantee).
    if read_catalog(path)!=old:raise ValueError('Katalog berubah di luar jendela ini. Buka ulang Template Manager.')
    result=prepare_commit(old,new,action)
    write_catalog(path,result)
    return result


def restore_revision(data,event_id):
    validate_catalog(data)
    event=next((e for e in data.get('history',[]) if e['event_id']==event_id),None)
    if event is None:raise ValueError('Revisi tidak ditemukan.')
    draft=_clean(event['snapshot']); result=copy.deepcopy(data)
    result['drafts']=[d for d in result['drafts'] if d['id']!=draft['id']]+[draft]
    from docmatch_app.templates.template_activation import prune_active
    return validate_catalog(prune_active(result)),draft['id']


def safety_backup(path,data,reason):
    target=Path(path).parent/'backups'/f'{reason}-{uuid.uuid4().hex}.json'
    return export_backup(target,data,path)


def restore_backup(path, old, backup_path):
    _distinct(backup_path,path)
    incoming=copy.deepcopy(read_backup(backup_path))
    # Entire draft set replaced; keep both histories and invalidate validation proofs.
    incoming['drafts']=[_clean(d) for d in incoming['drafts']]
    incoming.pop('active_templates',None)
    result=prepare_commit(old,incoming,'restore_backup')
    if read_catalog(path)!=old:raise ValueError('Katalog berubah. Buka ulang Template Manager.')
    saved=safety_backup(path,old,'before-restore')
    write_catalog(path,result)
    return result,saved


def archive_history(path, old):
    if read_catalog(path)!=old:raise ValueError('Katalog berubah. Buka ulang Template Manager.')
    saved=safety_backup(path,old,'history-archive')
    result=copy.deepcopy(old);result['history']=[_event(d,'baseline') for d in result['drafts']]
    write_catalog(path,result)
    return result,saved


def recover_corrupt_catalog(path, backup_path):
    """Explicit recovery only; preserve unreadable catalog bytes before replacement."""
    import shutil
    dest=Path(path);_distinct(backup_path,dest)
    incoming=copy.deepcopy(read_backup(backup_path))
    incoming['drafts']=[_clean(d) for d in incoming['drafts']]
    incoming.pop('active_templates',None)
    # Backup itself already holds the historical revisions. Keep those as-is.
    validate_catalog(incoming)
    if not dest.is_file():raise ValueError('Katalog rusak tidak ditemukan.')
    try:read_catalog(dest)
    except (ValueError,UnicodeError,RecursionError,TypeError):pass
    else:raise ValueError('Katalog masih valid; gunakan Restore Backup biasa.')
    saved=dest.parent/'backups'/f'corrupt-catalog-{uuid.uuid4().hex}.json.raw'
    saved.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('rb') as src,saved.open('xb') as out:
        shutil.copyfileobj(src,out);out.flush();os.fsync(out.fileno())
    write_catalog(dest,incoming)
    return incoming,saved

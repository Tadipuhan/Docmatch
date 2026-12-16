"""Scoped local draft publication. Production activation remains behind legacy full proof."""
import copy
from docmatch_app.templates import template_catalog as catalog, template_lifecycle as lifecycle
from docmatch_app.templates.template_activation import prune_active
from .independent_validation import validate, fingerprint, SCOPES


def save_evidence(path, template, scope, samples=()):
    report = validate(template, scope, samples)
    target = path.parent / 'studio_evidence' / (report['fingerprint'] + '-' + scope + '.json')
    lifecycle._atomic_json(target, report)
    return report


def prepare(old, baseline, draft, scope):
    if scope not in SCOPES or not draft: raise ValueError('Pilih draft dan scope.')
    candidate = copy.deepcopy(draft)
    candidate.pop('validation', None)
    if candidate.get('builtin'): raise ValueError('Duplikasi template bawaan terlebih dahulu.')
    existing = next((d for d in old['drafts'] if d['id']==candidate['id']), None)
    if scope != 'Layout':
        if existing is None or baseline != existing: raise ValueError('Simpan layout baru terlebih dahulu atau buka ulang draft.')
        candidate = copy.deepcopy(existing); candidate.pop('validation', None)
        key = 'fields' if scope == 'Extraction' else 'annotation_layouts'
        if key in draft: candidate[key] = copy.deepcopy(draft[key])
        else: candidate.pop(key, None)
    elif existing is not None and baseline != existing:
        raise ValueError('Draft berubah; buka ulang Studio.')
    if existing is not None and {k:v for k,v in existing.items() if k!='validation'} == candidate:
        raise ValueError('Tidak ada perubahan dalam scope ini.')
    result = copy.deepcopy(old)
    result['drafts'] = [d for d in result['drafts'] if d['id'] != candidate['id']] + [candidate]
    catalog.validate_catalog(prune_active(result))
    return result, candidate


def publish(path, old, baseline, draft, scope):
    path = __import__('pathlib').Path(path)
    result, candidate = prepare(old, baseline, draft, scope)
    target = path.parent / 'studio_evidence' / (fingerprint(candidate, scope)+'-'+scope+'.json')
    report = lifecycle.read_json(target) if target.exists() else {}
    if report.get('scope') != scope or report.get('fingerprint') != fingerprint(candidate,scope) or report.get('status') != 'PASS':
        raise ValueError('Bukti PASS untuk konfigurasi yang akan disimpan belum tersedia. Annotation masih memerlukan validasi manual melalui Template Manager.')
    if catalog.read_catalog(path) != old: raise ValueError('Katalog berubah; buka ulang.')
    backup = lifecycle.safety_backup(path, old, 'studio-publish')
    return lifecycle.commit_catalog(path, old, result, 'edit'), candidate, backup

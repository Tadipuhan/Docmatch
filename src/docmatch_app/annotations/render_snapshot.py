"""Shared selection and geometry snapshot for preview and inline export."""
from copy import deepcopy
from docmatch_app.annotations.matched_values import all_match_checks_for_export

def capture(host, *, include_unchecked=False):
    groups = deepcopy(host.grouped_correction_notes(include_unchecked=include_unchecked))
    for group in groups:
        group['manual_note'] = (group.get('key') in host.note_overrides or
                                any(n in host.note_overrides for n in group['numbers']))
    checks = all_match_checks_for_export(host)
    selected_ids = {n for group in groups for n in group['numbers']}
    return dict(groups=groups, marks=deepcopy([m for m in host.exam_marks if m.get('id') in selected_ids]),
                match_checks=[c for c in checks if c.get('kind')=='Sama'],
                manual_checks=[c for c in checks if c.get('kind')!='Sama'],
                manual_ops=deepcopy(host.inline_manual_ops),
                manual_layouts=deepcopy(host.inline_manual_layouts),
                annotation_settings=deepcopy(host.active_annotation_settings()),
                protected_regions=deepcopy(getattr(host,'_template_protected',{})))

def json_geometry(value):
    import pymupdf as fitz
    if isinstance(value, (fitz.Rect, fitz.Point, fitz.Quad)):
        return [json_geometry(v) for v in value]
    if isinstance(value, dict):
        return {k: json_geometry(v) for k,v in value.items()}
    if isinstance(value, (list,tuple)):
        return [json_geometry(v) for v in value]
    return value


def fingerprint(snapshot):
    """Canonical render-state identity, independent of dict insertion order."""
    import hashlib
    import json
    def normalize(value):
        if isinstance(value, dict):
            return {str(k): normalize(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [normalize(v) for v in value]
        return value
    payload = json.dumps(normalize(json_geometry(snapshot)), sort_keys=True,
                         ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def protect_destination(target, *sources):
    """Reject overwriting either source, including symlink/hardlink aliases."""
    from pathlib import Path
    import os
    target = Path(target)
    for source in sources:
        if not source:
            continue
        source = Path(source)
        if target.resolve() == source.resolve() or (
                target.exists() and source.exists() and os.path.samefile(target, source)):
            raise ValueError('Tujuan ekspor tidak boleh menimpa dokumen sumber.')

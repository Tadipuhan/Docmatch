"""Read-only scoped draft checks. Never grants production activation."""
import copy
import hashlib
import json
import tempfile
from pathlib import Path
import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import test_field, validate_pdf
from docmatch_app.templates.annotation_settings import default_settings, validate_layouts
from docmatch_app.templates.template_catalog import validate_catalog, SCHEMA_VERSION

SCOPES = ('Extraction', 'Annotation', 'Layout')

def fingerprint(template, scope):
    t = copy.deepcopy(template or {})
    t.pop('validation', None)
    if scope == 'Extraction':
        t.pop('annotation_layouts', None)
        t.pop('comparison_rules', None)
    return hashlib.sha256(json.dumps(t, sort_keys=True, allow_nan=False).encode()).hexdigest()

def validate(template, scope, samples=()):
    if scope not in SCOPES: raise ValueError('Scope tidak dikenal')
    t = copy.deepcopy(template or {})
    rows = []
    def add(status, detail, **extra): rows.append(dict(status=status, detail=detail, **extra))
    fields = t.get('fields', [])
    if not fields: add('FAIL', 'Draft belum memiliki parameter')
    if scope == 'Layout':
        candidate = copy.deepcopy(t); candidate.pop('validation', None)
        # Built-in templates are checked as prospective copies only.
        if candidate.get('builtin') is True: candidate.update(builtin=False,id='draft-validation-copy')
        try:
            validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[candidate]})
            add('PASS','Schema katalog lama kompatibel; bukan bukti kompatibilitas comparison engine')
        except (ValueError, TypeError, KeyError) as exc: add('BLOCKED',str(exc))
        for f in fields:
            if not f.get('regions'): add('FAIL','Region belum tersedia',field=f['name'])
    else:
        if not samples: add('BLOCKED','Pilih minimal satu PDF')
        if len(samples)>10: raise ValueError('Maksimal 10 sampel')
        if scope == 'Annotation':
            try: validate_layouts(t.get('annotation_layouts',{}),[f['name'] for f in fields])
            except (ValueError, TypeError, KeyError) as exc: add('FAIL',str(exc))
        seen=set()
        for path, expected in samples:
            try:
                data=Path(path).read_bytes(); digest=hashlib.sha256(data).hexdigest()
                if digest in seen:
                    add('BLOCKED','Sampel duplikat',sample=digest); continue
                seen.add(digest)
                with tempfile.TemporaryDirectory() as tmp:
                    source=Path(tmp)/'source.pdf'; source.write_bytes(data)
                    with fitz.open(source) as doc:
                        validate_pdf(doc)
                        for f in fields:
                            name=f['name']; meta=dict(sample=digest,field=name)
                            try:
                                if scope=='Extraction':
                                    result=test_field(doc,t['profile'],f['regions'],parameter=name)
                                    if not result['read'] or result['validation']['status']!='candidate': add('FAIL','Pembacaan belum terverifikasi',**meta)
                                    elif name not in expected or not str(expected[name]).strip(): add('BLOCKED','Nilai acuan wajib diisi',**meta)
                                    elif ' '.join(result['text'].split())!=' '.join(str(expected[name]).split()): add('FAIL','Nilai berbeda',actual=result['text'],**meta)
                                    else: add('PASS','Nilai cocok',**meta)
                                else:
                                    from docmatch_app.services.annotation_preview import render_preview
                                    cfg={**default_settings(name),**t.get('annotation_layouts',{}).get(name,{})}
                                    r=render_preview(source,t,t.get('annotation_layouts',{}),name,False,'',Path(tmp)/'preview.pdf',use_regions=True,annotation_mode=cfg.get('annotation_mode','single'))
                                    ok=r['boxes']>0 and not r['overflow'] and not r['skipped']
                                    add('BLOCKED' if ok else 'FAIL','Render berhasil; pemeriksaan visual manual wajib' if ok else 'Render tidak lengkap',**meta)
                            except Exception as exc: add('FAIL',str(exc),**meta)
            except Exception as exc: add('FAIL',str(exc))
    status='FAIL' if any(r['status']=='FAIL' for r in rows) else 'BLOCKED' if not rows or any(r['status']=='BLOCKED' for r in rows) else 'PASS'
    return dict(scope=scope,status=status,fingerprint=fingerprint(t,scope),rows=rows,production_allowed=False)

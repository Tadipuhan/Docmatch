"""Multi-sample evidence. Exact sample hashes are independent of optional native reuse.
No PDF paths, extracted values, or human ground truth are persisted in the catalog.
"""
from __future__ import annotations
import copy
import re
from docmatch_app.templates.template_validation import fingerprint, file_hash, passed_record

MIN_SAMPLES=2
MAX_SAMPLES=10


def sample_hashes(record):
    return {s['sha256'] for s in record['samples']} if 'samples' in record else {record['sample_sha256']}


def validate_multi_evidence(record, profile):
    from docmatch_app.templates.template_reusability import validate_signature, compare_signatures
    samples=record['samples']
    if not isinstance(samples,list) or not MIN_SAMPLES<=len(samples)<=MAX_SAMPLES:
        raise ValueError('Bukti multi-sampel harus berisi 2–10 PDF berbeda.')
    reuse='layout' in record
    keys={'sha256','warnings'} | ({'layout'} if reuse else set())
    seen=set()
    for s in samples:
        if (not isinstance(s,dict) or set(s)!=keys or not isinstance(s['sha256'],str)
                or not re.fullmatch(r'[0-9a-f]{64}',s['sha256']) or s['sha256'] in seen
                or type(s['warnings']) is not int or s['warnings']<0):
            raise ValueError('Bukti sampel tidak valid atau duplikat.')
        seen.add(s['sha256'])
        if reuse:validate_signature(s['layout'],profile)
    if samples[0]['sha256']!=record['sample_sha256'] or sum(s['warnings'] for s in samples)!=record['warnings']:
        raise ValueError('Ringkasan bukti multi-sampel tidak konsisten.')
    if reuse:
        if record['layout']!=samples[0]['layout']:raise ValueError('Sidik layout utama tidak konsisten.')
        # Require pairwise compatibility, not just distance from the first sample.
        for i,s in enumerate(samples):
            for other in samples[:i]:compare_signatures(s['layout'],other['layout'])


def passed_multi_record(entries, template, *, reuse=False):
    """Entries: path, report, acknowledged. All must pass independently.
    Call only with reports from the current validation session, not imported JSON.
    No partial success is committed; rehash all sources before returning.
    """
    if not MIN_SAMPLES<=len(entries)<=MAX_SAMPLES:raise ValueError('Pilih 2–10 PDF berbeda.')
    from docmatch_app.templates.template_reusability import build_signature
    from docmatch_app.templates.template_detection import detect_pdf
    from docmatch_app.templates.template_catalog import validate_catalog, SCHEMA_VERSION
    from docmatch_app.carriers.custom.custom_shipping import is_custom
    if reuse and is_custom(template['profile']):raise ValueError('Reuse layout custom belum didukung. Gunakan validasi per sampel.')
    expected_fields={f['name'] for f in template['fields']}
    samples=[];seen=set()
    for i,entry in enumerate(entries,1):
        path,report,ack=entry['path'],entry.get('report'),entry.get('acknowledged')
        try:
            if not report or ack is not True:raise ValueError('Validasi dan tinjauan preview belum selesai.')
            if (report['template_id']!=template['id'] or report['fingerprint']!=fingerprint(template)
                    or len(report['rows'])!=len(expected_fields) or {r['field'] for r in report['rows']}!=expected_fields
                    or any(r['status'] not in ('pass','optional_empty') or r['expected'] is None for r in report['rows'])
                    or report['errors'] or report['reviews'] or not report['preview']):
                raise ValueError('Laporan tidak lengkap, gagal, atau konfigurasi berubah.')
            proof=passed_record(report,template,True)
            digest=file_hash(path)
            if digest!=proof['sample_sha256']:raise ValueError('PDF berubah; ulangi validasi.')
            if digest in seen:raise ValueError('Isi PDF duplikat, meskipun nama berbeda.')
            seen.add(digest)
            detection=detect_pdf(path,allow_visual=False)
            if detection.recognized and detection.profile!=template['profile']:
                raise ValueError('Profil PDF berbeda dari profil template.')
            if detection.status=='ambiguous':raise ValueError('Profil PDF ambigu; tinjau identitas dokumen.')
            sample={'sha256':digest,'warnings':proof['warnings']}
            if reuse:sample['layout']=build_signature(path,template)
            samples.append(sample)
        except (ValueError,OSError,RuntimeError,KeyError,TypeError) as exc:
            raise ValueError(f'Sampel {i}: {exc}') from exc
    record=dict(fingerprint=fingerprint(template),sample_sha256=samples[0]['sha256'],warnings=sum(s['warnings'] for s in samples),samples=samples)
    if reuse:record['layout']=copy.deepcopy(samples[0]['layout'])
    draft=copy.deepcopy(template);draft['validation']=record
    validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[draft]})
    for i,(entry,s) in enumerate(zip(entries,samples),1):
        if file_hash(entry['path'])!=s['sha256']:raise ValueError(f'Sampel {i}: PDF berubah saat finalisasi.')
    return record

"""Reuse independently reviewed references only for identical sample and unchanged dependencies."""
from .template_validation import fingerprint, file_hash

def reusable_references(previous, candidate, source):
    proof=previous.get('validation', {})
    if not proof or proof.get('fingerprint') != fingerprint(previous) or 'samples' in proof:
        raise ValueError('Bukti tunggal yang masih sah diperlukan.')
    def dependencies(d):
        return {k:v for k,v in d.items() if k not in ('validation','annotation_layouts')}
    if dependencies(previous)!=dependencies(candidate):
        raise ValueError('Konfigurasi selain anotasi berubah.')
    refs=proof.get('references')
    if not isinstance(refs,dict) or set(refs)!={f['name'] for f in candidate['fields']} or any(not isinstance(v,str) or len(v)>20000 for v in refs.values()):
        raise ValueError('Bukti lama belum menyimpan acuan; lakukan validasi lengkap sekali.')
    if not source or file_hash(source)!=proof['sample_sha256']:
        raise ValueError('Gunakan PDF sampel asli yang telah lulus.')
    return dict(refs)

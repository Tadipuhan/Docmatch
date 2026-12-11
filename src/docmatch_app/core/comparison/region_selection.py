"""Region selection scoped to a single validated template revision."""
from difflib import SequenceMatcher


def normalize_selection(template, selected, choices):
    if choices is None:
        return set(selected), {}
    available = {f['name']: set(range(1, len(f['regions'])+1)) for f in template['fields']}
    partial = {}
    selected = set(selected)
    for name, ids in choices.items():
        ids = set(ids)
        if name not in selected or name not in available or not ids <= available[name]:
            raise ValueError('Pilihan region tidak sesuai template aktif.')
        if not ids:
            selected.remove(name)
        elif ids != available[name]:
            partial[name] = ids
    return selected, partial


def restrict_records(reference, examined, ids):
    """Fail closed on ambiguous alignment; never leak excluded regions."""
    if not reference.get('valid', True) or not examined.get('valid', True):
        return None
    a,b = reference['words'], examined['words']
    left,right = [w['word'] for w in a], [w['word'] for w in b]
    if (len(a)!=len(b) or left!=reference['text'].split() or right!=examined['text'].split()
        or len(set(left))!=len(left) or len(set(right))!=len(right)
        or any('region_id' not in w for w in b) or not ids <= {w['region_id'] for w in b}):
        return None
    if any(op not in ('equal','replace') or i!=k or j!=l for op,i,j,k,l in SequenceMatcher(None,left,right,autojunk=False).get_opcodes()):
        return None
    if any(x!=y and (x in right or y in left) for x,y in zip(left,right)):
        return None
    # Each chosen region must have an unchanged token anchoring its alignment.
    if any(not any(y['region_id']==r and x['word']==y['word'] for x,y in zip(a,b)) for r in ids):
        return None
    pairs=[(x,y) for x,y in zip(a,b) if y['region_id'] in ids]
    return tuple(dict(record, words=words, text=' '.join(w['word'] for w in words))
                 for record,words in ((reference,[x for x,y in pairs]),(examined,[y for x,y in pairs])))

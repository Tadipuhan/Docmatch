"""Stable finding selection across Stage 2 rebuilds."""
def finding_key(d):
    return (d.field, d.kind, d.reference_index, d.examined_index, d.reference_text, d.examined_text, d.detail)

def selection_by_key(diffs):
    result = {}
    for d in diffs:
        key = finding_key(d)
        result[key] = result.get(key, True) and bool(d.apply)
    return result


def remap_notes(old, new, notes, changed_fields):
    """Keep only unambiguous unchanged notes; never attach stale IDs to other fields."""
    from collections import Counter
    old_keys = [finding_key(d) for d in old]
    new_keys = [finding_key(d) for d in new]
    counts_old, counts_new = Counter(old_keys), Counter(new_keys)
    result = {}
    for key, value in notes.items():
        if isinstance(key, int) and 1 <= key <= len(old):
            identity = old_keys[key-1]
            if old[key-1].field not in changed_fields and counts_old[identity] == counts_new[identity] == 1:
                result[new_keys.index(identity)+1] = value
        elif isinstance(key, str) and key.startswith('group:'):
            field = key.split(':', 3)[2] if len(key.split(':', 3)) >= 3 else ''
            if field.casefold() not in {f.casefold() for f in changed_fields}:
                result[key] = value
    return result

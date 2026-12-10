"""Draft-only annotation planning from verified region words."""
from collections import defaultdict
from docmatch_app.core.extraction.visual_field_engine import line_text

MODES = ('single', 'grouped', 'individual')


def plan_instances(record, mode):
    if mode not in MODES:
        raise ValueError('Mode anotasi tidak dikenal.')
    if not record.get('valid'):
        return []
    if mode == 'single':
        return [dict(record, child_ids=[])]
    # Use the verified, deduplicated aggregate, never OCR candidate instances.
    by_region = defaultdict(list)
    for word in record['words']:
        by_region[(word['page'], word['region_id'])].append(word)
    parts = [dict(page=p, child_ids=[i], words=words, text=line_text(words), valid=True)
             for (p,i), words in sorted(by_region.items(), key=lambda item: item[0][1])]
    if mode == 'individual':
        return parts
    pages = {}
    for part in parts:
        p = pages.setdefault(part['page'], dict(page=part['page'], child_ids=[], words=[], text='', valid=True))
        p['child_ids'].extend(part['child_ids']); p['words'].extend(part['words'])
        p['text'] += ('\n' if p['text'] else '') + f"Region {part['child_ids'][0]}: {part['text']}"
    return list(pages.values())

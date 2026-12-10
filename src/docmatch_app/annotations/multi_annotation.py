"""Draft-only annotation planning from verified region words."""
from collections import defaultdict
import pymupdf as fitz


def spatial_blocks(words):
    """Separate distant text blocks inside a broad cargo region; retain nearby lines."""
    blocks = []
    for word in sorted(words, key=lambda w: (w["rect"][1], w["rect"][0])):
        r = fitz.Rect(word["rect"])
        matches = []
        for i, (box, items) in enumerate(blocks):
            gap = max(0, r.y0-box.y1, box.y0-r.y1)
            xgap = max(0, r.x0-box.x1, box.x0-r.x1)
            if gap <= max(12, 1.5*r.height) and xgap <= max(18, 2*r.height):
                matches.append(i)
        items = [word]
        for i in reversed(matches):
            box, prior = blocks.pop(i); r |= box; items.extend(prior)
        blocks.append((r, items))
    return [items for _, items in sorted(blocks, key=lambda b: (b[0].y0,b[0].x0))]

from docmatch_app.core.extraction.visual_field_engine import line_text

MODES = ('single', 'grouped', 'individual')


def plan_instances(record, mode, *, split_cargo=False):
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
    if split_cargo:
        expanded = []
        for part in parts:
            blocks = spatial_blocks(part['words'])
            for index, words in enumerate(blocks, 1):
                expanded.append(dict(part, words=words, text=line_text(words), block_id=index))
        parts = expanded
    if mode == 'individual':
        return parts
    pages = {}
    for part in parts:
        p = pages.setdefault(part['page'], dict(page=part['page'], child_ids=[], words=[], text='', valid=True))
        p['child_ids'].extend(part['child_ids']); p['words'].extend(part['words'])
        p['text'] += ('\n' if p['text'] else '') + f"Region {part['child_ids'][0]}" + (f".{part['block_id']}" if split_cargo else "") + f": {part['text']}"
    return list(pages.values())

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

def production_parts(reference, examined, mode, rule, field):
    """Conservative one-to-one token substitutions; no inferred region alignment."""
    from difflib import SequenceMatcher
    from docmatch_app.templates.comparison_settings import compare_values
    if mode not in ('grouped','individual') or rule['mode']!='text':
        return None
    a,b=reference['words'],examined['words']
    left=[str(w['word']) for w in a];right=[str(w['word']) for w in b]
    if (len(a)!=len(b) or left!=reference['text'].split() or right!=examined['text'].split()
            or any('region_id' not in w for w in b)):
        return None
    # No insertion, deletion, reordering or repeated-token ambiguity.
    for op,i,j,k,l in SequenceMatcher(None,left,right,autojunk=False).get_opcodes():
        if op not in ('equal','replace') or i!=k or j!=l:return None
    if len(set(left))!=len(left) or len(set(right))!=len(right):return None
    if any(x!=y and (x in right or y in left) for x,y in zip(left,right)):return None
    buckets={}
    for x,y in zip(a,b):
        key=(y['page'],y['region_id'] if mode=='individual' else 0)
        aa,bb=buckets.setdefault(key,([],[]));aa.append(x);bb.append(y)
    parts=[]
    for (page,region),(aa,bb) in sorted(buckets.items()):
        old=' '.join(w['word'] for w in bb);new=' '.join(w['word'] for w in aa)
        status=compare_values(field,rule,new,old)['status']
        if status=='match':continue
        if status!='different' or not any(x['word']==y['word'] for x,y in zip(aa,bb)):return None
        parts.append(dict(page=page,region=region,reference=aa,examined=bb,old=old,new=new))
    return parts or None

def production_position(field, examined, mode, page, region):
    """Reuse the editor identity only when its geometry maps unambiguously."""
    parts = plan_instances(examined, mode, split_cargo=field in {"Cargo Description", "Main - Cargo Description"})
    matches = [p for p in parts if p["page"] == page and
               (mode == "grouped" or p["child_ids"] == [region])]
    if len(matches) != 1:
        return None, None
    part = matches[0]
    key = f"{mode}|{field}:p{page}:r{','.join(map(str,part['child_ids']))}:b{part.get('block_id',0)}"
    anchor = fitz.Rect(part["words"][0]["rect"])
    for word in part["words"][1:]:
        anchor |= fitz.Rect(word["rect"])
    return key, list(anchor)

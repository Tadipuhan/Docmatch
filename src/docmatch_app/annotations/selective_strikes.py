"""Conservative word/character strikes based on the actual comparison, not note text."""
from difflib import SequenceMatcher
from collections import defaultdict
import re
import pymupdf as fitz


def changed_tokens(old, new, *, meratus=False):
    a, b = old.split(), new.split()
    x, y = [s.lower() for s in a], [s.lower() for s in b]
    # Treat spacing around a hyphen as layout, not replacement.
    joined_hyphens = set(re.findall(r'[^\s-]+-[^\s-]+', new.casefold()))

    result = {}
    ops = SequenceMatcher(None, x, y, autojunk=False).get_opcodes()
    for op,i,j,k,l in ops:
        if op == 'equal':
            continue
        # Match identical words even when line wrapping or order changed.
        remaining = list(range(k,l))
        unmatched = []
        for idx in range(i,j):
            same = next((v for v in remaining if x[idx] == y[v]),None)
            if same is not None: remaining.remove(same)
            else: unmatched.append(idx)
        # Preserve words moved elsewhere in the same field rather than guessing.
        for idx in unmatched:
            if x[idx] in y and (not meratus or x.count(x[idx]) <= y.count(x[idx])): continue
            if any("".join(x[start:start+3]) in joined_hyphens and x[start+1]=="-" for start in range(max(0,idx-2),min(idx+1,len(x)-2))): continue
            candidate = max(remaining, key=lambda v: SequenceMatcher(None,x[idx],y[v],autojunk=False).ratio(),default=None)
            if candidate is None:
                result[idx] = list(range(len(a[idx]))); continue
            sm = SequenceMatcher(None,x[idx],y[candidate],autojunk=False)
            if sm.ratio() < .6:
                result[idx] = list(range(len(a[idx]))); continue
            remaining.remove(candidate)
            changed = [n for tag,p,q,_,_ in sm.get_opcodes() if tag in ('replace','delete') for n in range(p,q)]
            # PT -> PT. (missing punctuation) has no glyph to strike. Mark PT
            # as requested; ordinary missing letters/words stay in the note.
            if not meratus and not changed and x[idx] == 'pt' and y[candidate] == 'pt.':
                changed = list(range(len(a[idx])))
            if changed:
                # For Meratus, changed alphabetic words are struck as words;
                # identifiers and numbers retain character-level precision.
                result[idx] = list(range(len(a[idx]))) if meratus and a[idx].isalpha() else changed
    return a,result


def _decoded_strikes(page, pairs, marks, words):
    out=[]
    for pair in pairs:
        if pair.get('kind') not in ('Perubahan','Berlebih'):continue
        old,new=pair.get('old',''),pair.get('new','')
        if not old or (not new and pair['kind']!='Berlebih') or '\ufffd' in old+new:continue
        tokens,changed=changed_tokens(old,new)
        scoped=[fitz.Rect(m['rect']) for m in marks if m.get('id')==pair.get('id') and m.get('kind') in ('Perubahan','Berlebih')]
        for word in words:
            token=word['word']; rect=word['rect']
            if not any(r.contains((rect.tl+rect.br)*.5) for r in scoped):continue
            if '\ufffd' in token or (pair.get('address') and token.lower() in {'sh>','cn>','np>','*','**','***'}):continue
            hits=[i for i,t in enumerate(tokens) if t.casefold()==token.casefold()]
            if not hits or any(i not in changed or changed[i]!=changed[hits[0]] for i in hits):continue
            if pair.get('address') and token.casefold() in str(pair.get('full_reference','')).casefold().split():continue
            indices=changed[hits[0]]; curr=None; prev=-2
            for i in indices:
                if i>=len(word['chars']) or token[i]=='*':continue
                r=fitz.Rect(word['chars'][i]);
                if curr is not None and i==prev+1:curr|=r
                else:
                    if curr is not None:out.append(curr)
                    curr=r
                prev=i
            if curr is not None:out.append(curr)
    return list({tuple(round(v,3) for v in r):r for r in out}.values())


def strike_rects(page, pairs, marks, *, evergreen=False, meratus=False):
    """Only native characters with verified word text and in selected marks.

    Unknown glyphs, ambiguous repeats, and unlocated words get no automatic strike.
    """
    from docmatch_app.carriers.msc.msc_form import is_msc_type3
    if page.number==0 and is_msc_type3(page):
        from docmatch_app.carriers.msc.msc_form import value_words
        return _decoded_strikes(page,pairs,marks,value_words(page))
    from docmatch_app.carriers.evergreen.evergreen_form import value_words as ev_words
    decoded=ev_words(page) if evergreen and any(f[2]=='Type3' for f in page.get_fonts()) else []
    if decoded and any('�' not in w['word'] for w in decoded):
        return _decoded_strikes(page,pairs,marks,decoded)
    words = page.get_text('words')
    if meratus and not words:
        # OCR supplies word rectangles, not verified individual glyphs.
        # Strike only entire changed words with high confidence, never guess
        # partial character positions from proportional word widths.
        from docmatch_app.carriers.meratus.meratus_visual import words as ocr_words
        from docmatch_app.ocr.gsl_ocr import OCRError
        try:
            observed = ocr_words(page)
        except OCRError:
            return []
        result = []
        for pair in pairs:
            if pair.get('kind') not in ('Perubahan','Berlebih'): continue
            old,new = pair.get('old',''),pair.get('new','')
            if not old or (not new and pair['kind']!='Berlebih'): continue
            tokens, changed = changed_tokens(old,new,meratus=True)
            if pair.get('quantity'): changed={i:v for i,v in changed.items() if any(c.isdigit() for c in tokens[i])}
            scope = [fitz.Rect(m['rect']) for m in marks if m.get('id')==pair.get('id') and m.get('kind') in ('Perubahan','Berlebih')]
            for w in observed:
                token=w['word']; r=fitz.Rect(w['rect'])
                if w.get('confidence',0)<85 or not any(q.contains((r.tl+r.br)*.5) for q in scope): continue
                hits=[i for i,t in enumerate(tokens) if t.casefold()==token.casefold()]
                if hits and all(changed.get(i)==list(range(len(tokens[i]))) for i in hits): result.append(r)
        return list({tuple(r):r for r in result}.values())
    chars_by_line = {(block.get('number', bi), li): [c for span in line.get('spans',[]) for c in span.get('chars',[]) if not c['c'].isspace()]
                     for bi,block in enumerate(page.get_text('rawdict').get('blocks',[])) for li,line in enumerate(block.get('lines',[]))}
    by_id = defaultdict(list)
    for m in marks:
        if m.get('kind') in ('Perubahan','Berlebih'):
            by_id[m.get('id')].append(fitz.Rect(m['rect']))
    result = []
    for pair in pairs:
        if pair.get('kind') not in ('Perubahan','Berlebih'): continue
        old,new = pair.get('old',''),pair.get('new','')
        if meratus and pair.get('full_reference'): new=pair['full_reference']
        if not old or (not new and pair['kind']!='Berlebih') or '\ufffd' in old+new: continue
        if meratus and pair.get('field','').casefold()=='cargo description':
            old=re.split(r'(?im)\s*(?:\bHS\s*:|\*?\s*ON BEHALF OF\b)',old,maxsplit=1)[0].strip()
        tokens, changed = changed_tokens(old,new,meratus=meratus)
        if meratus and pair.get('quantity'): changed={i:v for i,v in changed.items() if any(c.isdigit() for c in tokens[i])}
        if not changed: continue
        # The comparison may supply a full field but mark only selected words,
        # or a field may continue onto another page. Locate exact token text.
        rs = by_id.get(pair.get('id'),[])
        scoped = [w for w in words if any(r.contains((fitz.Rect(w[:4]).tl+fitz.Rect(w[:4]).br)*.5) for r in rs)]
        keys = [t.lower() for t in tokens]
        observed = [w[4].lower() for w in scoped]
        # Exact contiguous match gives occurrence-level provenance, including duplicates.
        starts = [i for i in range(len(keys)-len(observed)+1) if keys[i:i+len(observed)]==observed] if observed else []
        for pos,w in enumerate(scoped):
            hits = [i for i,t in enumerate(keys) if t==observed[pos]]
            if len(starts)==1: hits=[starts[0]+pos]
            if not hits or any(i not in changed for i in hits): continue
            indices = changed[hits[0]]
            if any(changed[i]!=indices for i in hits): continue
            if pair.get('address'):
                if observed[pos] in {'sh>', 'cn>', 'np>', '*', '**', '***'}: continue
                indices = [i for i in indices if tokens[hits[0]][i] != '*']
                if not indices: continue
                if not meratus and observed[pos] in str(pair.get('full_reference','')).lower().split(): continue
            wr = fitz.Rect(w[:4])
            wc = [c for line_chars in chars_by_line.values() for c in line_chars if wr.contains((fitz.Rect(c['bbox']).tl+fitz.Rect(c['bbox']).br)*.5)]
            if ''.join(c['c'] for c in wc).lower()!=observed[pos]: continue
            # Merge adjacent changed glyphs, never bridge unchanged glyphs.
            current = None; prev = -2
            for i in indices:
                if i>=len(wc): continue
                r=fitz.Rect(wc[i]['bbox'])
                if evergreen and wc[i].get('origin'):
                    baseline=wc[i]['origin'][1]
                    r.y0=max(r.y0,baseline-r.height*.65)
                    r.y1=min(r.y1,baseline)
                if current is not None and i==prev+1: current |= r
                else:
                    if current is not None: result.append(current)
                    current=r
                prev=i
            if current is not None: result.append(current)
    return list({tuple(round(v,3) for v in r):r for r in result}.values())

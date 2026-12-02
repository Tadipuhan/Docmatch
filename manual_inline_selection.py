"""Offline text-region selection and user-directed inline correction actions.

Only the annotation copy is changed. The PDF's source layer stays untouched.
Char boxes are used when available so dragging can select part of a word.
"""
from __future__ import annotations

from collections import defaultdict
from uuid import uuid4
import pymupdf as fitz


def _rect(value):
    rect = fitz.Rect(value)
    if rect.is_empty or rect.is_infinite:
        raise ValueError('Area seleksi tidak valid.')
    return rect


def selected_text(page, selection, *, min_intersection=0.48):
    """Return exact-ish selected source text and per-line rectangles.

    Geometric selection uses character boxes, not a fuzzy substring match.
    No OCR is attempted on raster-only documents.
    """
    area = _rect(selection) & page.rect
    if area.is_empty:
        return '', []
    lines = defaultdict(list)
    data = page.get_text('rawdict')
    for bi, block in enumerate(data.get('blocks', ())):
        if block.get('type') != 0:
            continue
        for li, line in enumerate(block.get('lines', ())):
            for si, span in enumerate(line.get('spans', ())):
                for ci, char in enumerate(span.get('chars', ())):
                    bbox = fitz.Rect(char.get('bbox', (0, 0, 0, 0)))
                    if bbox.is_empty or bbox.is_infinite:
                        continue
                    intersection = bbox & area
                    if intersection.is_empty:
                        continue
                    ratio = (intersection.get_area() / max(1e-7, bbox.get_area()))
                    center = fitz.Point((bbox.x0 + bbox.x1)/2, (bbox.y0 + bbox.y1)/2)
                    if ratio < min_intersection and not area.contains(center):
                        continue
                    lines[(bi,li)].append((si,ci,char.get('c',''), bbox))
    text_lines=[]; regions=[]
    for key, chars in lines.items():
        chars.sort(key=lambda t:(t[0],t[1]))
        # Keep actual source whitespace/case where it exists.
        text_lines.append(''.join(char[2] for char in chars).strip())
        rect = fitz.Rect(chars[0][3]);
        for entry in chars[1:]:
            rect |= entry[3]
        regions.append([round(v,2) for v in rect])
    return '\n'.join(t for t in text_lines if t), regions


def create_operation(page, selection, kind, text='', *, source_text=None, source_rects=None):
    """Validate one manual operation for persistence and export."""
    if kind not in ('delete', 'insert', 'replace'):
        raise ValueError(f'Aksi tidak dikenal: {kind}')
    anchor = _rect(selection) & page.rect
    if anchor.is_empty:
        raise ValueError('Seleksi berada di luar halaman PDF.')
    if source_rects is None or source_text is None:
        source_text, source_rects = selected_text(page, anchor)
    if kind in ('delete','replace') and not source_rects:
        raise ValueError('Pilih huruf atau kalimat PDF yang terbaca terlebih dahulu.')
    if kind in ('insert', 'replace') and not str(text).strip():
        raise ValueError('Teks tambahan atau pengganti tidak boleh kosong.')
    return {
        'id': uuid4().hex[:12], 'page': int(page.number), 'kind':kind,
        'anchor': [round(v,2) for v in anchor],
        'rects': [[round(v,2) for v in fitz.Rect(r)] for r in source_rects],
        'source_text': str(source_text or ''), 'text':str(text or ''),
    }


def validate_operations(operations, source):
    """Filter stale/untrusted page coordinates before an export."""
    result=[]
    for item in operations or []:
        if not isinstance(item,dict) or item.get('kind') not in ('delete','insert','replace'):
            continue
        try:
            pno = int(item.get('page',-1))
            if pno<0 or pno>=len(source):
                continue
            anchor=_rect(item['anchor'])
            if not source[pno].rect.contains(anchor):
                continue
            rects=[]
            for raw in item.get('rects',[]):
                r=_rect(raw)
                if source[pno].rect.contains(r):
                    rects.append(list(r))
            if item['kind'] in ('delete','replace') and not rects:
                continue
            result.append({
                'id':str(item.get('id',''))[:48], 'page':pno,
                'kind':item['kind'], 'anchor':list(anchor),
                'rects':rects,
                'source_text':str(item.get('source_text',''))[:5000],
                'text':str(item.get('text',''))[:10000],
            })
        except (ValueError,TypeError,KeyError):
            continue
    return result

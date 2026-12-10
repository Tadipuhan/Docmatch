"""Conservative draft-region recovery using existing verified glyph hashes."""
import pymupdf as fitz
from .document_detection import suspect_text
from docmatch_app.carriers.gsl.gsl_font_recovery import read_type3_font, glyph_hash
from docmatch_app.carriers.gsl.gsl_glyph_table import GLYPHS as GSL
from docmatch_app.carriers.evergreen.evergreen_glyph_table import GLYPHS as EVERGREEN
from docmatch_app.carriers.msc.msc_glyph_table import GLYPHS as MSC

UNKNOWN = '\ufffd'

def verified_character(stream):
    digest = glyph_hash(stream)
    values = {table[digest] for table in (GSL, EVERGREEN, MSC) if digest in table}
    return next(iter(values)) if len(values) == 1 else UNKNOWN

def recover_words(page):
    fonts = page.get_fonts()
    # Match span font names only when unambiguous; never merge character codes across fonts.
    aliases = {}
    for f in fonts:
        for name in {f[3], f[3].split('+')[-1]}:
            aliases.setdefault(name, []).append(f)
    maps = {}
    out = []
    for block in page.get_text('rawdict')['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                candidates = aliases.get(span['font'], [])
                type3 = [f for f in candidates if f[2] == 'Type3']
                mapping = None
                if type3:
                    mapping = {}
                    if len(candidates) == 1:
                        xref = type3[0][0]
                        if xref not in maps:
                            # A Unicode CMap can change raw character codes. Do not guess its inverse.
                            kind, _ = page.parent.xref_get_key(xref, 'ToUnicode')
                            maps[xref] = {k: verified_character(v) for k,v in read_type3_font(page.parent,xref).items()} if kind == 'null' else {}
                        mapping = maps[xref]
                pending = []
                def flush():
                    if pending:
                        rect = fitz.Rect(pending[0][1])
                        for _, r in pending[1:]: rect |= r
                        out.append(dict(word=''.join(c for c,_ in pending),rect=rect,page=page.number))
                        pending.clear()
                for ch in span['chars']:
                    c = ch['c']
                    # Unmatched span names on a Type3 page are not safe to decode.
                    if not candidates:
                        c = UNKNOWN if not c.isspace() else c
                    elif mapping is not None:
                        c = mapping.get(ord(c), UNKNOWN) if len(c)==1 else UNKNOWN
                    elif suspect_text(c):
                        c = UNKNOWN
                    if c.isspace(): flush()
                    else: pending.append((c,fitz.Rect(ch['bbox'])))
                flush()
    return out

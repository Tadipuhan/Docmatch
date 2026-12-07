"""Conservative PDF B detection. A recommendation is NOT validation or reuse.

All evidence is local, derived from the PDF, never from its filename, PDF A,
user draft names, or selected preset. Existing extraction engines stay intact.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import pymupdf as fitz
from docmatch_app.core.comparison.cross_carrier import PROFILE_LABELS, _type3_layout_profile
from docmatch_app.core.extraction.visual_field_engine import validate_pdf

VARIANTS = {
    'anl-standard':'Standard ANL / CNC / CMA CGM', 'evg-native':'Native text',
    'evg-type3':'Type3', 'gsl-standard':'Standard GSL', 'one-standard':'Standard ONE',
    'maersk-draft':'DRAFT (layout)', 'maersk-final':'FINAL (layout)',
    'meratus-bl':'Bill of Lading', 'meratus-swb':'Waybill', 'meratus-visual':'Visual PDF',
    'msc-front':'Native front', 'msc-rider':'Native + Rider', 'msc-type3':'Type3',
}

@dataclass(frozen=True)
class Detection:
    profile: str | None = None
    variant: str | None = None
    status: str = 'unknown'  # recognized, profile_only, ambiguous, unknown, unsupported, error
    evidence: tuple[str,...] = ()

    @property
    def recognized(self):
        return self.status in ('recognized','profile_only') and self.profile in PROFILE_LABELS

    def summary(self):
        if self.recognized:
            return PROFILE_LABELS[self.profile]+' · '+VARIANTS.get(self.variant,'Varian perlu dipilih manual')
        return {'ambiguous':'Beberapa profil cocok — pilih manual',
                'unsupported':'Format di luar batas deteksi — pilih manual',
                'error':'Deteksi gagal — pilih manual'}.get(self.status,'Belum dikenali — pilih manual')


def _native_candidates(text):
    """Require form labels AND distinctive carrier phrases on the first page."""
    t=' '.join(text.casefold().split())
    if not any(s in t for s in ('sea waybill','way bill','waybill','bill of lading','b/l no.','bl no.')):
        return []
    if not all(s in t for s in ('shipper','consignee','notify party')):
        return []
    if sum(s in t for s in ('port of loading','port of discharge','place of receipt','place of delivery'))<2:
        return []
    evidence={
        'waybill_anl': any(s in t for s in ('anl singapore','anl shipping','cma cgm','cnc line')) and 'number of original waybills' in t,
        'waybill_evergreen': any(s in t for s in ('evergreen line','evergreen marine','evergreen shipping')),
        'waybill_gsl': any(s in t for s in ('goldstar line','gold star line','golden star line')),
        'waybill_one': 'particulars declared by shipper but not acknowledged by the carrier' in t and any(s in t for s in ('cntr. nos.','ocean network express','original bills')),
        'waybill_maersk': bool(re.search(r'\bmaeu\b',t) and re.search(r'\bscac\b',t)) or ('maersk' in t and 'freight & charges' in t),
        'waybill_meratus': 'meratus' in t and any(s in t for s in ('received by the carrier','particulars furnished by the merchant','as agent for the carrier')),
        'waybill_msc': 'mediterranean shipping company s.a.' in t or ('msc' in t and 'no. of rider pages' in t),
    }
    return [p for p,yes in evidence.items() if yes]


def _upper_headings(page):
    # Independent geometry: at least two distinct address labels in upper form,
    # not merely a carrier name or legal text near the bottom of a letter.
    hits=[(str(w[4]).casefold().strip(':()'),w[1]/page.rect.height)
          for w in page.get_text('words') if w[0]/page.rect.width<.60 and w[1]/page.rect.height<.40]
    hits=[(name,y) for name,y in hits if name in {'shipper','consignee','notify'}]
    return {name for name,y in hits if any(other!=name and abs(y-oy)>=.035 for other,oy in hits)}


def _reference_heading(page):
    # A reference sheet with carrier names and form-like labels is not a SWB.
    for block in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines',[]):
            if line['bbox'][1]/page.rect.height>.12:continue
            title=' '.join(' '.join(s['text'] for s in line['spans']).casefold().split()).strip(':')
            if title in ('shipping instruction','shipping instructions','packing list','commercial invoice'):
                return True
    return False


def _variant(doc, profile):
    from docmatch_app.core.comparison.waybill_rules import maersk_layout, meratus_layout, msc_layout
    page=doc[0]
    fixed={'waybill_anl':'anl-standard','waybill_evergreen':'evg-native','waybill_gsl':'gsl-standard','waybill_one':'one-standard'}
    if profile in fixed:return fixed[profile]
    try:
        if profile=='waybill_maersk':
            # A conflicting pair of Notify headings is not a unique variant.
            sides={w[0]/page.rect.width>.45 for w in page.get_text('words')
                   if str(w[4]).casefold().rstrip(':')=='notify' and .14<w[1]/page.rect.height<.33}
            if len(sides)!=1:return None
            v=maersk_layout(page)
            return 'maersk-'+v if v else None
        if profile=='waybill_meratus':return 'meratus-'+meratus_layout(page)
        if profile=='waybill_msc':return 'msc-'+msc_layout(doc)
    except ValueError:
        return None
    return None


def detect_pdf(pdf, *, allow_visual=True):
    """Return an explainable classification, not a calibrated probability.

    The optional visual Meratus path uses only the existing offline OCR runtime.
    Unknown, corrupt, rotated and encrypted documents never auto-select.
    """
    try:
        with fitz.open(str(pdf)) as doc:
            if not doc.is_pdf:return Detection(status='unsupported',evidence=('Bukan PDF.',))
            try:validate_pdf(doc)
            except ValueError:return Detection(status='unsupported',evidence=('PDF harus 1–10 halaman, tanpa password/rotasi, ukuran halaman didukung.',))
            page=doc[0]
            if any(f[2]=='Type3' for f in page.get_fonts()):
                typed=_type3_layout_profile(pdf)
                mapping={'waybill_evergreen':'evg-type3','waybill_gsl':'gsl-standard','waybill_msc':'msc-type3'}
                if typed in mapping:
                    return Detection(typed,mapping[typed],'recognized',('Sidik glyph Type3 dan geometri formulir cocok.',))
                return Detection(evidence=('Font Type3 ditemukan tetapi sidik glyph/layout belum cocok.',))
            from docmatch_app.carriers.meratus.meratus_visual import sparse, is_visual_meratus
            if sparse(page):
                if allow_visual and is_visual_meratus(page):
                    return Detection('waybill_meratus','meratus-visual','recognized',('OCR offline dan posisi label Meratus cocok.',))
                return Detection(evidence=('Teks native tidak cukup; layout visual belum terverifikasi.',))
            if _reference_heading(page):
                return Detection(evidence=('Judul dokumen rujukan, bukan formulir BL/SWB.',))
            text=page.get_text(sort=False)
            candidates=_native_candidates(text)
            if len(candidates)>1:
                return Detection(status='ambiguous',evidence=('Bukti lebih dari satu profil: '+', '.join(PROFILE_LABELS[p] for p in candidates),))
            if not candidates or len(_upper_headings(page))<2:
                return Detection(evidence=('Judul, label, identitas carrier atau posisi formulir belum cukup.',))
            profile=candidates[0];variant=_variant(doc,profile)
            return Detection(profile,variant,'recognized' if variant else 'profile_only',
                             ('Judul dan label formulir, identitas carrier serta posisi label cocok.',
                              'Varian dikenali dari struktur PDF.' if variant else 'Varian tidak dapat dipastikan.'))
    except Exception as exc:
        # No document contents, file paths or shipment values in diagnostics.
        return Detection(status='error',evidence=('PDF tidak dapat dianalisis ('+type(exc).__name__+').',))


def auto_preset(result, current, manual):
    """Never replace an explicitly chosen mode or guess on uncertain evidence."""
    if result.status=='recognized' and result.recognized and not manual:
        return result.profile
    return current


def draft_recommendation(profile, pdf, selected, path=None):
    """Exact validated sample or opt-in compatible layout and supported fields.

    No ranking by name, timestamp, or similarity. Multiple choices are manual.
    """
    from docmatch_app.templates.template_integration import compatible_templates
    choices=compatible_templates(profile,pdf,selected,path)
    return ('unique' if len(choices)==1 else 'multiple' if choices else 'none'), choices

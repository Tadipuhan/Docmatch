"""Non-destructive, on-page correction callouts for DocMatch Step 3.

Unlike the margin-note PDF, this writer places red correction cards near each
marked value, uses a short leader, and strikes through surplus/replaced data.
The original PDF is imported without changing its content. If a dense page
provides no safe space, cards extend BELOW the original page rather than
obscuring letters or values. Full notes are also stored as PDF text annotations.
No Qt, OCR, external service, or font bundle is needed.
"""
from __future__ import annotations
from docmatch_app.utils.performance import measure as _perf_measure

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from collections import defaultdict
import re
import pymupdf as fitz
from docmatch_app.annotations.correction_markers import marker_label
from docmatch_app.annotations.manual_inline_selection import validate_operations

RED = (0.81, 0.06, 0.14)
INK = (0.91, 0.06, 0.12)
PAPER = (1.0, 0.995, 0.988)
FONT = 'helv'
BOLD = 'hebo'
# Compact on-document note style. Keep the text selectable and readable at normal
# PDF zoom, while avoiding the large cards that dominated SWB forms in v1.8.36.8.
# Compact, no-scroll PDF annotations. Body text is part of the exported PDF,
# not a scrollable widget, and can be enlarged by zooming the document.
FONT_SIZE = 6.0
MIN_FONT_SIZE = 5.1
LINE_HEIGHT = 7.65
TITLE_SIZE = 6.5
MIN_BOX_WIDTH = 105.0
MAX_BOX_WIDTH = 168.0
BOX_PADDING = 4.0
CARD_GAP = 7.0
TITLE_BASELINE = 9.0
BODY_BASELINE = 17.7

ANL_NO_STRIKE_FIELDS = {
    'Shipper', 'Consignee', 'Notify Party', 'Voyage Number', 'Waybill Number',
    'Vessel', 'Port of Loading', 'Port of Discharge', 'Final Place of Delivery',
    'Container & Seal', 'No & Kind of Packages', 'Cargo Description',
    'Discharge Port Agent', 'Weight & Measurement'
}


def _leader_distance_limit(group: dict) -> float:
    return 155.0


def _should_strike_mark(group: dict, mark: dict) -> bool:
    """Strike only the mismatching marked fragments, not the whole field.

    The compare/extraction layer already narrows marks down to the differing
    words (or smaller fragments where available). By enabling strikes for all
    mismatched/extra fragments here, identical words inside a changed field are
    left untouched automatically.
    """
    kind = str(mark.get('kind', ''))
    if kind not in ('Berlebih', 'Perubahan'):
        return False
    return True


def _anl_preferred_zones(field: str, page_width: float, page_height: float, region: fitz.Rect, value: fitz.Rect, anchor: fitz.Rect) -> list[fitz.Rect]:
    w, h = page_width, page_height
    if field == 'Shipper':
        return [fitz.Rect(max(value.x1+4, .19*w), region.y0+4, .47*w-4, min(region.y1+66, .30*h))]
    if field == 'Consignee':
        return [fitz.Rect(max(value.x1+4, .19*w), region.y0+3, .47*w-4, min(region.y1+54, .29*h)),
                fitz.Rect(.47*w+6, region.y0+8, .67*w, min(region.y1+58, .30*h))]
    if field == 'Notify Party':
        return [fitz.Rect(.17*w, region.y0+6, .43*w, min(region.y1+10, .31*h)),
                fitz.Rect(.47*w+8, region.y0+6, .68*w, min(region.y1+25, .35*h))]
    if field in ('Voyage Number', 'Waybill Number'):
        top = max(.11*h, region.y1 + 8)
        return [fitz.Rect(.25*w, top, .46*w, min(top + 82, .37*h)),
                fitz.Rect(.47*w+8, top, .68*w, min(top + 82, .37*h))]
    if field in ('Vessel', 'Port of Loading', 'Port of Discharge', 'Final Place of Delivery'):
        return [fitz.Rect(anchor.x0, max(6, region.y0-60), min(anchor.x0+150, .70*w), region.y0-4),
                fitz.Rect(anchor.x0, region.y1+6, min(anchor.x0+165, .70*w), min(region.y1+78, .50*h))]
    if field in ('Container & Seal', 'No & Kind of Packages'):
        return [fitz.Rect(max(6, region.x0), region.y0+64, min(region.x0+165, .31*w), min(region.y0+160, .74*h))]
    if field in ('Cargo Description', 'Discharge Port Agent'):
        return [fitz.Rect(max(.50*w, anchor.x1+8), max(region.y0+58, anchor.y0-16), .72*w, min(region.y0+180, .77*h)),
                fitz.Rect(.45*w, max(region.y0+58, anchor.y0-12), .67*w, min(region.y0+190, .80*h))]
    if field == 'Weight & Measurement':
        return [fitz.Rect(.80*w, max(region.y0+58, anchor.y0-10), .97*w, min(region.y0+170, .75*h)),
                fitz.Rect(.73*w, max(region.y0+58, anchor.y0-10), .94*w, min(region.y0+170, .75*h))]
    return []


def _zone_card_candidates(group: dict, value: fitz.Rect, target: fitz.Rect, word_index: '_BoxIndex', zones: list[fitz.Rect], *, base_score: float) -> list[dict]:
    text = str(group.get('text', ''))
    field = str(group.get('field', ''))
    candidates = []
    for zone_idx, zone in enumerate(z for z in zones if not z.is_empty and z.width >= 70 and z.height >= 26):
        widths = [w for w in (95., 105., 120., 135., 150., 168., 180.) if w <= zone.width - 4]
        if not widths:
            widths = [zone.width - 4]
        for width in widths:
            title = f"{marker_label(group.get('numbers') or [])}  {field}"
            if fitz.get_text_length(title, fontname=BOLD, fontsize=TITLE_SIZE) > width - 2 * BOX_PADDING:
                continue
            for font in (6., 5.75, 5.5, 5.1):
                lines = wrap_lines(text, width, size=font)
                leading = round(font * 1.275, 3)
                height = BODY_BASELINE + len(lines) * leading + 4
                if height > zone.height - 2:
                    continue
                pref_y = max(zone.y0 + 2, min(target.y0 - 2, zone.y1 - height - 2))
                xs = [zone.x0 + 2, max(zone.x0 + 2, min(value.x1 + 4, zone.x1 - width - 2)), zone.x1 - width - 2]
                ys = [pref_y, zone.y0 + 2, max(zone.y0 + 2, zone.y1 - height - 2)]
                seen = set()
                for x in xs:
                    for y in ys:
                        key = (round(x, 1), round(y, 1), round(width, 1), round(height, 1), font)
                        if key in seen:
                            continue
                        seen.add(key)
                        rect = fitz.Rect(x, y, x + width, y + height)
                        if word_index.intersects(rect, pad=2):
                            continue
                        score = (base_score + zone_idx * 24 + abs(y - target.y0) * 1.6 +
                                 max(0.0, x - max(value.x1, target.x1)) * 0.85 + (6 - font) * 48 + len(lines) * 2)
                        candidates.append(dict(rect=rect, score=score, geometry=(lines, font, leading), anchor=target))
    return candidates




def _relaxed_zone_card_candidates(group: dict, value: fitz.Rect, target: fitz.Rect, zones: list[fitz.Rect], *, base_score: float) -> list[dict]:
    """Compact nearby candidates that may overlay non-corrected PDF content.

    Used for dense templates such as MSC where the user prefers cards to stay
    close to the source field, similar to ANL/CNC/CMA CGM, even when whitespace
    is limited. Callouts must still not overlap one another.
    """
    text = str(group.get('text', ''))
    field = str(group.get('field', ''))
    candidates = []
    for zone_idx, zone in enumerate(z for z in zones if not z.is_empty and z.width >= 76 and z.height >= 28):
        widths = [w for w in (92., 102., 112., 122., 132., 144., 156., 170., 186.) if w <= zone.width - 4]
        if not widths:
            widths = [max(84.0, zone.width - 4)]
        title = f"{marker_label(group.get('numbers') or [])}  {field}"
        for width in widths:
            if fitz.get_text_length(title, fontname=BOLD, fontsize=TITLE_SIZE) > width - 2 * BOX_PADDING:
                continue
            for font in (5.7, 5.45, 5.2, 4.9, 4.7):
                lines = wrap_lines(text, width, size=font)
                leading = round(font * 1.255, 3)
                height = BODY_BASELINE + len(lines) * leading + 4
                if height > zone.height - 2:
                    continue
                pref_y = max(zone.y0 + 2, min(target.y0 - 2, zone.y1 - height - 2))
                xs = [
                    max(zone.x0 + 2, min(value.x1 + 6, zone.x1 - width - 2)),
                    zone.x0 + 2,
                    zone.x1 - width - 2,
                ]
                ys = [pref_y, zone.y0 + 2, max(zone.y0 + 2, zone.y1 - height - 2)]
                seen = set()
                for x in xs:
                    for y in ys:
                        key = (round(x, 1), round(y, 1), round(width, 1), round(height, 1), font)
                        if key in seen:
                            continue
                        seen.add(key)
                        rect = fitz.Rect(x, y, x + width, y + height)
                        # Deliberately allow overlay of normal PDF text for MSC.
                        score = (base_score + zone_idx * 20 + abs(y - target.y0) * 1.1 +
                                 abs(x - (value.x1 + 6)) * 0.55 + (5.7 - font) * 36 + len(lines) * 1.8)
                        candidates.append(dict(rect=rect, score=score, geometry=(lines, font, leading), anchor=target))
    return candidates


def _msc_nearby_candidates(page, group: dict, anchor: fitz.Rect) -> list[dict]:
    """Prefer legacy-style close placement for MSC callouts."""
    W, H = float(page.rect.width), float(page.rect.height)
    field = str(group.get('field', ''))
    # Overlay-friendly corridors chosen from the real MSC sample: keep cards
    # close to the field and avoid drifting toward the lower half unless needed.
    if field == 'Shipper':
        zones = [
            fitz.Rect(anchor.x1 + 6, max(8, anchor.y0 - 2), min(.52 * W, W - 12), min(anchor.y1 + 18, .34 * H)),
            fitz.Rect(.52 * W, max(8, anchor.y0 - 1), .78 * W, min(anchor.y1 + 24, .36 * H)),
        ]
        return _relaxed_zone_card_candidates(group, anchor, anchor, zones, base_score=-760.0)
    if field == 'Consignee':
        zones = [
            fitz.Rect(anchor.x1 + 6, max(8, anchor.y0 - 2), min(.52 * W, W - 12), min(anchor.y1 + 18, .46 * H)),
            fitz.Rect(.50 * W, max(.16 * H, anchor.y0 - 2), .79 * W, min(anchor.y1 + 26, .50 * H)),
        ]
        return _relaxed_zone_card_candidates(group, anchor, anchor, zones, base_score=-735.0)
    if field == 'Notify Party':
        zones = [
            fitz.Rect(anchor.x1 + 6, max(8, anchor.y0 - 2), min(.52 * W, W - 12), min(anchor.y1 + 26, .58 * H)),
            fitz.Rect(.50 * W, max(.26 * H, anchor.y0 - 2), .82 * W, min(anchor.y1 + 18, .62 * H)),
        ]
        return _relaxed_zone_card_candidates(group, anchor, anchor, zones, base_score=-710.0)
    if field == 'Port of Loading':
        zones = [
            fitz.Rect(max(anchor.x0 + 6, .40 * W), anchor.y1 + 6, .66 * W, min(anchor.y1 + 62, .84 * H)),
            fitz.Rect(max(anchor.x0 + 10, .40 * W), max(anchor.y1 + 6, .63 * H), .66 * W, min(anchor.y1 + 86, .92 * H)),
        ]
        return _relaxed_zone_card_candidates(group, anchor, anchor, zones, base_score=-620.0)
    return []

def _text_width(text: str, size: float = FONT_SIZE) -> float:
    return fitz.get_text_length(text, fontname=FONT, fontsize=size)


def wrap_lines(text: str, width: float, size: float = FONT_SIZE) -> list[str]:
    """Retain source newlines/whitespace; wrap only when content is too long."""
    output = []
    usable = max(20.0, width - BOX_PADDING * 2)
    for para in str(text or '').replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if not para:
            output.append('')
            continue
        remaining = para
        while remaining:
            if _text_width(remaining, size) <= usable:
                output.append(remaining)
                break
            low, high = 1, len(remaining)
            while low < high:
                middle = (low + high + 1) // 2
                if _text_width(remaining[:middle], size) <= usable:
                    low = middle
                else:
                    high = middle - 1
            cut = max(1, low)
            last_space = remaining.rfind(' ', 0, cut+1)
            if last_space > 0 and last_space >= cut // 2:
                cut = last_space+1
            output.append(remaining[:cut])
            remaining = remaining[cut:]
    return output or ['']


def _normalized_letters(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', str(text).casefold())


def compact_correction(text: str, page_text: str) -> str:
    """Show the missing/revised lines, not unchanged address lines.

    The full multiline reference note remains in DocMatch's editable note
    storage; this is only a *presentation* for small on-document callouts.
    """
    lines = str(text or '').splitlines()
    haystack = _normalized_letters(page_text)
    changed = [line for line in lines if (_normalized_letters(line) and
               _normalized_letters(line) not in haystack)]
    if changed:
        return '\n'.join(changed)
    return str(text or '')


def _measure_details(group: dict, page_width: float):
    """Measure the COMPLETE reference note and reserve enough real PDF space.

    Prefer an easy-to-read 6pt font. Shrink gently for unusually long notes,
    but never fake a clipped text box or drop source lines. Very long notes
    grow vertically and can be placed in the safe page extension.
    """
    text = group.get('inline_text')
    if text is None:
        text = group.get('text') or '[PERIKSA MANUAL]'
    max_width = min(MAX_BOX_WIDTH, max(MIN_BOX_WIDTH, page_width * .46))
    widths = [w for w in (105., 120., 135., 150., 168.) if w <= max_width]
    if not widths or abs(widths[-1] - max_width) > .2:
        widths.append(max_width)
    original_line_count = max(1, len(str(text).replace('\r', '').split('\n')))
    best = None
    # Usually use 6pt. Reduce to 5.1pt only for long notes where fewer
    # wrapped lines materially improves the size of the correction box.
    font_sizes = (FONT_SIZE, 5.75, 5.5, MIN_FONT_SIZE)
    for size in font_sizes:
        line_height = round(size * 1.275, 3)
        for width in widths:
            lines = wrap_lines(text, width, size=size)
            height = BODY_BASELINE + len(lines) * line_height + 4.0
            extra_wrap = max(0, len(lines) - original_line_count)
            # Avoid an unreadably small font just to shave a few points.
            shrink_penalty = (FONT_SIZE - size) * 2000
            wrapping_penalty = extra_wrap * 600
            area_penalty = width * height * .45
            overflow_penalty = max(0., height - 100.) * 65
            score = (area_penalty + wrapping_penalty + shrink_penalty +
                     overflow_penalty)
            if best is None or score < best[0]:
                best = (score, lines, width, height, size, line_height)
    _, lines, width, height, size, line_height = best
    # Guard against broken calculations: no body glyph may fall below the box.
    assert BODY_BASELINE + len(lines) * line_height <= height - 3.0
    return lines, width, height, size, line_height


def _measure(group: dict, page_width: float) -> tuple[list[str], float, float]:
    """Backwards-compatible geometry helper for existing profile tests."""
    lines, width, height, _, _ = _measure_details(group, page_width)
    return lines, width, height


class _BoxIndex:
    """Spatially bucket PDF word rectangles for fast, conservative hit testing.

    The 1.8.36.7 writer checked every candidate against every word on a page.
    CNC documents have >1,000 text boxes per page; with hundreds of candidate
    positions this blocked the GUI for seconds. Bucket by Y so queries only
    inspect text near the proposed note rectangle.
    """

    def __init__(self, boxes, cell_height: float = 32.0):
        self.cell_height = cell_height
        self.rows = defaultdict(list)
        for box in boxes:
            r = fitz.Rect(box)
            if r.is_empty or r.is_infinite:
                continue
            lo = int(r.y0 // cell_height)
            hi = int(r.y1 // cell_height)
            for row in range(lo, hi + 1):
                self.rows[row].append(r)

    def intersects(self, rect: fitz.Rect, pad: float = 1.5) -> bool:
        x0, y0, x1, y1 = (rect.x0-pad, rect.y0-pad,
                          rect.x1+pad, rect.y1+pad)
        lo = int(y0 // self.cell_height)
        hi = int(y1 // self.cell_height)
        for row in range(lo, hi + 1):
            for box in self.rows.get(row, ()):
                if (box.x0 < x1 and box.x1 > x0 and
                        box.y0 < y1 and box.y1 > y0):
                    return True
        return False


def _intersects_any(rect: fitz.Rect, boxes: Iterable[fitz.Rect], pad: float = 1.5) -> bool:
    """Compatibility helper for older callers and tests."""
    return _BoxIndex(boxes).intersects(rect, pad)


def _distance_to_rect(a: fitz.Rect, b: fitz.Rect) -> float:
    dx = max(0.0, b.x0-a.x1, a.x0-b.x1)
    dy = max(0.0, b.y0-a.y1, a.y0-b.y1)
    return (dx*dx + dy*dy)**.5


def _right_candidates(anchor: fitz.Rect, width: float, height: float,
                      page_width: float, page_height: float):
    """Tight positions to the RIGHT of the marked value, in priority order.

    These must be tried before global nearest-blank-space search. Do not clamp
    an out-of-bounds right position to the left: that would silently violate
    the primary alignment rule.
    """
    # Only expand the gap when the nearest position is occupied by text.
    xs = [anchor.x1 + gap for gap in (3., 7., 14., 28., 48., 72., 104., 136.)]
    offsets = (0., -8., 8., -17., 17., -29., 29., -45., 45.,
               -64., 64., -87., 87.)
    for x in xs:
        if x < 6. or x + width > page_width - 6.:
            continue
        bases = (anchor.y0, (anchor.y0 + anchor.y1 - height) / 2.,
                 anchor.y1 - height)
        seen = set()
        for shift in offsets:
            for base in bases:
                y = base + shift
                if y < 6. or y + height > page_height - 6.:
                    continue
                key = round(y, 1)
                if key in seen:
                    continue
                seen.add(key)
                yield x, y


def _candidate_positions(anchor: fitz.Rect, width: float, height: float,
                         page_width: float, page_height: float):
    """Search only around the highlighted field, then use page-bottom fallback.

    This bounds worst-case work and avoids placing a correction far from its
    target merely to fill an arbitrary blank spot elsewhere on the SWB.
    """
    gap = 4.0
    # Four natural annotation positions, plus partial alignment shifts.
    x_candidates = [anchor.x1 + gap, anchor.x0 - width - gap,
                    anchor.x0, anchor.x1 - width,
                    (anchor.x0 + anchor.x1 - width) / 2]
    y_candidates = [anchor.y0, anchor.y1 - height,
                    anchor.y1 + gap, anchor.y0 - height - gap]
    # Incremental offsets preserve small, unobtrusive callouts when possible.
    for d in (0, 9, -9, 19, -19, 33, -33, 52, -52, 76, -76,
              105, -105, 140, -140):
        for x in x_candidates:
            for y in y_candidates:
                yield (x, y + d)
    # Only if the nearby choices are occupied: search the entire page with
    # the fast rectangle index. This retains legacy same-page placements,
    # instead of sending otherwise readable callouts below the paper.
    x = 7.0
    while x + width <= page_width - 7:
        y = 7.0
        while y + height <= page_height - 7:
            yield x, y
            y += 12
        x += 13



@dataclass
class Callout:
    group: dict
    rect: fitz.Rect
    lines: list[str]
    anchor: fitz.Rect
    overflow: bool = False
    font_size: float = FONT_SIZE
    line_height: float = LINE_HEIGHT


def _store_candidate(candidates, seen, rect: fitz.Rect, score: float):
    key = (round(rect.x0, 1), round(rect.y0, 1),
           round(rect.width, 1), round(rect.height, 1))
    previous = seen.get(key)
    if previous is not None and previous <= score:
        return
    seen[key] = score
    for idx, item in enumerate(candidates):
        if item['key'] == key:
            candidates[idx] = {'key': key, 'rect': rect, 'score': score}
            break
    else:
        candidates.append({'key': key, 'rect': rect, 'score': score})



def _collect_candidates(anchor: fitz.Rect, width: float, height: float,
                        page_width: float, page_height: float,
                        word_index: _BoxIndex, *, limit: int = 28):
    """Return safe placement choices sorted by reading-friendly preference."""
    candidates = []
    seen = {}
    for x, y in _right_candidates(anchor, width, height, page_width, page_height):
        rect = fitz.Rect(x, y, x + width, y + height)
        if word_index.intersects(rect, pad=1.5):
            continue
        vertical_distance = abs(y - anchor.y0)
        horizontal_gap = max(0.0, x - anchor.x1)
        score = vertical_distance * 2.0 + horizontal_gap * 0.55
        _store_candidate(candidates, seen, rect, score)
    # The old early-stop scan was X-major: a blank cargo cell near the
    # bottom could exhaust the quota before the upper-right reference cell.
    # Score the complete bounded grid before keeping the best candidates.
    # Preserve the right-first preference, with a penalty for vertical drift.
    if width <= page_width - 12 and height <= page_height - 12:
        for x, y in _candidate_positions(anchor, width, height, page_width, page_height):
            x = max(6.0, min(x, page_width - width - 6.0))
            y = max(6.0, min(y, page_height - height - 6.0))
            rect = fitz.Rect(x, y, x + width, y + height)
            if word_index.intersects(rect, pad=1.5):
                continue
            drift = abs(y - anchor.y0)
            if x >= anchor.x1 + 2 and drift <= 140:
                score = drift * 2.0 + (x - anchor.x1) * .55
            else:
                score = 500.0 + _distance_to_rect(anchor, rect) + drift * 1.5
            key = (round(rect.x0, 1), round(rect.y0, 1),
                   round(rect.width, 1), round(rect.height, 1))
            if key not in seen or score < seen[key]:
                seen[key] = score
                candidates.append({'key': key, 'rect': rect, 'score': score})
    # De-duplicate without quadratic updates during the full-page scan.
    candidates = [item for item in candidates if item['score'] == seen[item['key']]]
    candidates = list({item['key']: item for item in candidates}.values())
    ordered = sorted(candidates, key=lambda item: (item['score'], item['rect'].y0, item['rect'].x0))
    return ordered[:limit]



def _overflow_rect(anchor: fitz.Rect, width: float, height: float,
                   page_width: float, page_height: float,
                   occupied: _BoxIndex, *, next_y: float, last_y: float):
    x = max(7.0, min(anchor.x0, page_width - width - 7.0))
    y = max(float(page_height) + 22.0, next_y, last_y + 8.0)
    rect = fitz.Rect(x, y, x + width, y + height)
    while occupied.intersects(rect, pad=3.0):
        y = rect.y1 + 10.0
        rect = fitz.Rect(x, y, x + width, y + height)
    return rect



def _one_address_candidates(page, group, anchor, word_index):
    """Prefer the free space next to the complete ONE address, not a diff word.

    Allow narrower cards inside the left column, including unused whitespace
    alongside the following row, but never cover printed text.
    """
    if group.get('profile') != 'waybill_one' or group.get('page') != 0:
        return []
    from docmatch_app.core.comparison.waybill_rules import ONE_CELLS
    field = group.get('field')
    if field not in ('Shipper', 'Consignee', 'Notify Party'):
        return []
    w, h = page.rect.width, page.rect.height
    _, x0, y0, x1, y1 = ONE_CELLS[field][0]
    region = fitz.Rect(x0*w, y0*h, x1*w, y1*h)
    if not region.intersects(anchor):
        return []
    value = fitz.Rect(anchor)
    for word in page.get_text('words'):
        r = fitz.Rect(word[:4])
        if region.contains(r.tl + (r.br-r.tl)*.5):
            value |= r
    # The blank part of the left address column ends at its printed divider.
    edge = .57*w - 3
    start = value.x1 + 4
    available = edge - start
    if available < 78:
        return []
    text = str(group.get('text', ''))
    candidates = []
    for width in sorted({min(available, k) for k in (85., 95., 105., 120., 135., 150.) if min(available,k) >= 78}):
        for font in (6., 5.75, 5.5, 5.1):
            lines = wrap_lines(text, width, size=font)
            leading = round(font*1.275, 3)
            height = BODY_BASELINE + len(lines)*leading + 4
            for x in (start, edge-width):
                for dy in (0., -6., 6., -12., 12., 18., 24.):
                    y = value.y0 + dy
                    rect = fitz.Rect(x,y,x+width,y+height)
                    if rect.y0 < 6 or rect.y1 > min(h-6, region.y1+75) or word_index.intersects(rect,pad=2):
                        continue
                    score = -220 + abs(dy)*2 + (x-start)*.8 + (6-font)*40 + len(lines)*2
                    candidates.append(dict(rect=rect, score=score, geometry=(lines,font,leading), anchor=value))
    return sorted(candidates,key=lambda c:c['score'])[:28]


def _anl_zone_candidates(page, group, anchor, word_index, records):
    """Use the shared ANL/CNC form geometry, never a filename or diff fragment."""
    from docmatch_app.carriers.anl_cnc_cma.anl_form import ANL_FIELDS
    field = group.get('field')
    bounds = dict(ANL_FIELDS).get(field)
    if bounds is None or page.number != 0 or field == 'Additional Clauses':
        return [], anchor
    w, h = page.rect.width, page.rect.height
    x0,y0,x1,y1 = bounds
    region = fitz.Rect(x0*w,y0*h,x1*w,y1*h)
    values = [fitz.Rect(v['rect']) for v in records.get(field, {}).get('words', [])
              if v.get('page') == page.number and region.intersects(fitz.Rect(v['rect']))]
    if not values or not region.intersects(anchor):
        return [], anchor
    value = fitz.Rect(values[0])
    for r in values[1:]:
        value |= r
    address = field in ('Shipper','Consignee','Notify Party')
    cargo = field in ('Cargo Description','Discharge Port Agent')
    target = value if address else anchor
    fragments = [fitz.Rect(r) for r in group.get('rectangles', []) if region.intersects(fitz.Rect(r))] or [anchor]
    candidates = []
    # Strong, template-specific preferred corridors improve consistency across
    # real ANL/CNC/CMA PDFs whose text length varies despite the same layout.
    candidates.extend(_zone_card_candidates(group, value, target, word_index,
                                            _anl_preferred_zones(str(field), w, h, region, value, anchor),
                                            base_score=-560.0 if address else -520.0))
    # Address cards can use the unused right edge of the address column;
    # cargo cards prefer the adjacent blank cells below the column headings.
    edge = (.474*w-3) if address else w-6
    start = value.x1 + 4
    if not (address or cargo):
        start = anchor.x1 + 4
    top = max(6., region.y0 - 4 if address else anchor.y0-24)
    bottom = min(h-6, (.288*h if address else .645*h if cargo else region.y1+80))
    text = str(group.get('text',''))
    # Wider alternatives may cross an empty divider, but never text or logos.
    for boundary, penalty in ((edge,0), (w-6,180)):
        available = boundary-start
        if available < 65:
            continue
        widths = sorted({min(available,k) for k in (75.,85.,95.,105.,120.,135.,150.,168.,180.,195.) if min(available,k)>=65})
        for width in widths:
            for font in (6.,5.75,5.5,5.1):
                title = f"{marker_label(group.get('numbers') or [])}  {field}"
                if fitz.get_text_length(title,fontname=BOLD,fontsize=TITLE_SIZE)>width-2*BOX_PADDING:
                    continue
                lines = wrap_lines(text,width,size=font)
                leading = round(font*1.275,3)
                height = BODY_BASELINE+len(lines)*leading+4
                if height > bottom-top: continue
                ys = {max(top,min(target.y0+dy,bottom-height)) for dy in (0,-3,3,-5,5,-8,8,-12,12,24,36,48)}
                for x in (start, boundary-width, *[start+j*12 for j in range(1, int(max(0,boundary-width-start)/12)+1)]):
                    for y in ys:
                        rect=fitz.Rect(x,y,x+width,y+height)
                        if word_index.intersects(rect,pad=2): continue
                        row_penalty = max(0.,rect.y1-region.y1)*2.5 if address else 0
                        proximity = abs(y-target.y0)*2.5+(x-start)*1.2
                        score=-320+penalty+proximity+(6-font)*55+len(lines)*2+row_penalty
                        leader_anchor = (min(fragments, key=lambda r: (_distance_to_rect(r,rect),abs(r.y0-rect.y0)))
                                         if cargo else target)
                        candidates.append(dict(rect=rect,score=score,geometry=(lines,font,leading),anchor=leader_anchor))
    candidates.sort(key=lambda c:(c['score'],c['rect'].y0,c['rect'].x0))
    unique={}
    for c in candidates:
        r=c['rect']; key=(round(r.x0/5),round(r.y0/5),round(r.width/10),round(r.height/10))
        unique.setdefault(key,c)
    choices=list(unique.values())
    diverse={}
    for c in choices:
        r=c['rect']; key=(round(r.x0/25),round(r.y0/15),round(r.height/15))
        diverse.setdefault(key,c)
    return list(diverse.values())[:120], target


def _legacy_collect_candidates(anchor: fitz.Rect, width: float, height: float,
                        page_width: float, page_height: float,
                        word_index: _BoxIndex, *, limit: int = 28):
    """Return safe placement choices sorted by reading-friendly preference."""
    candidates = []
    seen = {}
    for x, y in _right_candidates(anchor, width, height, page_width, page_height):
        rect = fitz.Rect(x, y, x + width, y + height)
        if word_index.intersects(rect, pad=1.5):
            continue
        vertical_distance = abs(y - anchor.y0)
        horizontal_gap = max(0.0, x - anchor.x1)
        score = vertical_distance * 2.0 + horizontal_gap * 0.55
        _store_candidate(candidates, seen, rect, score)
    for x, y in _candidate_positions(anchor, width, height, page_width, page_height):
        if len(candidates) >= limit * 2:
            break
        x = max(6.0, min(x, page_width - width - 6.0))
        y = max(6.0, min(y, page_height - height - 6.0))
        rect = fitz.Rect(x, y, x + width, y + height)
        if word_index.intersects(rect, pad=1.5):
            continue
        score = 500.0 + _distance_to_rect(anchor, rect)
        _store_candidate(candidates, seen, rect, score)
    ordered = sorted(candidates, key=lambda item: (item['score'], item['rect'].y0, item['rect'].x0))
    return ordered[:limit]



def _legacy_anl_layout(page, groups: list[dict], *, cancel_check=None):
    """Returns placements and safe page height; never cover existing text.

    Reading order follows existing correction IDs without renumbering source findings.
    This avoids inverted numbering such as #02 above #01 on crowded pages.
    """
    bounds = page.rect
    source_width, source_height = float(bounds.width), float(bounds.height)
    text_boxes = [fitz.Rect(w[:4]) for w in page.get_text('words')]
    # Avoid covering raster logos/stamps (which are absent from the word layer).
    for info in page.get_image_info():
        try:
            text_boxes.append(fitz.Rect(info['bbox']))
        except (KeyError, ValueError, TypeError):
            pass
    if groups and any(g.get('profile')=='waybill_meratus' for g in groups):
        from docmatch_app.carriers.meratus.meratus_visual import is_visual_meratus, words as meratus_words
        if is_visual_meratus(page):
            text_boxes += [w['rect'] for w in meratus_words(page)] + [a.rect for a in page.annots() or []]
    word_index = _BoxIndex(text_boxes)
    prepared = []
    for group in groups:
        if cancel_check is not None and cancel_check():
            raise InterruptedError('Pembuatan anotasi dibatalkan.')
        visual_group = dict(group)
        anchor = fitz.Rect(group.get('outline') or group.get('anchor')) & bounds
        visual_group['inline_text'] = str(group.get('text', ''))
        lines, width, height, font_size, line_height = _measure_details(visual_group, source_width)
        if anchor.is_empty or anchor.is_infinite:
            anchor = fitz.Rect(20, 20, 40, 34)
        prepared.append({
            'group': visual_group,
            'anchor': anchor,
            'lines': lines,
            'width': width,
            'height': height,
            'font_size': font_size,
            'line_height': line_height,
            'numbers': tuple(group.get('numbers') or ()),
            'candidates': _legacy_collect_candidates(anchor, width, height,
                                              source_width, source_height,
                                              word_index),
        })
    prepared.sort(key=lambda item: (
        min(item['numbers']) if item['numbers'] else 10**9,
        item['anchor'].y0,
        item['anchor'].x0,
        str(item['group'].get('field', '')).casefold(),
    ))

    states = [{
        'score': 0.0,
        'placements': [],
        'overflow_y': source_height + 22.0,
        'last_y0': -10**9,
    }]
    beam_width = 18
    for item in prepared:
        new_states = []
        for state in states:
            occupied = _BoxIndex(c.rect for c in state['placements'])
            placed_any = False
            previous = state['placements'][-1].rect if state['placements'] else None
            candidates = list(item['candidates'])
            if previous is not None:
                # Try an aligned stack with a consistent gap before accepting
                # more distant whitespace. Never cover the underlying PDF.
                for x in (previous.x0, max(6., min(item['anchor'].x1 + 3., source_width-item['width']-6.))):
                    for y in (previous.y1 + CARD_GAP, max(previous.y1 + CARD_GAP, item['anchor'].y0)):
                        r = fitz.Rect(x, y, x+item['width'], y+item['height'])
                        if r.x0 >= 6 and r.x1 <= source_width-6 and r.y1 <= source_height-6 and not word_index.intersects(r, pad=1.5):
                            candidates.append({'rect': r, 'score': abs(y-item['anchor'].y0)*2 + max(0.,x-item['anchor'].x1)*.55 + (0 if x >= item['anchor'].x1 else 500)})
            for cand in candidates:
                rect = cand['rect']
                if previous is not None and rect.y0 < previous.y0 + CARD_GAP:
                    continue
                if occupied.intersects(rect, pad=CARD_GAP):
                    continue
                alignment = 0.0
                if previous is not None:
                    alignment = abs(rect.x0-previous.x0)*.45
                    # Prefer compact, aligned cards but keep near-anchor placement.
                    alignment += max(0., rect.y0-previous.y1-CARD_GAP)*.12
                    if rect.y0 < previous.y1 + CARD_GAP:
                        alignment += 35.0
                placed_any = True
                new_states.append({
                    'score': state['score'] + cand['score'] + alignment,
                    'placements': state['placements'] + [Callout(
                        item['group'], rect, item['lines'], item['anchor'],
                        False, item['font_size'], item['line_height'])],
                    'overflow_y': state['overflow_y'],
                    'last_y0': rect.y0,
                })
            if placed_any:
                continue
            rect = _overflow_rect(item['anchor'], item['width'], item['height'],
                                  source_width, source_height, occupied,
                                  next_y=state['overflow_y'],
                                  last_y=state['last_y0'])
            overflow_penalty = 1800.0 + max(0.0, rect.y0 - source_height) * 0.2
            new_states.append({
                'score': state['score'] + overflow_penalty,
                'placements': state['placements'] + [Callout(
                    item['group'], rect, item['lines'], item['anchor'],
                    True, item['font_size'], item['line_height'])],
                'overflow_y': rect.y1 + 10.0,
                'last_y0': rect.y0,
            })
        if not new_states:
            break
        new_states.sort(key=lambda state: (state['score'],
                                           state['placements'][-1].rect.y0,
                                           state['placements'][-1].rect.x0))
        states = new_states[:beam_width]
    best = min(states, key=lambda state: (state['score'], len([p for p in state['placements'] if p.overflow]))) if states else {
        'placements': [], 'overflow_y': source_height + 22.0
    }
    extra_y = best.get('overflow_y', source_height + 22.0)
    placed = best.get('placements', [])
    page_height = max(source_height, extra_y + 9 if extra_y > source_height + 22 else source_height)
    return placed, page_height


def _evergreen_address_candidates(page, group, anchor, word_index, records):
    field = group.get('field')
    if field not in ('Shipper', 'Consignee', 'Notify Party') or page.number != 0:
        return [], anchor
    from docmatch_app.carriers.evergreen.evergreen_form import CELLS
    _, a, b, c, d = CELLS[field][0]
    W, H = page.rect.width, page.rect.height
    region = fitz.Rect(a * W, b * H, c * W, d * H)
    values = [fitz.Rect(w['rect']) for w in records.get(field, {}).get('words', [])
              if w['page'] == page.number and region.contains((fitz.Rect(w['rect']).tl + fitz.Rect(w['rect']).br) * .5)]
    if not values:
        return [], anchor
    value = fitz.Rect(values[0])
    for r in values[1:]:
        value |= r

    def compact(zone: fitz.Rect, base_score: float, *, zone_idx: int = 0):
        out = []
        zone = fitz.Rect(zone)
        if zone.is_empty or zone.width < 78 or zone.height < 34:
            return out
        text_body = str(group.get('text', ''))
        field_name = str(group.get('field', ''))
        widths = [w for w in (92., 100., 108., 116., 124., 132., 140., 150.) if w <= zone.width - 4]
        if not widths:
            widths = [max(84.0, zone.width - 4)]
        for width in widths:
            title = f"{marker_label(group.get('numbers') or [])}  {field_name}"
            if fitz.get_text_length(title, fontname=BOLD, fontsize=TITLE_SIZE) > width - 2 * BOX_PADDING:
                continue
            for font in (5.0, 4.8, 4.6):
                lines = wrap_lines(text_body, width, size=font)
                leading = round(font * 1.28, 3)
                height = BODY_BASELINE + len(lines) * leading + 4
                if height > zone.height - 2:
                    continue
                xs = [max(zone.x0 + 2, min(value.x1 + 4, zone.x1 - width - 2)), zone.x0 + 2, zone.x1 - width - 2]
                ys = [max(zone.y0 + 2, min(value.y0 - 2, zone.y1 - height - 2)), zone.y0 + 2]
                seen = set()
                for x in xs:
                    for y in ys:
                        key = (round(x, 1), round(y, 1), round(width, 1), round(height, 1), font)
                        if key in seen:
                            continue
                        seen.add(key)
                        rect = fitz.Rect(x, y, x + width, y + height)
                        if word_index.intersects(rect, pad=2):
                            continue
                        score = (base_score + zone_idx * 18 + abs(y - value.y0) * 1.5 +
                                 max(0.0, x - value.x1) * 0.9 + (5.0 - font) * 70 + len(lines) * 2)
                        out.append({'rect': rect, 'score': score, 'geometry': (lines, font, leading), 'anchor': value})
        return out

    if field == 'Shipper':
        primary = [
            fitz.Rect(value.x1 + 6, max(6, region.y0 - 2), .555 * W - 5, min(.39 * H, region.y1 + 170)),
            fitz.Rect(.555 * W + 4, max(6, region.y0 + 1), .71 * W, min(.36 * H, region.y1 + 92)),
            fitz.Rect(.555 * W + 6, max(6, region.y0 + 1), .94 * W - 6, min(.36 * H, region.y1 + 90)),
        ]
    elif field == 'Consignee':
        primary = [
            fitz.Rect(value.x1 + 6, max(6, region.y0 - 2), .555 * W - 5, min(.50 * H, region.y1 + 170)),
            fitz.Rect(.555 * W + 4, max(6, region.y0 + 4), .72 * W, min(.48 * H, region.y1 + 112)),
            fitz.Rect(.555 * W + 6, max(6, region.y0 + 4), .94 * W - 6, min(.48 * H, region.y1 + 110)),
        ]
    else:
        primary = [
            fitz.Rect(value.x1 + 6, max(6, region.y0 - 2), .555 * W - 5, min(.62 * H, region.y1 + 180)),
            fitz.Rect(.555 * W + 4, max(6, region.y0 + 4), .72 * W, min(.58 * H, region.y1 + 112)),
            fitz.Rect(.555 * W + 6, max(6, region.y0 + 4), .94 * W - 6, min(.58 * H, region.y1 + 110)),
        ]
    candidates = []
    # Search the narrow unused strip inside the address column before
    # considering document-number / export-reference space. A tall card
    # may extend into the empty portion of the next address row.
    edge = .55 * W - 3
    start = value.x1 + 4
    for xstep in range(0, max(0, int(edge-start-64))+1, 2):
        x = start + xstep
        for width in (min(120., edge-x), min(95., edge-x), min(80., edge-x)):
            if width < 64: continue
            if fitz.get_text_length(f"{marker_label(group.get('numbers') or [])}  {field}", fontname=BOLD, fontsize=TITLE_SIZE) > width-2*BOX_PADDING: continue
            for font in (5.5, 5.1, 5.0):
                lines = wrap_lines(str(group.get('text','')), width, size=font)
                leading = round(font*1.28,3)
                height = BODY_BASELINE + len(lines)*leading + 4
                for dy in (0,-4,4,-8,8,12,20):
                    y = max(6., value.y0+dy)
                    rect = fitz.Rect(x,y,x+width,y+height)
                    if rect.y1 > min(.338*H, region.y1+130) or word_index.intersects(rect,pad=2): continue
                    candidates.append(dict(rect=rect,score=-1800+3*xstep+abs(dy)*2+(5.5-font)*100+len(lines)*3,geometry=(lines,font,leading),anchor=value))
    for idx, zone in enumerate(primary):
        candidates.extend(compact(zone, -760.0, zone_idx=idx))
    # Wider fallbacks keep the same nearby preference before the generic
    # whitespace search is considered by layout_callouts.
    candidates.extend(_zone_card_candidates(group, value, value, word_index, primary, base_score=-540))
    candidates.sort(key=lambda c: (c['score'], c['rect'].x0, c['rect'].y0))
    return candidates[:120], value


def _maersk_dense_layout(page, groups, protected_marks=(), cancel_check=None, *, meratus_bl=False, msc_dense=False, evergreen_dense=False):
    """Local independent cards; never force a global vertical stack."""
    W,H=page.rect.width,page.rect.height
    words=[fitz.Rect(w[:4]) for w in page.get_text('words')]
    if evergreen_dense:
        from docmatch_app.carriers.evergreen.evergreen_form import value_words
        words += [fitz.Rect(w['rect']) for w in value_words(page)]
    images=[fitz.Rect(i['bbox']) for i in page.get_image_info()]
    anchors=[fitz.Rect(g.get('outline') or g['anchor']) & page.rect for g in groups]
    protected=_BoxIndex(anchors+list(protected_marks)+images)
    ink=_BoxIndex(words+images)
    placed=[]; pending=[]
    for g,a in sorted(zip(groups,anchors),key=lambda ga:(ga[1].y0,ga[1].x0)):
        if cancel_check and cancel_check(): raise InterruptedError('Cancelled')
        g=dict(g);g['_maersk_dense']=True
        if evergreen_dense:
            g['_evergreen_dense']=True
            # Address continuations must not pull the leader away from the main field.
            if g.get('field') in ('Shipper','Consignee','Notify Party'):
                local=[r for r in words if r.intersects(a) and r.x0 < W*.55 and r.y0 < H*.34]
                if local:
                    top=min(r.y0 for r in local); local=[r for r in local if r.y0<top+55]
                    a=fitz.Rect(local[0])
                    for r in local[1:]: a|=r
        occupied=_BoxIndex(p.rect for p in placed)
        choices=[]
        for w in (90.,105.,120.,140.,160.,180.,200.):
            for font in (6.,5.5):
                if fitz.get_text_length(str(g.get('field','')),fontname=BOLD,fontsize=TITLE_SIZE)+30>w:continue
                lines=wrap_lines(g.get('text',''),w,size=font);lead=font*1.275
                h=BODY_BASELINE+len(lines)*lead+4
                for x in (a.x1+4,a.x0-w-4,a.x0,a.x1-w, W*.51,W-w-18, *range(24,int(W-w),24)):
                    for y in (a.y0,a.y1+4,a.y0-h-4,*(a.y0+dy for dy in (range(-156,169,12) if (msc_dense or evergreen_dense) else range(-72,85,12)))):
                        x1=max(8,min(x,W-w-8));y1=max(8,min(y,H-h-8));r=fitz.Rect(x1,y1,x1+w,y1+h)
                        if not page.rect.contains(r) or protected.intersects(r,2) or occupied.intersects(r,4):continue
                        dist=_distance_to_rect(a,r)
                        if dist>(165 if evergreen_dense else (220 if msc_dense else 95)):continue
                        if meratus_bl and (r.x0<.085*W or r.x1>.92*W):continue
                        # Allow overlay of non-corrected content only when a nearby blank is unavailable.
                        overlap=ink.intersects(r,1)
                        score=dist*3+abs(r.y0-a.y0)*.65+(6-font)*45+len(lines)*2+(125 if overlap else 0)
                        if evergreen_dense:
                            if r.y0 < H*.075 or r.x0 < W*.025 or r.x1 > W*.975: continue
                            score += abs(r.y0-a.y0)*.8 + (220 if overlap else 0)
                            if g.get("field") in ("Shipper","Consignee","Notify Party"):
                                score += (65 if r.x0<a.x1 else 0) + (45 if w<120 else 0)
                        if msc_dense:
                            if r.y0 < H*.075 or r.x0 < W*.025 or r.x1 > W*.975: continue
                            score += abs(r.y0-a.y0)*1.2
                            if g.get("field") in ("Shipper","Consignee","Notify Party"):
                                score += (80 if r.x0<a.x1 else 0) + (30 if w<120 else 0)
                        if meratus_bl:
                            # Keep cards in the visible form, and prefer the right of addresses.
                            score += abs(r.y0-a.y0)*.6
                            if g.get('field') in ('Shipper','Consignee','Notify Party'):
                                score += (65 if r.x0<a.x1 else 0) + (45 if w<140 else 0)
                        choices.append((score,r,lines,font,lead))
        if choices:
            if evergreen_dense:
                # Rank actual connector feasibility ahead of whitespace preference.
                def line_rank(c):
                    _,r,*_=c; u,v=_endpoints(a,r)
                    hit=any(_segment_hits_rect(u,v,q.rect) for q in placed)
                    hit=hit or any(_segment_hits_rect(u,v,q) for q in anchors if not q.intersects(a))
                    return c[0]+(500 if hit else 0)+max(0,abs(u-v)-45)*5
                choices=sorted(choices,key=lambda c:c[0])[:240]
                _,r,lines,font,lead=min(choices,key=line_rank)
            else:
                _,r,lines,font,lead=min(choices,key=lambda c:c[0])
            placed.append(Callout(g,r,lines,a,False,font,lead))
        else:pending.append((g,a))
    # Compact numbered overflow notes, no long crossing connectors.
    y=H+12; x=8; row_h=0; w=(W-32)/3
    for g,a in pending:
        lines=wrap_lines(g.get('text',''),w,size=6);lead=7.65;h=BODY_BASELINE+len(lines)*lead+4
        if x+w>W-7:x=8;y+=row_h+6;row_h=0
        r=fitz.Rect(x,y,x+w,y+h);placed.append(Callout(g,r,lines,a,True,6,lead));x+=w+8;row_h=max(row_h,h)
    return placed,max(H,y+row_h+8 if pending else H)


def _base_layout_callouts(page, groups: list[dict], *, cancel_check=None, protected_marks=()):
    """Returns placements and safe page height; never cover existing text.

    Reading order follows existing correction IDs without renumbering source findings.
    This avoids inverted numbering such as #02 above #01 on crowded pages.
    """
    if len(groups)>1 and all(g.get('profile') == 'waybill_evergreen' for g in groups):
        return _maersk_dense_layout(page, groups, protected_marks, cancel_check, evergreen_dense=True)
    if groups and all(g.get('profile') == 'waybill_msc' for g in groups):
        from docmatch_app.carriers.msc.msc_form import is_msc_type3
        if page.number != 0 or not is_msc_type3(page) or len(groups)>5:
            return _maersk_dense_layout(page, groups, protected_marks, cancel_check, msc_dense=True)
    if len(groups)>1 and page.number == 0 and all(g.get('profile') == 'waybill_meratus' for g in groups):
        from docmatch_app.core.comparison.waybill_rules import meratus_layout
        try:
            variant = meratus_layout(page)
        except ValueError:
            variant = None
        if variant == 'bl':
            return _maersk_dense_layout(page, groups, protected_marks, cancel_check, meratus_bl=True)
    if len(groups)>1 and all(g.get('profile') == 'waybill_maersk' for g in groups):
        return _maersk_dense_layout(page, groups, protected_marks, cancel_check)
    if groups and all(g.get('profile') == 'waybill_anl' for g in groups):
        legacy, height = _legacy_anl_layout(page, groups, cancel_check=cancel_check)
        addresses = [p for p in legacy if p.group.get('field') in ('Shipper', 'Consignee', 'Notify Party')]
        # Prefer the original geometry; only use adaptive layout when a dense
        # document displaces a note outside its address area or original page.
        if (len(legacy) == len(groups) and not any(p.overflow for p in legacy)
                and (page.number != 0 or all(p.rect.y1 <= page.rect.height * .288 + .1 for p in addresses))):
            return legacy, height
    bounds = page.rect
    source_width, source_height = float(bounds.width), float(bounds.height)
    text_boxes = [fitz.Rect(w[:4]) for w in page.get_text('words')]
    msc_records={}
    if page.number==0 and any(g.get('profile')=='waybill_msc' for g in groups):
        from docmatch_app.carriers.msc.msc_form import is_msc_type3, value_words, extract_msc
        if is_msc_type3(page):
            text_boxes=[w['rect'] for w in value_words(page)]
            msc_records=extract_msc(page.parent,{g.get('field') for g in groups})
    # Avoid covering raster logos/stamps (which are absent from the word layer).
    for info in page.get_image_info():
        try:
            text_boxes.append(fitz.Rect(info['bbox']))
        except (KeyError, ValueError, TypeError):
            pass
    word_index = _BoxIndex(text_boxes)
    prepared = []
    evergreen_records = {}
    if any(g.get('profile') == 'waybill_evergreen' for g in groups):
        from docmatch_app.carriers.evergreen.evergreen_form import extract_evergreen, value_words
        evergreen_records = extract_evergreen(page.parent, {g.get('field') for g in groups})
        word_index = _BoxIndex(text_boxes + [w['rect'] for w in value_words(page)])
    anl_records = {}
    if page.number == 0 and any(g.get('profile') == 'waybill_anl' for g in groups):
        from docmatch_app.carriers.anl_cnc_cma.anl_form import extract_anl_form
        fields = {g.get('field') for g in groups} - {'Additional Clauses'}
        anl_records = extract_anl_form(page.parent, fields)
    for group in groups:
        if cancel_check is not None and cancel_check():
            raise InterruptedError('Pembuatan anotasi dibatalkan.')
        visual_group = dict(group)
        anchor = fitz.Rect(group.get('outline') or group.get('anchor')) & bounds
        visual_group['inline_text'] = str(group.get('text', ''))
        lines, width, height, font_size, line_height = _measure_details(visual_group, source_width)
        if anchor.is_empty or anchor.is_infinite:
            anchor = fitz.Rect(20, 20, 40, 34)
        zone, anchor = (_anl_zone_candidates(page, visual_group, anchor, word_index, anl_records)
                        if visual_group.get('profile') == 'waybill_anl' else ([], anchor))
        if visual_group.get('profile') == 'waybill_evergreen':
            zone, anchor = _evergreen_address_candidates(page, visual_group, anchor, word_index, evergreen_records)
        if msc_records and visual_group.get('field') in ('Shipper','Consignee','Notify Party'):
            from docmatch_app.carriers.msc.msc_form import ZONES, _in_zone, value_words
            field=visual_group['field']
            main=[w['rect'] for w in _in_zone(value_words(page),page,ZONES[field]) if w['rect'].x0 < .35*source_width]
            if main:
                anchor=fitz.Rect(main[0])
                for r in main[1:]: anchor |= r
                visual_group['_msc_address_anchor']=tuple(anchor)
                edge_word=max(main,key=lambda r:r.x1)
                visual_group['_msc_leader_y']=(edge_word.y0+edge_word.y1)/2
                # Permit overlay of unselected text, never another correction.
                protected=[fitz.Rect(g.get('outline') or g.get('anchor')) for g in groups if g is not group]
                # Keep the separate email subcolumn visible in the corrected address.
                protected += [w['rect'] for w in _in_zone(value_words(page),page,ZONES[field]) if w['rect'].x0 >= .35*source_width]
                visual_group['_msc_leader_words']=[tuple(r) for r in main]
                candidates=[]
                for cw in (120.,110.,100.,90.,135.,145.,150.):
                    for cf in (6.,5.5,5.1):
                        cl=wrap_lines(visual_group['inline_text'],cw,size=cf)
                        lead=cf*1.2
                        ch=BODY_BASELINE+max(0,len(cl)-1)*lead+4
                        for dx in (4.,8.,12.,20.,30.):
                            for dy in (0.,5.,-8.,-16.,8.,-24.,16.,-32.,24.,32.):
                                x=anchor.x1+dx; y=anchor.y0+dy
                                r=fitz.Rect(x,y,x+cw,y+ch)
                                if y<6 or r.x1>source_width-6 or r.y1>source_height-6: continue
                                if any(r.intersects(q) for q in protected): continue
                                candidates.append(dict(rect=r,score=-2000+dx*4+abs(dy)*2+(6-cf)*60+len(cl)*2,geometry=(cl,cf,lead),anchor=anchor))
                zone=sorted(candidates,key=lambda c:c['score'])[:100]
        elif msc_records and visual_group.get('field') in ('Port of Loading',):
            visual_group['_leader_simple']=True
            zone=_msc_nearby_candidates(page, visual_group, anchor) + zone
        if visual_group.get('profile') == 'waybill_maersk' and page.number == 0 and visual_group.get('field') == 'Notify Party':
            # Prefer the blank routing cell above the address or the blank
            # receipt/delivery cells below it; never cover printed values.
            zone += _zone_card_candidates(visual_group, anchor, anchor, word_index,
                [fitz.Rect(.51*source_width, .135*source_height, .98*source_width, .165*source_height),
                 fitz.Rect(.51*source_width, .245*source_height, .98*source_width, .298*source_height)], base_score=-700)
        prepared.append({
            'group': visual_group,
            'anchor': anchor,
            'lines': lines,
            'width': width,
            'height': height,
            'font_size': font_size,
            'line_height': line_height,
            'numbers': tuple(group.get('numbers') or ()),
            'candidates': (zone + _one_address_candidates(page, visual_group, anchor, word_index) +
                           _collect_candidates(anchor, width, height, source_width, source_height, word_index)),
        })
    prepared.sort(key=lambda item: (
        min(item['numbers']) if item['numbers'] else 10**9,
        item['anchor'].y0,
        item['anchor'].x0,
        str(item['group'].get('field', '')).casefold(),
    ))

    states = [{
        'score': 0.0,
        'placements': [],
        'overflow_y': source_height + 22.0,
        'last_y0': -10**9,
    }]
    family = any(g.get('profile') == 'waybill_anl' for g in groups)
    beam_width = 72 if family else 18
    for item in prepared:
        new_states = []
        for state in states:
            occupied = _BoxIndex(c.rect for c in state['placements'])
            placed_any = False
            previous = state['placements'][-1].rect if state['placements'] else None
            candidates = list(item['candidates'])
            if previous is not None and not family:
                # Try an aligned stack with a consistent gap before accepting
                # more distant whitespace. Never cover the underlying PDF.
                for x in (previous.x0, max(6., min(item['anchor'].x1 + 3., source_width-item['width']-6.))):
                    for y in (previous.y1 + CARD_GAP, max(previous.y1 + CARD_GAP, item['anchor'].y0)):
                        r = fitz.Rect(x, y, x+item['width'], y+item['height'])
                        if r.x0 >= 6 and r.x1 <= source_width-6 and r.y1 <= source_height-6 and not word_index.intersects(r, pad=1.5):
                            candidates.append({'rect': r, 'score': abs(y-item['anchor'].y0)*2 + max(0.,x-item['anchor'].x1)*.55 + (0 if x >= item['anchor'].x1 else 500)})
            for cand in candidates:
                rect = cand['rect']
                if previous is not None and rect.y0 < previous.y0 + CARD_GAP:
                    continue
                if occupied.intersects(rect, pad=CARD_GAP):
                    continue
                alignment = 0.0
                if previous is not None:
                    alignment = abs(rect.x0-previous.x0)*(.08 if family else .45)
                    # Prefer compact, aligned cards but keep near-anchor placement.
                    alignment += max(0., rect.y0-previous.y1-CARD_GAP)*.12
                    if rect.y0 < previous.y1 + CARD_GAP:
                        alignment += 35.0
                placed_any = True
                chosen_lines, chosen_font, chosen_leading = cand.get('geometry', (item['lines'], item['font_size'], item['line_height']))
                new_states.append({
                    'score': state['score'] + cand['score'] + alignment + (3.5 * _distance_to_rect(cand.get('anchor', item['anchor']), rect) if family else 0),
                    'placements': state['placements'] + [Callout(
                        item['group'], rect, chosen_lines, cand.get('anchor', item['anchor']),
                        False, chosen_font, chosen_leading)],
                    'overflow_y': state['overflow_y'],
                    'last_y0': rect.y0,
                })
            if placed_any:
                continue
            rect = _overflow_rect(item['anchor'], item['width'], item['height'],
                                  source_width, source_height, occupied,
                                  next_y=state['overflow_y'],
                                  last_y=state['last_y0'])
            overflow_penalty = 1800.0 + max(0.0, rect.y0 - source_height) * 0.2
            new_states.append({
                'score': state['score'] + overflow_penalty,
                'placements': state['placements'] + [Callout(
                    item['group'], rect, item['lines'], item['anchor'],
                    True, item['font_size'], item['line_height'])],
                'overflow_y': rect.y1 + 10.0,
                'last_y0': rect.y0,
            })
        if not new_states:
            break
        new_states.sort(key=lambda state: (state['score'],
                                           state['placements'][-1].rect.y0,
                                           state['placements'][-1].rect.x0))
        if family:
            # Preserve alternative corridors so a long first address does not
            # consume the only viable space for the next two notes.
            diverse = {}
            for state in new_states:
                r=state['placements'][-1].rect
                key=(round(r.x0/20),round(r.y0/12),round(r.y1/12),round(r.x1/20))
                diverse.setdefault(key,state)
            states=list(diverse.values())[:beam_width]
        else:
            states = new_states[:beam_width]
    best = min(states, key=lambda state: (state['score'], len([p for p in state['placements'] if p.overflow]))) if states else {
        'placements': [], 'overflow_y': source_height + 22.0
    }
    extra_y = best.get('overflow_y', source_height + 22.0)
    placed = best.get('placements', [])
    page_height = max(source_height, extra_y + 9 if extra_y > source_height + 22 else source_height)
    return placed, page_height


ADDRESS_FIELDS = ('Shipper', 'Consignee', 'Notify Party')


def _prefer_right_addresses(page, placements, protected_marks=(), cancel_check=None):
    """Refine automatic cards across all carrier layouts; manual overrides run later."""
    bounds = page.rect
    addresses = sorted((p for p in placements if p.group.get('field') in ADDRESS_FIELDS),
                       key=lambda p: (-p.anchor.x1, -len(str(p.group.get("text",""))), ADDRESS_FIELDS.index(p.group['field'])))
    ink_boxes=[fitz.Rect(w[:4]) for w in page.get_text('words')]
    if any(p.group.get('_msc_address_anchor') for p in placements):
        from docmatch_app.carriers.msc.msc_form import value_words
        ink_boxes.extend(fitz.Rect(w['rect']) for w in value_words(page))
    ink = _BoxIndex(ink_boxes)
    protected = _BoxIndex([p.anchor for p in placements] + list(protected_marks))
    reserved = []
    for p in addresses:
        if cancel_check and cancel_check():
            raise InterruptedError('Cancelled')
        a = fitz.Rect(p.anchor) & bounds
        if a.is_empty or a.is_infinite:
            continue
        # Preserve already adjacent cards and their geometry.
        if (not p.overflow and p.rect.x0 >= a.x1 and p.rect.x0-a.x1 <= 16
                and min(p.rect.y1,a.y1)-max(p.rect.y0,a.y0)>1):
            if not protected.intersects(p.rect,1) and (p.group.get('profile') or not ink.intersects(p.rect,1)) and not any(p.rect.intersects(q.rect + (-3,-3,3,3)) for q in reserved):
                p.group=dict(p.group, _right_address=True)
                reserved.append(p)
                continue
        occupied = _BoxIndex(q.rect for q in reserved)
        title = f"{marker_label(p.group.get('numbers') or [])}  {p.group['field']}"
        minimum = max(76., fitz.get_text_length(title,fontname=BOLD,fontsize=TITLE_SIZE)+2*BOX_PADDING)
        choices=[]
        available=bounds.x1-a.x1-10
        # Wider cards can preserve the address row when matched values block
        # the space below it. Try these before drifting into the header.
        widths = (p.rect.width,160.,140.,120.,105.,90.,76.)
        if p.group.get('_msc_address_anchor'):
            widths += (180.,200.,220.)
        for w in dict.fromkeys(min(available,w) for w in widths):
            if w<minimum: continue
            for font in (FONT_SIZE,5.5,MIN_FONT_SIZE):
                text=str(p.group.get('text',''))
                variants=[(text,0)]
                if p.group.get('_msc_address_anchor'):
                    variants.append((' '.join(text.splitlines()),35))
                for display_text,reflow_penalty in variants:
                    lines=wrap_lines(display_text,w,size=font)
                    lead=font*1.275
                    h=BODY_BASELINE+len(lines)*lead+4
                    for dx in ((3.,5.,8.,12.,18.,25.,35.,45.,50.) if not p.group.get('profile') else (3.,5.,8.,12.)):
                        x=a.x1+dx
                        for dy in (0.,-4.,4.,-8.,8.,-16.,16.,-24.,24.,-36.,36.,-48.,48.):
                            y=max(bounds.y0+6,min(a.y0+dy,bounds.y1-h-6))
                            r=fitz.Rect(x,y,x+w,y+h)
                            if not bounds.contains(r) or r.x1>bounds.x1-6: continue
                            if min(r.y1,a.y1)-max(r.y0,a.y0)<2: continue
                            if protected.intersects(r,2) or occupied.intersects(r,4):continue
                            # Keep a horizontal connector clear of other correction cards/values.
                            yy=(max(a.y0,r.y0)+min(a.y1,r.y1))/2
                            corridor=fitz.Rect(a.x1+.1,yy-.5,r.x0-.1,yy+.5)
                            if occupied.intersects(corridor,0) or protected.intersects(corridor,0):continue
                            score=dx*12+abs(y-a.y0)*3+(FONT_SIZE-font)*45+len(lines)*2+((18 if p.group.get('profile') else 1200) if ink.intersects(r,1) else 0)
                            if p.group.get('_msc_address_anchor'):
                                # Prefer a card aligned with its own main address, not
                                # a taller card that rises into the document header.
                                score += max(0,a.y0-10-y)*20 + max(0,w-160)*.15 + reflow_penalty
                            choices.append((score,r,lines,font,lead))
        if choices:
            _,p.rect,p.lines,p.font_size,p.line_height=min(choices,key=lambda c:c[0])
            p.overflow=False
            p.group=dict(p.group, _right_address=True)
        # If no safe right slot exists, retain the old card only if it does
        # not conflict with an already reserved address.
        if not p.overflow and not protected.intersects(p.rect,1) and not any(p.rect.intersects(q.rect) for q in reserved):
            reserved.append(p)
    # Address cards own their local space. Rehouse displaced non-address
    # cards (and any address without a safe slot) rather than moving the
    # reserved addresses down the page.
    corridors=[]
    for p in reserved:
        if not p.group.get('_right_address'): continue
        a,r=p.anchor,p.rect
        y=(max(a.y0,r.y0)+min(a.y1,r.y1))/2
        if r.x0>a.x1: corridors.append(fitz.Rect(a.x1,y-1,r.x0,y+1))
    fixed=list(reserved)
    remaining=[p for p in placements if not any(p is q for q in fixed)]
    displaced=[]
    for p in remaining:
        if ((p.overflow and p.group.get("field") in ADDRESS_FIELDS)
                or protected.intersects(p.rect,1)
                or (p.group.get('profile')=='waybill_msc' and _distance_to_rect(p.anchor,p.rect)>_leader_distance_limit(p.group))
                or any(p.rect.intersects(q.rect + (-3,-3,3,3)) for q in fixed)
                or any(p.rect.intersects(r) for r in corridors)):
            displaced.append(p)
        else:
            fixed.append(p)
    displaced.sort(key=lambda p: (p.group.get("field") not in ADDRESS_FIELDS, p.anchor.y0))
    for p in displaced:
        if cancel_check and cancel_check(): raise InterruptedError('Cancelled')
        occupied=_BoxIndex([q.rect for q in fixed]+corridors)
        a=p.anchor; choices=[]
        for w in dict.fromkeys((p.rect.width,105.,120.,150.,180.)):
            if w>bounds.width-16: continue
            title=f"{marker_label(p.group.get('numbers') or [])}  {p.group.get('field','')}"
            if fitz.get_text_length(title,fontname=BOLD,fontsize=TITLE_SIZE)>w-2*BOX_PADDING: continue
            for font in (6.,5.5,MIN_FONT_SIZE):
                lines=wrap_lines(p.group.get('text',''),w,size=font); lead=font*1.275
                h=BODY_BASELINE+len(lines)*lead+4
                for x in (a.x1+4,a.x0-w-4,a.x0,*range(8,int(bounds.width-w),24)):
                    for y in (a.y0,a.y1+4,a.y0-h-4,*range(8,int(bounds.height-h),24)):
                        r=fitz.Rect(x,y,x+w,y+h)
                        if not bounds.contains(r) or protected.intersects(r,2) or occupied.intersects(r,4):continue
                        score=3*_distance_to_rect(a,r)+abs(y-a.y0)*.5+(6-font)*45+((400 if p.group.get('profile')=='waybill_msc' else 100) if ink.intersects(r,1) else 0)
                        choices.append((score,r,lines,font,lead))
        if choices:
            _,p.rect,p.lines,p.font_size,p.line_height=min(choices,key=lambda c:c[0]);p.overflow=False
        else:
            y=max([bounds.y1+12]+[q.rect.y1+8 for q in fixed]);w=min(168.,bounds.width-16)
            p.lines=wrap_lines(p.group.get('text',''),w,size=6);p.font_size=6;p.line_height=7.65
            p.rect=fitz.Rect(8,y,8+w,y+BODY_BASELINE+len(p.lines)*7.65+4);p.overflow=True
        fixed.append(p)
    return placements


def _one_dense_layout(page, groups, protected_marks=(), cancel_check=None):
    """Reserve ONE address space first, then place each remaining field locally.

    Protect native value words and selected marks, not a giant envelope spanning
    distant continuation fragments. Never impose a global vertical stack.
    """
    W,H=page.rect.width,page.rect.height
    words=[fitz.Rect(w[:4]) for w in page.get_text('words')]
    images=[fitz.Rect(i['bbox']) for i in page.get_image_info()]
    from docmatch_app.core.comparison.waybill_rules import ONE_CELLS
    entries=[]; hard=list(protected_marks)+images
    values=[fitz.Rect(sp["bbox"]) for bl in page.get_text("dict")["blocks"] for ln in bl.get("lines",[]) for sp in ln["spans"] if sp["size"]>=8 and sp["text"].strip()]
    for group in groups:
        g=dict(group,_one_dense=True)
        a=fitz.Rect(g.get('outline') or g['anchor']) & page.rect
        fragments=[fitz.Rect(r)&page.rect for r in g.get('rectangles',[]) if not fitz.Rect(r).is_empty] or [a]
        hard.extend(fragments)
        if g.get('field') in ADDRESS_FIELDS and page.number==0:
            _,x0,y0,x1,y1=ONE_CELLS[g['field']][0]
            region=fitz.Rect(x0*W,y0*H,x1*W,y1*H)
            local=[r for r in words if region.contains((r.tl+r.br)*.5)]
            if local:
                a=fitz.Rect(local[0])
                for r in local[1:]: a|=r
                hard.extend(local)
                g['_right_address']=True
        elif g.get('field') in ADDRESS_FIELDS:
            # Continuation: extend to the full printed row, not just a diff glyph.
            local=[r for r in words if any(r.y0<f.y1 and r.y1>f.y0 and r.x0>=.32*W and r.x1<=.72*W for f in fragments)]
            if local:
                a=fitz.Rect(local[0])
                for r in local[1:]:a|=r
                hard.extend(local)
            g['_right_address']=True
        elif len(fragments)>1:
            # A local leader can target a single changed row instead of a large
            # bounding rectangle that also spans other corrected fields.
            a=fitz.Rect(fragments[0])
            for r in fragments[1:]:
                if abs(r.y0-a.y0)<12 and _distance_to_rect(a,r)<26:a|=r
        if a.is_empty:a=fitz.Rect(15,15,25,25)
        hard.append(a); entries.append((g,a,fragments))
    protected=_BoxIndex(hard+values); ink=_BoxIndex(words+images)
    placed=[]; leaders=[]; corridors=[]; pending=[]
    # The longest address gets its own slot before cargo/booking notes.
    entries.sort(key=lambda ga:(0 if ga[0].get("field") in ADDRESS_FIELDS else 2 if ga[0].get("field")=="Cargo Description" else 1,ga[1].y0,ga[1].x0))
    for g,a,fragments in entries:
        if cancel_check and cancel_check():raise InterruptedError('Cancelled')
        address=g.get('field') in ADDRESS_FIELDS
        occupied=_BoxIndex([p.rect for p in placed]+corridors)
        title=f"{marker_label(g.get('numbers') or [])}  {g.get('field','')}"
        minw=max(78.,fitz.get_text_length(title,fontname=BOLD,fontsize=TITLE_SIZE)+2*BOX_PADDING)
        widths=list(dict.fromkeys([min(.57*W-a.x1-4,155.),min(W-a.x1-9,180.),78.,95.,120.,160.,200.]))
        choices=[]
        # For long field changes, use the closest corrected fragment as a possible
        # line origin instead of always starting at the first changed word.
        targets=[a] if address else [a]+[r for r in fragments if not r.is_empty][:32]
        for w in widths:
            if w<minw or w>W-16:continue
            for font in (6.,5.1):
                lines=wrap_lines(g.get('text',''),w,size=font);lead=font*1.275
                h=BODY_BASELINE+max(0,len(lines)-1)*lead+4
                if h>H-16:continue
                near_values=[v for v in values if _distance_to_rect(a,v)<45]
                xs=[a.x1+3,a.x1+6,a.x1+12,a.x0-w-4,a.x0,a.x1-w,.57*W-w-3,.57*W+3,W-w-12,*range(12,int(W-w),24)]
                if g.get('field') in ('Vessel / Voyage','Port of Discharge','Vessel','Voyage Number'):
                    xs += [x for v in near_values for x in (v.x1+2.2,v.x0-w-2.2)]
                ys=[a.y0,a.y1+2,a.y1+4,a.y0-h-2,a.y0-h-4,a.y1-h,*(a.y0+dy for dy in range(-120,169,8)),*range(40,int(H-h),24)]
                if g.get('field') in ('Vessel / Voyage','Port of Discharge','Vessel','Voyage Number'):
                    ys += [y for v in near_values for y in (v.y1+2.2,v.y0-h-2.2)]
                seen=set()
                for x in xs:
                    x=max(8,min(x,W-w-8))
                    for y in ys:
                        y=max(32,min(y,H-h-8)); k=(round(x,1),round(y,1))
                        if k in seen:continue
                        seen.add(k);r=fitz.Rect(x,y,x+w,y+h)
                        if protected.intersects(r,1.5) or occupied.intersects(r,3):continue
                        u,v=_endpoints(a,r); dist=abs(u-v)
                        # Keep the card and connector near the actual field.
                        overlap=ink.intersects(r,.6)
                        score=dist*5+abs(y-a.y0)*.35+(6-font)*35+len(lines)*1.6+w*.18+(170 if overlap else 0)
                        if g.get('field')=='Booking Number':
                            score+= (200 if r.y0<a.y1 else 0)+(120 if r.x0<.57*W else 0)
                        if g.get('field') in ('Gross Weight','Gross Measurement'):
                            score+=abs((r.x0+r.x1)/2-(a.x0+a.x1)/2)*2.5
                        if address:
                            right=r.x0>=a.x1 and min(r.y1,a.y1)>max(r.y0,a.y0)
                            score+= (0 if right else 2500) + (max(0,r.x0-a.x1-12)*4 if right else 0) + h*2 + abs(y-a.y0)*1.3
                            if page.number==0 and r.x1>.57*W:score+=60
                        choices.append((score,r,lines,font,lead,u,v))
        # Prefer an actually usable line, with a small elbow as a second option.
        # Store the selected route so export does not choose a different one.
        best=None
        for score,r,lines,font,lead,_,_ in sorted(choices,key=lambda c:c[0])[:500]:
            if best and score>best[0]+100:break
            for target in targets:
                u,v=_endpoints(target,r)
                routes=[[u,v]]
                for mid in (fitz.Point(u.x,v.y),fitz.Point(v.x,u.y)):
                    if abs(u-mid)>.1 and abs(mid-v)>.1:routes.append([u,mid,v])
                for route in routes:
                    segs=list(zip(route,route[1:]))
                    if any(_segment_hits_rect(x,y,c.rect) for x,y in segs for c in placed):continue
                    if any(_segments_cross(x,y,c,d) for x,y in segs for c,d in leaders):continue
                    if any(_segment_hits_rect(x,y,c) for x,y in segs for c in hard if not c.intersects(target) and c!=target):continue
                    length=sum(abs(x-y) for x,y in segs)
                    # Penalize crossing even uncorrected words. Avoid a line that
                    # starts inside a neighboring value or runs across the note.
                    hits=sum(_segment_hits_rect(x,y,c) for x,y in segs for c in values if not c.intersects(target))
                    rank=score+length*1.5+hits*65+(len(route)-2)*8
                    if best is None or rank<best[0]:best=(rank,r,lines,font,lead,target,route)
                if best and best[0]<=score+8:break
        if best:
            _,r,lines,font,lead,target,route=best
            g['_one_route']=[tuple(p) for p in route];g['_one_route_rect']=tuple(r)
            placed.append(Callout(g,r,lines,target,False,font,lead));leaders.extend(zip(route,route[1:]))
            for u,v in zip(route,route[1:]):
                corridors.append(fitz.Rect(min(u.x,v.x)-1,min(u.y,v.y)-1,max(u.x,v.x)+1,max(u.y,v.y)+1))
        elif choices:
            _,r,lines,font,lead,_,_=min(choices,key=lambda c:c[0]);placed.append(Callout(g,r,lines,a,False,font,lead))
        else:pending.append((g,a))
    y=H+12
    for g,a in pending:
        w=min(180.,W-16);lines=wrap_lines(g.get('text',''),w,size=6);lead=7.65
        r=fitz.Rect(8,y,8+w,y+BODY_BASELINE+len(lines)*lead+4)
        placed.append(Callout(g,r,lines,a,True,6,lead));y=r.y1+8
    return placed,max(H,y if pending else H)


def _meratus_side_layout(page, groups, cancel_check=None):
    """Keep the original form untouched; numbered notes occupy a right rail."""
    W,H=page.rect.width,page.rect.height
    width=180.
    y=12.
    placements=[]
    for g in sorted(groups,key=lambda g:(fitz.Rect(g.get('outline') or g['anchor']).y0,
                                         fitz.Rect(g.get('outline') or g['anchor']).x0)):
        if cancel_check and cancel_check(): raise InterruptedError('Cancelled')
        anchor=fitz.Rect(g.get('outline') or g['anchor']) & page.rect
        font=7.; lead=font*1.275
        lines=wrap_lines(str(g.get('text','')),width,size=font)
        h=BODY_BASELINE+len(lines)*lead+5
        rect=fitz.Rect(W+12,y,W+12+width,y+h)
        placements.append(Callout(dict(g,_draft_leader='elbow',_meratus_side=True),rect,lines,anchor,False,font,lead))
        y=rect.y1+6
    return placements,max(H,y+6)



def _meratus_geometry(page, group, marks):
    from docmatch_app.annotations.selective_strikes import strike_rects
    import re
    g=dict(group)
    precise=strike_rects(page,g.get('strike_pairs',[]),marks,meratus=True)
    field=g.get('field','').casefold()
    ws=page.get_text('words')
    if field=='container count':
        hits=[w for w in ws if re.fullmatch(r'\d+[xX]\d+',w[4])]
        if len(hits)==1:
            w=hits[0]; r=fitz.Rect(w[:4]); token=re.match(r'\d+',w[4]).group()
            r.x1=r.x0+r.width*len(token)/len(w[4])
            precise=[r]
    if field=='quantity':
        hits=[w for w in ws if w[4].isdigit() and any(v[4].upper() in ('PIECES','PCS') and abs(v[1]-w[1])<3 and 0<=v[0]-w[2]<12 for v in ws)]
        if len(hits)==1: precise=[fitz.Rect(hits[0][:4])]
    if field=='cargo description':
        hits=[w for w in ws if w[4].upper()=='TIRES' and any(v[4].upper()=='BRAND' and abs(v[1]-w[1])<3 and 0<=w[0]-v[2]<12 for v in ws)]
        if len(hits)==1:
            g['anchor']=fitz.Rect(hits[0][:4])
            reference=re.search(r'(?i)\\b(BRIDGESTONE\\s+BRAND\\s+[^\\n]*?TIRES)\\b',str(g.get('text','')))
            if reference and not g.get('manual_note'):
                g['text']=reference.group(1)
                line=[w for w in ws if abs(w[1]-hits[0][1])<3 and w[0]<=hits[0][0] and w[0]>=hits[0][0]-150]
                import difflib
                old=[w[4].casefold() for w in line]
                new=reference.group(1).casefold().split()
                precise=[fitz.Rect(line[j][:4]) for tag,i,k,_,_ in difflib.SequenceMatcher(None,old,new).get_opcodes() if tag in ('replace','delete') for j in range(i,k)]
            else:
                precise=[r for r in precise if abs(fitz.Rect(r).y0-hits[0][1])<3]
    if precise:
        g['anchor']=fitz.Rect(precise[0])
    g['_meratus_precise']=precise
    return g


def _meratus_local_layout(page, groups, cancel_check=None, protected_marks=()):
    W,H=page.rect.width,page.rect.height
    words=[fitz.Rect(w[:4]) for w in page.get_text("words")]
    from docmatch_app.carriers.meratus.meratus_visual import is_visual_meratus, words as meratus_words
    if is_visual_meratus(page):
        words.extend(fitz.Rect(w["rect"]) for w in meratus_words(page))
    anchors=[fitz.Rect(g["anchor"]) & page.rect for g in groups]
    ink=_BoxIndex(words+anchors+list(protected_marks))
    placed=[]; leaders=[]
    for g,a in sorted(zip(groups,anchors),key=lambda pair:(0 if pair[0].get('field','').casefold()=='container count' else 1 if pair[0].get('field','').casefold()=='quantity' else 2,pair[1].y0,pair[1].x0)):
        if cancel_check and cancel_check(): raise InterruptedError("Cancelled")
        occupied=_BoxIndex(q.rect for q in placed)
        candidates=[]
        for w in (100.,120.,145.,170.,195.,220.):
            font=7.; lead=font*1.275
            if fitz.get_text_length(str(g.get("field","")),fontname=BOLD,fontsize=TITLE_SIZE)+30>w: continue
            lines=wrap_lines(str(g.get("text","")),w,size=font)
            h=BODY_BASELINE+len(lines)*lead+5
            for x in (a.x1+5,a.x0-w-5,a.x0,a.x1-w,*range(6,int(W-w-5),8)):
                for y in (a.y0,a.y1+5,a.y0-h-5,*range(6,max(7,int(H-h-5)),8)):
                    r=fitz.Rect(x,y,x+w,y+h)
                    if r.x0<6 or r.y0<6 or r.x1>W-6 or r.y1>H-6: continue
                    if ink.intersects(r,1) or occupied.intersects(r,4): continue
                    if any(_segment_hits_rect(u,v,r) for u,v in leaders):continue
                    score=_distance_to_rect(a,r)*4+abs((r.y0+r.y1-a.y0-a.y1)/2)+len(lines)*10
                    candidates.append((score,r,lines,font,lead))
        hard=[q.rect for q in placed]+[r for r in anchors if r!=a and not r.intersects(a)]
        text=[r for r in words if not r.intersects(a)]
        chosen=None
        for _,r,lines,font,lead in sorted(candidates,key=lambda c:c[0])[:80]:
            q=Callout(dict(g,_meratus_local=True),r,lines,a,False,font,lead)
            path=_meratus_variant_route(q,hard+text,leaders)
            if path:
                chosen=q;break
        if chosen is None:
            for _,r,lines,font,lead in sorted(candidates,key=lambda c:c[0])[:80]:
                q=Callout(dict(g,_meratus_local=True),r,lines,a,False,font,lead)
                path=_meratus_variant_route(q,hard,leaders)
                if path:chosen=q;break
        if chosen is None:
            if not candidates: raise ValueError("Meratus: ruang catatan tidak cukup pada halaman asli.")
            _,r,lines,font,lead=min(candidates,key=lambda c:c[0])
            chosen=Callout(dict(g,_meratus_local=True),r,lines,a,False,font,lead)
            path=[]
        chosen.group['_meratus_route']=[list(pt) for pt in path]
        leaders.extend(zip(path,path[1:]))
        placed.append(chosen)
    return placed,H


def layout_callouts(page, groups: list[dict], *, cancel_check=None, protected_marks=()):
    if groups and all(g.get("profile")=="waybill_meratus" for g in groups):
        return _meratus_local_layout(page,groups,cancel_check,protected_marks)
    if len(groups)>=3 and all(g.get("profile")=="waybill_one" for g in groups):
        return _one_dense_layout(page,groups,protected_marks,cancel_check)
    placements,height=_base_layout_callouts(page,groups,cancel_check=cancel_check,protected_marks=protected_marks)
    # A continuation on another column can make the address envelope cover
    # hundreds of points of otherwise usable whitespace. Protect its actual
    # printed fragments rather than the empty interior of that envelope.
    original_protection=[]
    evg_groups=[g for g in groups if g.get('profile')=='waybill_evergreen' and g.get('field') in ADDRESS_FIELDS]
    evg_records={}
    if evg_groups:
        from docmatch_app.carriers.evergreen.evergreen_form import extract_evergreen
        evg_records=extract_evergreen(page.parent,{g['field'] for g in evg_groups})
    for g in groups:
        a=fitz.Rect(g.get('outline') or g['anchor'])
        words=[fitz.Rect(w['rect']) for w in evg_records.get(g.get('field'),{}).get('words',[]) if w['page']==page.number] if g.get('profile')=='waybill_evergreen' else []
        if words and (a.height>100 or a.width>page.rect.width*.55):
            original_protection.extend(words)
        else: original_protection.append(a)
    placements=_prefer_right_addresses(page,placements,list(protected_marks)+original_protection,cancel_check)
    return placements,max([page.rect.height]+[p.rect.y1+8 for p in placements if p.overflow or p.rect.y1>page.rect.height])


def _endpoints(anchor: fitz.Rect, box: fitz.Rect):
    # Connector starts from centre of the nearest side, not across whole field.
    ax = (anchor.x0+anchor.x1)/2
    ay = (anchor.y0+anchor.y1)/2
    bx = max(box.x0,min(ax,box.x1))
    by = max(box.y0,min(ay,box.y1))
    px = max(anchor.x0,min(bx,anchor.x1))
    py = max(anchor.y0,min(by,anchor.y1))
    if (px,py)==(bx,by):
        if box.x0 >= anchor.x1:
            px,py=anchor.x1,ay
            bx,by=box.x0,max(box.y0,min(ay,box.y1))
        else:
            px,py=anchor.x0,ay
            bx,by=box.x1,max(box.y0,min(ay,box.y1))
    return fitz.Point(px,py),fitz.Point(bx,by)


def _segments_cross(a,b,c,d):
    def orient(p,q,r):
        return (q.x-p.x)*(r.y-p.y)-(q.y-p.y)*(r.x-p.x)
    return orient(a,b,c)*orient(a,b,d)<0 and orient(c,d,a)*orient(c,d,b)<0


def _segment_hits_rect(a,b,r):
    # Liang-Barsky clip; touching a printed character is also unsafe.
    lo,hi=0.,1.
    for p,q in ((-(b.x-a.x),a.x-r.x0),(b.x-a.x,r.x1-a.x),
                (-(b.y-a.y),a.y-r.y0),(b.y-a.y,r.y1-a.y)):
        if abs(p)<1e-9:
            if q<0: return False
        elif p<0: lo=max(lo,q/p)
        else: hi=min(hi,q/p)
        if lo>hi: return False
    return True


def _segments_conflict(a,b,c,d):
    """Crossings, overlapping collinear segments and T-junctions are ambiguous."""
    if _segments_cross(a,b,c,d):
        return True
    def on(p,u,v):
        cross=(v.x-u.x)*(p.y-u.y)-(v.y-u.y)*(p.x-u.x)
        return abs(cross)<1e-5 and min(u.x,v.x)-1e-5<=p.x<=max(u.x,v.x)+1e-5 and min(u.y,v.y)-1e-5<=p.y<=max(u.y,v.y)+1e-5
    return any(on(p,u,v) for p,u,v in ((a,c,d),(b,c,d),(c,a,b),(d,a,b)))


def _safe_leader(path, obstacles, leaders):
    return len(path)>=2 and all(abs(u-v)>.1 and
        not any(_segment_hits_rect(u,v,r) for r in obstacles) and
        not any(_segments_conflict(u,v,c,d) for c,d in leaders)
        for u,v in zip(path,path[1:]))


def _leader_geometry_safe(path,anchor,box,obstacles,leaders):
    if not _safe_leader(path,obstacles,leaders):return False
    # Only touch source and destination at their endpoints.
    for i,(u,v) in enumerate(zip(path,path[1:])):
        uu=u+(v-u)*.01 if i==0 else u
        vv=v+(u-v)*.01 if i==len(path)-2 else v
        if _segment_hits_rect(uu,v,anchor) or _segment_hits_rect(u,vv,box):return False
    return True


def _leader_path(placement, obstacles, leaders):
    """Short safe connector, then alternative ports/elbows; never force a crossing."""
    anchor,box=placement.anchor,placement.rect
    a,b=_endpoints(anchor,box)
    def safe(path):
        return _leader_geometry_safe(path,anchor,box,obstacles,leaders)
    preferred=[]
    if placement.group.get('_one_route') and tuple(box)==tuple(placement.group.get('_one_route_rect',())):
        preferred.append([fitz.Point(p) for p in placement.group['_one_route']])
    if box.x0>=anchor.x1 and min(anchor.y1,box.y1)>max(anchor.y0,box.y0):
        y=(max(anchor.y0,box.y0)+min(anchor.y1,box.y1))/2
        preferred.append([fitz.Point(anchor.x1,y),fitz.Point(box.x0,y)])
    for path in preferred:
        if safe(path):return path
    def ports(r):
        return [fitz.Point(x,y) for t in (.15,.5,.85) for x,y in (
            (r.x0,r.y0+r.height*t),(r.x1,r.y0+r.height*t),
            (r.x0+r.width*t,r.y0),(r.x0+r.width*t,r.y1))]
    direct=[[a,b]]+[[u,v] for u in ports(anchor) for v in ports(box)]
    direct=[p for p in direct if abs(p[0]-p[1])>.1 and
        not _segment_hits_rect(p[0]+(p[1]-p[0])*.01,p[1],anchor) and
        not _segment_hits_rect(p[0],p[1]+(p[0]-p[1])*.01,box)]
    def length(p):return sum(abs(u-v) for u,v in zip(p,p[1:]))
    for path in sorted(direct,key=length):
        if safe(path):return path
    elbows=[]
    for u,v in direct:
        for m in (fitz.Point(u.x,v.y),fitz.Point(v.x,u.y)):
            if abs(u-m)>.1 and abs(m-v)>.1:elbows.append([u,m,v])
    for path in sorted(elbows,key=length):
        if safe(path):return path
    return []


MERATUS_LEADER_STYLE = 'hybrid'

def _meratus_variant_route(placement, obstacles, leaders, base=None):
    if base is None:
        base = _leader_path(placement, obstacles, leaders)
    if not base:
        return []
    if placement.group.get("leader_style", MERATUS_LEADER_STYLE) != "curved":
        return base
    # Sample cubic Bezier segments so preview metadata and PDF share geometry.
    a,b=base[0],base[-1]
    delta=b-a
    normal=fitz.Point(-delta.y,delta.x)
    length=abs(delta)
    if length<1:return base
    normal=normal*(1/length)
    for offset in (min(18,length*.25),-min(18,length*.25),min(8,length*.12),-min(8,length*.12)):
        c=a+delta*.33+normal*offset
        d=a+delta*.67+normal*offset
        count=max(8,min(40,int(length/3)))
        path=[a*(1-t)**3+c*(3*(1-t)**2*t)+d*(3*(1-t)*t*t)+b*t**3 for t in (i/count for i in range(count+1))]
        if _leader_geometry_safe(path,placement.anchor,placement.rect,obstacles,leaders):
            return path
    # Safe polyline fallback is preferable to a curve crossing printed content.
    return base


def _paint(page, placement: Callout, marks: list[dict], *, leader_path):
    box, anchor, group = placement.rect,placement.anchor,placement.group
    for a,b in zip(leader_path,leader_path[1:]):
        page.draw_line(a,b,color=RED,width=0.9,overlay=True)
    for r in marks:
        r = fitz.Rect(r) & page.rect
        if r.is_empty or r.is_infinite: continue
        yy = r.y0 + r.height * .54
        page.draw_line((r.x0, yy), (r.x1, yy), color=RED, width=.85, overlay=True)
    page.draw_rect(box,color=RED,fill=PAPER,width=.9,overlay=True)
    n=group.get('numbers') or []
    code=group.get('_meratus_label') or (marker_label(n) if n else '#')
    title=f'{code}  {group.get("field", "Koreksi")}'
    # Header is burgundy, body text bright red.
    page.insert_text((box.x0+BOX_PADDING,box.y0+TITLE_BASELINE),title,fontname=BOLD,fontsize=TITLE_SIZE,color=RED,overlay=True)
    baseline=box.y0+BODY_BASELINE
    for line in placement.lines:
        # Spaces and newlines are preserved in the source, PDF Helvetica will
        # use its standard glyph widths. Uncommon unsupported chars may render
        # with font fallback, but the full Unicode text remains in the popup.
        if line:
            page.insert_text((box.x0+BOX_PADDING,baseline),line,fontname=FONT,
                             fontsize=placement.font_size,color=INK,overlay=True)
        baseline += placement.line_height
    # Text remains vector-selectable, and the complete user note is preserved
    # in DocMatch's note_overrides (editing is available in the OFF view).



def _manual_op_layout(original, operations, existing, initial_height):
    """Place drag-created text additions in one unscrollable right-side box.

    Deletion only strikes selected characters; additions/replacements get a
    vector PDF callout. Do not cover original words or other red callouts.
    """
    width=float(original.rect.width)
    height=float(original.rect.height)
    reserved=_BoxIndex([fitz.Rect(w[:4]) for w in original.get_text('words')])
    occupied=[p.rect for p in existing]
    note_y=max(float(initial_height),height)+12.
    planned=[]
    for op in operations:
        anchor=fitz.Rect(op['anchor'])
        if op['kind']=='delete':
            planned.append((op,None,[],FONT_SIZE,LINE_HEIGHT))
            continue
        lines, box_width, box_height, fontsize, leading=_measure_details(
            {'inline_text':op.get('text','')},width)
        position=None
        def safe(rect):
            return (not reserved.intersects(rect,pad=1.5) and
                    not any(rect.intersects(fitz.Rect(r)+(-3,-3,3,3)) for r in occupied))
        # Right or upper-right beats an arbitrary empty slot below the field.
        for x,y in _right_candidates(anchor,box_width,box_height,width,height):
            r=fitz.Rect(x,y,x+box_width,y+box_height)
            if safe(r):
                position=r
                break
        if position is None:
            attempts=0
            for x,y in _candidate_positions(anchor,box_width,box_height,width,height):
                if attempts>3500:
                    break
                attempts+=1
                x=max(6.,min(x,width-box_width-6))
                y=max(6.,min(y,height-box_height-6))
                r=fitz.Rect(x,y,x+box_width,y+box_height)
                if safe(r):
                    position=r
                    break
        if position is None:
            # Never cover the original PDF merely to fit the extra note.
            position=fitz.Rect(8,note_y,8+box_width,note_y+box_height)
            note_y=position.y1+10
        occupied.append(position)
        planned.append((op,position,lines,fontsize,leading))
    return planned,max(initial_height,note_y+6)


def _paint_manual_operation(page,op,position,lines,fontsize,leading):
    """Non-destructive visible deletion / text insertion on the export copy."""
    if op['kind'] in ('delete','replace'):
        for region in op.get('rects',[]):
            r=fitz.Rect(region)
            # One precise strike for each selected text line, including partial
            # words when raw PDF character geometry is available.
            y=r.y0+r.height*.54
            page.draw_line((r.x0,y),(r.x1,y),color=INK,width=1.05,overlay=True)
    if position is None:
        return
    anchor=fitz.Rect(op['anchor'])
    if _distance_to_rect(anchor,position)<145:
        start,end=_endpoints(anchor,position)
        page.draw_line(start,end,color=RED,width=.65,overlay=True)
    else:
        page.draw_line((anchor.x0,anchor.y1+1),
                       (anchor.x1,anchor.y1+1),color=RED,width=.8,overlay=True)
    page.draw_rect(position,color=RED,width=.75,fill=PAPER,overlay=True)
    label={'insert':'TAMBAHKAN','replace':'GANTI'}.get(op['kind'],'KOREKSI')
    page.insert_text((position.x0+BOX_PADDING,position.y0+TITLE_BASELINE),
                     label,fontname=BOLD,fontsize=TITLE_SIZE,color=RED,overlay=True)
    baseline=position.y0+BODY_BASELINE
    for line in lines:
        if line:
            page.insert_text((position.x0+BOX_PADDING,baseline),line,
                             fontname=FONT,fontsize=fontsize,color=INK,overlay=True)
        baseline+=leading
    # The note is already vector text within ONE red box: do not create an
    # extra PDF sticky-note icon or a second scrollable/popup annotation.




def _apply_manual_layouts(placements, overrides, pno, page_width, page_height):
    if not overrides:
        return placements, page_height
    for placement in placements:
        key = f"{pno}|{placement.group.get('key', '')}"
        data = overrides.get(key)
        if not data:
            continue
        if placement.group.get('_meratus_local'):
            continue
        if placement.group.get('_meratus_side') and data.get('layout_schema') != 'meratus_rail_v2':
            continue
        try:
            x0 = float(data.get('x0'))
            y0 = float(data.get('y0'))
        except (TypeError, ValueError, AttributeError):
            continue
        import math
        if not all(math.isfinite(v) for v in (x0, y0)):
            continue
        rect = fitz.Rect(placement.rect)
        width, height = rect.width, rect.height
        if 'width' in data or 'height' in data:
            try:
                requested_w = float(data.get('width', width))
                requested_h = float(data.get('height', height))
                if not all(math.isfinite(v) for v in (requested_w, requested_h)):
                    raise ValueError('invalid dimensions')
            except (ValueError, TypeError):
                requested_w, requested_h = width, height
            title = f"{marker_label(placement.group.get('numbers') or [])}  {placement.group.get('field', 'Koreksi')}"
            minimum = max(45., fitz.get_text_length(title, fontname=BOLD, fontsize=TITLE_SIZE) + 2*BOX_PADDING)
            width = min(max(minimum, requested_w), page_width-12.)
            height = max(26., requested_h)
            text = str(placement.group.get('text', ''))
            # Preserve explicit newlines and all characters. Prefer normal font;
            # shrink only when needed, then grow height rather than clip text.
            for font in (FONT_SIZE, 5.75, 5.5, MIN_FONT_SIZE):
                lines = wrap_lines(text, width, size=font)
                leading = round(font*1.275, 3)
                required = BODY_BASELINE + len(lines)*leading + 4.
                if required <= height:
                    break
            height = max(height, required)
            placement.lines = lines
            placement.font_size = font
            placement.line_height = leading
        max_x = max(6., float(page_width)-width-6.)
        x0 = min(max(6., x0), max_x)
        max_y = max(float(page_height), rect.y1)-height-6.
        y0 = min(max(6., y0), max(6., max_y))
        candidate = fitz.Rect(x0, y0, x0+width, y0+height)
        if placement.group.get('_meratus_side'):
            rail_left = float(page_width) - 192.
            if (candidate.x0 < rail_left - .01 or candidate.y1 > page_height - 6.
                    or any(candidate.intersects(q.rect) for q in placements if q is not placement)):
                # Restore automatic text metrics if a resize was rejected.
                placement.font_size = 7.
                placement.line_height = 7.*1.275
                placement.lines = wrap_lines(str(placement.group.get('text','')), rect.width, size=7.)
                continue
        placement.rect = candidate
        placement.overflow = False
        page_height = max(page_height, placement.rect.y1 + 8.0)
    return placements, page_height
def write_inline_corrections(source, groups: list[dict], marks: list[dict], target,
                             *, cancel_check=None, layout_target=None, manual_ops=None, manual_layouts=None, match_checks=None, manual_checks=None, preview_only=False, annotation_settings=None, protected_regions=None, layout_cache_dir=None, source_digest=None, page_cache_dir=None):
    """Export on-page leader-line annotations while preserving original PDF.

    `source` is an open fitz.Document (caller retains ownership). Groups follow
    DocMatch's grouped_correction_notes(). Only marks in those groups appear.
    """
    if source is None:
        raise ValueError('Dokumen diperiksa belum tersedia.')
    if source.name and Path(source.name).resolve()==Path(target).resolve():
        raise ValueError('PDF sumber tidak boleh ditimpa.')
    by_page={}
    for group in groups:
        pno=int(group.get('page',-1))
        if 0 <= pno < len(source):
            by_page.setdefault(pno,[]).append(group)
    operations_by_page={}
    for op in validate_operations(manual_ops,source):
        operations_by_page.setdefault(op['page'],[]).append(op)
    mark_map={}
    for mark in marks:
        mark_map.setdefault(int(mark.get('page',-1)), []).append(mark)
    # Placement metadata lets the Qt viewer overlay directly-editable text
    # inside the SAME vector PDF callouts. Coordinates are always PDF points.
    editable_positions = []
    layout_overrides = manual_layouts or {}
    with fitz.open() as output:
        for pno,original in enumerate(source):
            if cancel_check is not None and cancel_check():
                raise InterruptedError('Pembuatan anotasi dibatalkan.')
            selected=by_page.get(pno,[])
            page_marks=mark_map.get(pno,[])
            from docmatch_app.annotations import page_render_cache
            cache_key = None
            if preview_only and page_cache_dir and source_digest:
                cache_key = page_render_cache.page_key(
                    source_digest, source.name, pno, selected, page_marks,
                    operations_by_page.get(pno, []),
                    {k:v for k,v in layout_overrides.items() if str(k).startswith(f'{pno}|')},
                    [m for m in (match_checks or []) if m.get('page') == pno],
                    [m for m in (manual_checks or []) if int(m.get('page', -1)) == pno],
                    annotation_settings, (protected_regions or {}).get(pno,(protected_regions or {}).get(str(pno),[])))
                cached = page_render_cache.restore(page_cache_dir, cache_key, output)
                if cached is not None:
                    editable_positions.extend(cached)
                    continue
            row_start = len(editable_positions)
            if selected and all(g.get('profile')=='waybill_evergreen' for g in selected):
                active_ids={n for g in selected for n in g.get('numbers',[])}
                page_marks=[m for m in page_marks if m.get('id') in active_ids]
            if selected and all(g.get("profile")=="waybill_one" for g in selected):
                active_ids={n for g in selected for n in g.get("numbers",[])}
                page_marks=[m for m in page_marks if m.get("id") in active_ids]
            if selected and all(g.get('profile')=='waybill_meratus' for g in selected):
                selected=[_meratus_geometry(original,g,[m for m in page_marks if m.get('id') in g.get('numbers',[])]) for g in selected]
                for index,g in enumerate(sorted(selected,key=lambda g:(fitz.Rect(g['anchor']).y0,fitz.Rect(g['anchor']).x0)),1):
                    g['_meratus_label']=f'#{index:02d}'
            protection=[fitz.Rect(m['rect']) for m in page_marks + [m for m in (match_checks or []) if m.get('page')==pno]]
            extra_protection=[fitz.Rect(r) for r in (protected_regions or {}).get(pno,(protected_regions or {}).get(str(pno),[]))]
            protection.extend(extra_protection)
            protection.extend(fitz.Rect(r) for g in selected for r in g.get('protected_rects',[]))
            def compute_layout():
                if annotation_settings is not None and selected and (any(g.get("_instance_position_key") for g in selected) or not all(g.get("profile")=="waybill_meratus" for g in selected)):
                    from docmatch_app.annotations.annotation_layout_engine import plan_layout
                    return plan_layout(original,selected,annotation_settings,protection,cancel_check)
                else:
                    return layout_callouts(original,selected,cancel_check=cancel_check,protected_marks=extra_protection if selected and all(g.get('profile')=='waybill_meratus' for g in selected) else protection)
            if selected and all(g.get('profile')=='waybill_meratus' for g in selected):
                from docmatch_app.annotations.layout_cache import cached_layout
                placements,height=cached_layout(layout_cache_dir,source_digest,original,selected,
                    annotation_settings,extra_protection,compute_layout,Callout,cancel_check)
            else:
                placements,height=compute_layout()
            source_width=float(original.rect.width)
            width=max([source_width]+[p.rect.x1+12 for p in placements if p.group.get("_meratus_side")])
            placements,height=_apply_manual_layouts(placements, layout_overrides, pno, width, height)
            manual_placements,height=_manual_op_layout(
                original,operations_by_page.get(pno,[]),placements,height)
            if selected and all(g.get("profile") in ("waybill_one","waybill_meratus") for g in selected) and not operations_by_page.get(pno):
                height=max([original.rect.height]+[p.rect.y1+8 for p in placements if p.overflow or p.rect.y1>original.rect.height])
            if annotation_settings is not None and not operations_by_page.get(pno):
                height=max([original.rect.height]+[p.rect.y1+8 for p in placements if p.rect.y1>original.rect.height])
            page=output.new_page(width=width,height=height)
            from docmatch_app.carriers.meratus.meratus_visual import show_original
            show_original(page,fitz.Rect(0,0,source_width,float(original.rect.height)),source,pno)
            ids={n for g in selected for n in g.get('numbers',[])}
            selected_marks=[m for m in mark_map.get(pno,[]) if m.get('id') in ids]
            source_text_boxes=[fitz.Rect(w[:4]) for w in original.get_text('words')]
            if any(g.get('profile') == 'waybill_evergreen' for g in selected):
                from docmatch_app.carriers.evergreen.evergreen_form import value_words
                source_text_boxes += [w['rect'] for w in value_words(original)]
            if any(g.get('profile')=='waybill_meratus' for g in selected):
                from docmatch_app.carriers.meratus.meratus_visual import is_visual_meratus, words as meratus_words
                if is_visual_meratus(original):source_text_boxes += [w['rect'] for w in meratus_words(original)]
            msc_typed=False
            if pno==0 and any(g.get('profile')=='waybill_msc' for g in selected):
                from docmatch_app.carriers.msc.msc_form import is_msc_type3, value_words
                msc_typed=is_msc_type3(original)
                if msc_typed:source_text_boxes=[w['rect'] for w in value_words(original)]
            family_images=[fitz.Rect(i['bbox']) for i in original.get_image_info()] if any(g.get('profile') in ('waybill_anl','waybill_evergreen') for g in selected) else []
            leaders=[]
            maersk_badges=[]
            for placement in sorted(placements, key=lambda p: 0 if p.group.get('profile')=='waybill_meratus' and p.group.get('field','').casefold()=='container count' else 1 if p.group.get('profile')=='waybill_meratus' and p.group.get('field','').casefold()=='quantity' else 2):
                matching=[m for m in selected_marks if m.get('id') in placement.group.get('numbers',[])]
                from docmatch_app.annotations.selective_strikes import strike_rects
                meratus = placement.group.get('profile')=='waybill_meratus'
                precise = strike_rects(original, placement.group.get('strike_pairs', []), matching, evergreen=placement.group.get('profile')=='waybill_evergreen', meratus=meratus)
                quantity = meratus and placement.group.get('field','').casefold()=='quantity'
                if meratus and '_meratus_precise' in placement.group:
                    precise=placement.group['_meratus_precise']
                elif meratus and precise:
                    placement.anchor = fitz.Rect(precise[0])
                    if placement.group.get('field','').casefold() in ('quantity','container count'):
                        placement.anchor = min((fitz.Rect(r) for r in precise), key=lambda r: (r.y0,r.x0))
                    else:
                        for r in precise[1:]: placement.anchor |= r
                obstacles=[q.rect for q in placements if q is not placement] + family_images
                obstacles += [r for r in source_text_boxes + extra_protection if not r.intersects(placement.anchor)]
                # Start outside the selected text envelope, not through its letters.
                if matching and not meratus and not placement.group.get('_msc_address_anchor') and not placement.group.get('_evergreen_dense') and not placement.group.get('_right_address') and not placement.group.get('_one_dense'):
                    envelope = fitz.Rect(placement.anchor)
                    for m in matching:
                        mr=fitz.Rect(m['rect'])
                        if msc_typed and placement.group.get('field') in ('Shipper','Consignee','Notify Party') and mr.y0>original.rect.height*.28:continue
                        envelope |= mr
                    if not envelope.intersects(placement.rect):
                        placement.anchor = envelope
                # Every route is checked against final geometry, including manually
                # moved cards, previously drawn leaders, and other selected values.
                hard=[q.rect for q in placements if q is not placement]+family_images+maersk_badges
                hard += [r for _,r,*_ in manual_placements if r is not None]
                own_ids=set(placement.group.get('numbers',[]))
                hard += [fitz.Rect(m['rect']) for m in page_marks if m.get('id') not in own_ids]
                hard += [fitz.Rect(m['rect']) for m in (match_checks or []) if m.get('page')==pno]
                hard += [r for r in extra_protection if not r.intersects(placement.anchor)]
                hard += [q.anchor for q in placements if q is not placement and not q.anchor.intersects(placement.anchor)]
                obstacles=[r for r in source_text_boxes if not r.intersects(placement.anchor)]+hard
                explicit_marker=placement.group.get('_draft_leader')=='marker'
                if '_draft_leader' in placement.group:
                    from docmatch_app.annotations.annotation_layout_engine import configured_leader
                    path=configured_leader(placement,obstacles,leaders)
                    if path and placement.group.get("leader_style") == "curved":
                        path=_meratus_variant_route(placement,obstacles,leaders,base=path)
                else:
                    path=(_meratus_variant_route if meratus or placement.group.get("leader_style") in ("hybrid", "curved") else _leader_path)(placement,obstacles,leaders)
                    # Dense forms may use non-corrected whitespace/text corridors,
                    # but must never cross another correction, match or connector.
                    if not path and not placement.overflow:
                        path=(_meratus_variant_route if meratus or placement.group.get("leader_style") in ("hybrid", "curved") else _leader_path)(placement,hard,leaders)
                if meratus:
                    hard=[q.rect for q in placements if q is not placement]+[q.anchor for q in placements if q is not placement and not q.anchor.intersects(placement.anchor)]
                if meratus and placement.group.get('_meratus_route'):
                    path=[fitz.Point(pt) for pt in placement.group['_meratus_route']]
                if not _leader_geometry_safe(path,placement.anchor,placement.rect,hard,leaders):
                    path=[]
                    if meratus:
                        path=_meratus_variant_route(placement,hard,leaders)
                        if not path and placement.group.get('field','').casefold()=='container count':
                            # Preserve card/anchor clearance even when other leaders block the route.
                            path=_meratus_variant_route(placement,hard,[])

                long_path=path if sum(abs(u-v) for u,v in zip(path,path[1:]))>_leader_distance_limit(placement.group) else []
                if long_path and not meratus and '_draft_leader' not in placement.group:path=[]
                badge=None
                if not path or placement.group.get('_meratus_side'):
                    from docmatch_app.annotations.correction_markers import marker_rect
                    code=placement.group.get('_meratus_label') or marker_label(placement.group.get('numbers') or [])
                    # Try actual corrected fragments if the full address envelope
                    # has no safe space. No forced label over printed content.
                    for anchor in [placement.anchor]+[fitz.Rect(m['rect']) for m in matching]:
                        badge=marker_rect(anchor,code,source_width,original.rect.height,text_boxes=source_text_boxes,
                            occupied=[q.rect for q in placements]+maersk_badges+[r for _,r,*_ in manual_placements if r is not None],
                            protected=protection+family_images,min_width=18,font_size=6,badge_height=10)
                        if badge is not None and not any(_segment_hits_rect(u,v,badge) for u,v in leaders):break
                        badge=None
                    if badge is not None:
                        maersk_badges.append(badge);page.draw_rect(badge,color=RED,fill=RED,overlay=True)
                        page.insert_text((badge.x0+2,badge.y1-3),code,fontsize=6,fontname=BOLD,color=(1,1,1),overlay=True)
                    elif not path and long_path and not explicit_marker:
                        path=long_path
                link_status='leader' if path else 'marker' if badge is not None else 'unlinked'
                leaders.extend(zip(path,path[1:]))
                _paint(page,placement,precise,leader_path=path)
                rect = placement.rect
                editable_positions.append({
                    'page': pno,
                    'layout_schema': 'meratus_local_v5' if placement.group.get('_meratus_local') else ('meratus_rail_v2' if placement.group.get('_meratus_side') else None),
                    'key': str(placement.group.get('key', '')),
                    'field': str(placement.group.get('field', '')),
                    'numbers': list(placement.group.get('numbers', [])),
                    'rect': list(rect),
                    'body_rect': [rect.x0 + BOX_PADDING, rect.y0 + BODY_BASELINE - placement.font_size - 1,
                                  rect.x1 - BOX_PADDING, rect.y1 - 3],
                    'font_size': placement.font_size,
                    'line_height': placement.line_height,
                    'text': str(placement.group.get('text', '')),
                })
                editable_positions[-1].update(leader_path=[list(point) for point in path],
                    anchor=list(placement.anchor),link_status=link_status,
                    marker_rect=list(badge) if badge is not None else None,
                    protected_overlap=any(rect.intersects(r) for r in protection) or rect.intersects(placement.anchor),
                    box_overlap=any(rect.intersects(q.rect) for q in placements if q is not placement) or any(rect.intersects(r) for _,r,*_ in manual_placements if r is not None))
            for op,rect,lines,fontsize,leading in manual_placements:
                _paint_manual_operation(page,op,rect,lines,fontsize,leading)
                if rect is not None:
                    editable_positions.append({
                        'page':pno, 'key':'manual:'+op['id'], 'field':'Tambahkan teks',
                        'numbers':[], 'rect':list(rect),
                        'body_rect':[rect.x0+BOX_PADDING,rect.y0+BODY_BASELINE-fontsize-1,
                                     rect.x1-BOX_PADDING,rect.y1-3],
                        'font_size':fontsize, 'line_height':leading,
                        'text':op.get('text',''),
                    })
            from docmatch_app.annotations.matched_values import draw_match_checks, draw_manual_checks
            occupied_boxes = maersk_badges + [p.rect for p in placements] + [r for _,r,*_ in manual_placements if r is not None] + [fitz.Rect(m['rect']) for m in selected_marks]
            auto_boxes = draw_match_checks(page, original, match_checks or [], occupied=occupied_boxes)
            draw_manual_checks(page, original, manual_checks or [], occupied=occupied_boxes + [b['rect'] for b in auto_boxes])
            if cache_key:
                page_render_cache.store(page_cache_dir, cache_key, output, editable_positions[row_start:])
        meta=dict(output.metadata or {})
        meta['subject']='DocMatch - koreksi langsung dengan garis penunjuk; dokumen sumber tidak diubah'
        unlinked=sum(p.get('link_status')=='unlinked' for p in editable_positions)
        overlaps=sum(p.get('protected_overlap') or p.get('box_overlap') for p in editable_positions if 'protected_overlap' in p)
        if unlinked:meta['subject']+=f'; {unlinked} catatan tanpa penunjuk aman, tinjau posisi secara manual'
        if overlaps:meta['subject']+=f'; {overlaps} kotak bertumpuk atau menutupi value, tinjau posisi secara manual'
        output.set_metadata(meta)
        output.save(str(target),garbage=1 if preview_only else 3,deflate=True)
    if layout_target is not None:
        import json
        Path(layout_target).write_text(json.dumps(editable_positions, ensure_ascii=False),
                                       encoding='utf-8')


def run_inline_worker(manifest_file):
    """Headless CLI for Qt QProcess and frozen DocMatch.exe worker mode."""
    import json
    with open(manifest_file, 'r', encoding='utf-8') as handle:
        manifest = json.load(handle)
    try:
        from docmatch_app.templates.template_validation import file_hash
        expected=manifest.get('source_sha256')
        digest=file_hash(manifest['source'])
        if expected is not None and digest!=expected:raise ValueError('PDF sumber berubah sebelum preview.')
        with fitz.open(manifest['source']) as source:
            write_inline_corrections(source, manifest.get('groups', []),
                                     manifest.get('marks', []), manifest['target'],
                                     layout_target=manifest.get('layout_target'),
                                     manual_ops=manifest.get('manual_ops', []),
                                     manual_layouts=manifest.get('manual_layouts', {}),
                                     match_checks=manifest.get('match_checks', []),
                                     manual_checks=manifest.get('manual_checks', []), preview_only=True,
                                     annotation_settings=manifest.get('annotation_settings'),
                                     protected_regions=manifest.get('protected_regions'),
                                     layout_cache_dir=Path(manifest_file).parent / 'annotation_layout_cache' if digest else None,
                                     source_digest=digest,
                                     page_cache_dir=Path(manifest_file).parent / "annotation_page_cache" if digest else None)
        if digest is not None and file_hash(manifest['source'])!=digest:
            Path(manifest['target']).unlink(missing_ok=True)
            if manifest.get('layout_target'):Path(manifest['layout_target']).unlink(missing_ok=True)
            raise ValueError('PDF sumber berubah selama preview.')
    except Exception as exc:
        # Frozen --windowed PyInstaller executables can have sys.stderr=None.
        # Return a useful error message via a small sibling file instead.
        Path(str(manifest['target']) + '.error.txt').write_text(
            str(exc), encoding='utf-8')
        raise
    return 0



# Optional diagnostic instrumentation; original function bodies remain unchanged.
write_inline_corrections = _perf_measure("annotations.inline_correction_callouts.write_inline_corrections")(write_inline_corrections)
run_inline_worker = _perf_measure("annotations.inline_correction_callouts.run_inline_worker")(run_inline_worker)

if __name__ == '__main__':
    import sys
    if len(sys.argv) != 3 or sys.argv[1] != '--worker':
        print('usage: inline_correction_callouts.py --worker MANIFEST.json', file=sys.stderr)
        sys.exit(2)
    try:
        sys.exit(run_inline_worker(sys.argv[2]))
    except Exception as exc:
        if sys.stderr is not None:
            print(f'Inline correction worker failed: {exc}', file=sys.stderr)
        sys.exit(1)

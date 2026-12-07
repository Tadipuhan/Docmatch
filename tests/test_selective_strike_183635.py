import fitz
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections


def test_selective_word_strike_only_changed_fragment(tmp_path):
    src = fitz.open()
    page = src.new_page(width=360, height=160)
    page.insert_text((36, 52), 'PORT OF LOADING')
    page.insert_text((36, 72), 'JAKARTA PORT, INDONESIA')
    anchor = fitz.Rect(36, 61, 190, 76)
    wrong = page.search_for('JAKARTA')[0]
    group = {
        'page': 0, 'field': 'Port of Loading', 'numbers': [1],
        'text': 'PORT OF LOADING: SURABAYA PORT, INDONESIA',
        'anchor': list(anchor), 'outline': list(anchor), 'profile': 'waybill_anl',
        'key': 'group:0:pol', 'strike_pairs':[dict(id=1,kind='Perubahan',old='JAKARTA PORT, INDONESIA',new='SURABAYA PORT, INDONESIA')]
    }
    out = tmp_path/'out.pdf'
    write_inline_corrections(src, [group], [dict(page=0, id=1, rect=list(wrong), kind='Perubahan')], out)
    doc = fitz.open(out)
    drawings = doc[0].get_drawings()
    # Expect at least one red strike segment near the wrong fragment width,
    # not a full-width strike across the whole field value.
    red_lines = []
    for d in drawings:
        color = d.get('color')
        rect = d.get('rect')
        if color and rect and color[0] > 0.6 and color[1] < 0.2:
            if rect.width <= 70 and 60 <= rect.y0 <= 78:
                red_lines.append(rect)
    assert red_lines, drawings
    assert all(r.width < 70 for r in red_lines)

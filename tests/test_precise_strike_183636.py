import pymupdf as fitz
from docmatch_app.annotations.selective_strikes import changed_tokens,strike_rects
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
import ast
from pathlib import Path


def test_whole_field_address_preserves_same_words():
    old='PT BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA,\nKAB. KARAWANG'
    new='PT. BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA,\nKAB. KARAWANG, PROP. JAWA BARAT'
    a,changes=changed_tokens(old,new)
    assert [a[i] for i in changes]==['PT']
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((40,50),old)
        marks=[dict(id=1,kind='Perubahan',rect=w[:4]) for w in p.get_text('words')]
        actual=strike_rects(p,[dict(id=1,kind='Perubahan',old=old,new=new)],marks)
        assert len(actual)==1
        assert abs(actual[0].x1-p.search_for('PT')[0].x1)<.1


def test_only_wrong_digit_and_no_missing_text_strike():
    old='ABC12345 PORT INDONESIA';new='ABC12395 PORT INDONESIA ADDITION'
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((40,50),old)
        marks=[dict(id=1,kind='Perubahan',rect=w[:4]) for w in p.get_text('words')]
        actual=strike_rects(p,[dict(id=1,kind='Perubahan',old=old,new=new)],marks)
        assert len(actual)==1
        digit=p.search_for('4')[0]
        assert abs(actual[0].x0-digit.x0)<.1 and abs(actual[0].x1-digit.x1)<.1
        assert not strike_rects(p,[dict(id=1,kind='Perubahan',old=old,new=old+' ADDITION')],marks)
        assert not strike_rects(p,[],marks)


def test_real_cnc_full_address_marks():
    import pytest
    from docmatch_app.carriers.anl_cnc_cma.anl_form import extract_anl_form
    path=Path('/mnt/data/CNC_SWB 26B92HK1 (FINAL).pdf')
    if not path.exists(): pytest.skip('Optional real PDF')
    with fitz.open(path) as doc:
        rec=extract_anl_form(doc,{'Shipper'})['Shipper']
        old=rec['text'];new=old.replace('PT. BRIDGESTONE','PT BRIDGESTONE',1)+' ADDITIONAL ADDRESS'
        assert old!=new and 'BRIDGESTONE' in old
        marks=[dict(id=1,kind='Perubahan',rect=w['rect']) for w in rec['words'] if w['page']==0]
        actual=strike_rects(doc[0],[dict(id=1,kind='Perubahan',old=old,new=new)],marks)
        assert len(actual)==1
        # PDF word boxes overlap the next line vertically; compare glyph geometry,
        # not get_textbox(), which can include the next line.
        word=next(w for w in doc[0].get_text('words') if w[4]=='PT.' and abs(w[0]-rec['words'][0]['rect'].x0)<.1)
        assert abs(actual[0].x1-word[2])<.1 and abs(actual[0].y0-word[1])<.1
        assert actual[0].width < (word[2]-word[0])*.4


def test_worker_serializes_comparison_pairs():
    base=Path(__file__).resolve().parents[1]
    assert "'strike_pairs'" in (base/'src/docmatch_app/ui/inspection/correction_preview.py').read_text(encoding="utf-8")
    assert "item['strike_pairs']" in (base/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding="utf-8")

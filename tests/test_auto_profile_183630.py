"""Regression: independently identify Type3 forms before flexible labels."""
from pathlib import Path
import pytest
import pymupdf as fitz
from docmatch_app.core.comparison import cross_carrier as cc
from docmatch_app.carriers.gsl import gsl_font_recovery as recovery
from docmatch_app.carriers.gsl import gsl_layout
from docmatch_app.carriers.gsl.gsl_glyph_table import GLYPHS


def test_gsl_fingerprint_requires_layout(tmp_path, monkeypatch):
    path=tmp_path/'unknown.pdf'
    with fitz.open() as doc:
        doc.new_page();doc.save(path)
    monkeypatch.setattr(fitz.Page,'get_fonts',lambda self:[(1,'','Type3')])
    monkeypatch.setattr(recovery,'read_type3_font',lambda *a:dict(enumerate(list(GLYPHS)[:20])))
    monkeypatch.setattr(recovery,'glyph_hash',lambda v:v)
    monkeypatch.setattr(gsl_layout,'rules_for_page',lambda p: ([(y,.062,.485) for y in (.059,.146,.233,.319,.405)],[(.485,.059,.405)]))
    assert cc.detect_reference_profile(path)=='waybill_gsl'
    monkeypatch.setattr(gsl_layout,'rules_for_page',lambda p: ([],[]))
    assert cc.detect_reference_profile(path) is None


def test_real_evergreen_auto():
    path=Path('/mnt/data/SWB 26BY2MY1A (DRAFT).pdf')
    if not path.exists():pytest.skip('Optional real PDF')
    assert cc.detect_reference_profile(path)=='waybill_evergreen'


def test_actual_gsl_samples():
    from samples import sample
    paths=[sample('gsl_a'),sample('gsl_b')]
    if not all(paths):pytest.skip('Optional real GSL PDFs')
    for path in paths:
        assert cc.detect_reference_profile(path)=='waybill_gsl'


def test_real_evergreen_swb_to_swb_auto():
    from docmatch_app.core.comparison import waybill_rules as wb
    path=Path('/mnt/data/SWB 26BY2MY1A (DRAFT).pdf')
    if not path.exists():pytest.skip('Optional real PDF')
    diffs,_=wb.compare_waybills(path,path,{'Vessel','Voyage Number'},profile='waybill_evergreen',reference_profile='auto')
    assert wb.REFERENCE_EXTRACTION_DIAGNOSTICS['reference_profile']=='waybill_evergreen'
    assert not diffs

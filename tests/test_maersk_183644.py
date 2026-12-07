from pathlib import Path
import fitz
import pytest
from docmatch_app.documents.references.pl_si_reference import extract_pl_si, additional_claims
from docmatch_app.core.comparison.waybill_rules import compare_waybills
from docmatch_app.core.comparison.cross_carrier import detect_reference_profile
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
from docmatch_app.annotations.matched_values import match_marks
from docmatch_app.annotations.selective_strikes import strike_rects

def test_maersk_triplet(tmp_path):
    si,pl,swb=[Path('/mnt/data')/n for n in ('SI_26BX7CL1.pdf','PL_26BX7CL1.pdf','SWB_26BX7CL1 (DRAFT).pdf')]
    if not all(p.exists() for p in (si,pl,swb)):pytest.skip('Optional sample')
    ref,meta=extract_pl_si(si,pl)
    assert not meta['conflicting_invoice']
    matches=[]
    diffs,locs=compare_waybills(None,swb,profile='waybill_maersk',reference_records=ref,matched_locations=matches)
    assert [d.field for d in diffs]==['Notify Party']
    assert 'Container & Seal' in {m['field'] for m in matches}
    issues,missing=additional_claims(swb,'waybill_maersk',ref,matched_locations=matches)
    assert not issues and 'Invoice Number' in {m['field'] for m in matches}
    d=diffs[0]; hits=locs[0][1]['hits']; marks=[dict(h,id=1) for h in hits]
    pair=dict(id=1,kind=d.kind,old=d.examined_text,new=d.reference_text,address=True,full_reference=d.reference_text)
    with fitz.open(swb) as doc:
        assert detect_reference_profile(doc)=='waybill_maersk'
        rects=strike_rects(doc[0],[pair],marks)
        assert rects
        group=dict(page=0,field=d.field,numbers=[1],text=d.reference_text,anchor=list(fitz.Rect(hits[0]['rect'])),profile='waybill_maersk',key=d.field,strike_pairs=[pair])
        out=tmp_path/'preview.pdf'
        write_inline_corrections(doc,[group],marks,out,match_checks=match_marks(matches,side='exam'))
    with fitz.open(out) as result:
        assert len(result)==2
        result[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(tmp_path/'preview.png')

from pathlib import Path
import pytest
import fitz
from docmatch_app.core.comparison import waybill_rules as wb
from docmatch_app.documents.references.pl_si_reference import extract_pl_si
from docmatch_app.core.comparison.cross_carrier import detect_reference_profile
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
from docmatch_app.annotations.matched_values import match_marks

def test_meratus_visual_triplet(tmp_path):
    root=Path('/mnt/data'); si,pl,swb=[root/n for n in ('SI_26B93PG1.pdf','PL 26B93PG1.pdf','DRAFT SWB 26B93PG1.pdf')]
    if not all(p.exists() for p in (si,pl,swb)):pytest.skip('Original Meratus fixtures not bundled')
    ref,_=extract_pl_si(si,pl)
    assert ref['Shipper']['text'].startswith('PT. BRIDGESTONE TIRE INDONESIA')
    assert not ref['Container & Seal']['valid'] and not ref['Net Weight']['valid']
    assert detect_reference_profile(swb)=='waybill_meratus'
    matches=[]; ds,ls=wb.compare_waybills(None,swb,profile='waybill_meratus',reference_records=ref,matched_locations=matches)
    assert [d.field for d in ds]==['Freight Payable At']
    assert {'Shipper','Consignee','Notify Party','Gross Weight','Gross Measurement','Quantity'} <= {m['field'] for m in matches}
    assert {'Net Weight','Container & Seal','Voyage Number'} <= set(wb.REFERENCE_NEEDS_REVIEW)
    groups=[];marks=[]
    for i,(d,loc) in enumerate(zip(ds,ls),1):
        hits=loc[1]['hits'];marks.extend(dict(h,id=i) for h in hits)
        groups.append(dict(page=0,field=d.field,numbers=[i],text=d.reference_text,anchor=hits[0]['rect'],profile='waybill_meratus',key=d.field))
    out=tmp_path/'preview.pdf'
    with fitz.open(swb) as src:write_inline_corrections(src,groups,marks,out,match_checks=match_marks(matches,side='exam'))
    with fitz.open(out) as doc:
        assert 'SINGAPORE' in doc[0].get_text()
        assert '11,092,239' in doc[0].get_text()
        doc[0].get_pixmap(matrix=fitz.Matrix(2,2)).save(tmp_path/'preview.png')

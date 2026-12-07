from pathlib import Path
import os
import pytest
import fitz
from docmatch_app.core.comparison.waybill_rules import compare_waybills, extract, REFERENCE_NEEDS_REVIEW
from docmatch_app.documents.references.pl_si_reference import extract_pl_si
from docmatch_app.core.comparison.cross_carrier import detect_reference_profile
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
from docmatch_app.annotations.matched_values import match_marks


def test_msc_actual_triplet(tmp_path):
    root=Path(os.environ.get('DOCMATCH_MSC_SAMPLE_DIR','/mnt/data'))
    si,pl,swb=[root/n for n in ('SI_26BY8ZA1A.pdf','PL_26BY8ZA1A.pdf','SWB_26BY8ZA1A (DRAFT).pdf')]
    if not all(p.exists() for p in (si,pl,swb)):pytest.skip('Optional MSC original samples')
    ref,meta=extract_pl_si(si,pl)
    assert meta['port_reference_conflict']['pl']=='COEGA, SOUTH AFRICA'
    assert not ref['Port of Discharge']['valid']
    with fitz.open(swb) as doc:assert detect_reference_profile(doc)=='waybill_msc'
    ex=extract(swb,profile='waybill_msc')
    assert ex['Booking Number']['text']=='EBKG19307288'
    assert ex['Invoice Number']['text']=='26BY8ZA1A'
    assert all(w['page']==0 for r in ex.values() for w in r['words'])
    matches=[]
    diffs,locs=compare_waybills(None,swb,profile='waybill_msc',reference_records=ref,matched_locations=matches)
    assert len(diffs)==5 and len(matches)==9
    assert 'Port of Discharge' not in {m['field'] for m in matches}
    groups=[]; marks=[]
    for i,(d,loc) in enumerate(zip(diffs,locs),1):
        hits=loc[1]['hits'];marks.extend(dict(h,id=i) for h in hits)
        groups.append(dict(page=0,field=d.field,numbers=[i],text=d.reference_text,anchor=hits[0]['rect'],profile='waybill_msc',key=d.field,strike_pairs=[dict(id=i,kind=d.kind,old=d.examined_text,new=d.reference_text,address=d.field in ('Shipper','Consignee','Notify Party'),full_reference=d.reference_text)]))
    out=tmp_path/'annotated.pdf'; layout=tmp_path/'layout.json'
    import json
    with fitz.open(swb) as src:write_inline_corrections(src,groups,marks,out,match_checks=match_marks(matches,side='exam'),layout_target=layout)
    assert len(json.loads(layout.read_text(encoding="utf-8")))==5
    with fitz.open(out) as doc:
        assert len(doc)==2
        assert 'PREPAID AT TOKYO' in doc[0].get_text()
        assert any(d.get('fill') and d['fill'][0]>.7 and d['fill'][1]<.2 for d in doc[0].get_drawings())

    # Regression: each address card remains beside its own main address,
    # not the continuation in the cargo area or another address.
    cards={item['field']:fitz.Rect(item['rect']) for item in json.loads(layout.read_text(encoding="utf-8"))}
    assert cards['Shipper'].x0 < 180 and 65 <= cards['Shipper'].y0 <= 115
    assert cards['Notify Party'].x0 < 200 and 168 <= cards['Notify Party'].y0 <= 220
    assert not cards['Shipper'].intersects(cards['Notify Party'])

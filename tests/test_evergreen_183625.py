import os
from pathlib import Path
import pytest
import pymupdf as fitz
from docmatch_app.core.comparison.waybill_rules import extract, compare_waybills
from docmatch_app.documents.references.pl_si_reference import extract_pl_si
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, _should_strike_mark

def test_evergreen_leader_without_strike():
    assert _should_strike_mark({'profile':'waybill_evergreen','field':'Cargo Description'},{'kind':'Perubahan'})

def test_evergreen_real_triplet(tmp_path):
    base=Path(os.environ.get('DOCMATCH_EVERGREEN_SAMPLE_DIR','/nonexistent'))
    si,pl,swb=[base/n for n in ['SI_26BY2MY1A.pdf','PL 26BY2MY1A.pdf','SWB 26BY2MY1A (DRAFT).pdf']]
    if not all(p.exists() for p in (si,pl,swb)):pytest.skip('Optional real Evergreen sample')
    r,_=extract_pl_si(si,pl)
    assert 'TXGU5746290 / EMCHVA9855' in r['Container & Seal']['text']
    assert r['Shipper']['text'].startswith('PT. BRIDGESTONE')
    e=extract(swb,profile='waybill_evergreen')
    assert e['Vessel']['text']=='EVER OCEAN'
    assert e['Voyage Number']['text']=='0529-109N'
    assert 'LEONARDO CHUA (LEO)' in e['Notify Party']['text']
    assert 'ON BEHALF' not in e['Cargo Description']['text']
    matches=[];diffs,locations=compare_waybills(None,swb,profile='waybill_evergreen',reference_records=r,matched_locations=matches)
    assert {'Consignee','Notify Party','Container & Seal','Weight & Measurement','Cargo Description'} <= {m['field'] for m in matches}
    groups=[]; marks=[]
    for i,d in enumerate(diffs,1):
        hits=locations[i-1][1]['hits']; hits=[h for h in hits if h['page']==0]
        if not hits:continue
        rect=hits[0]['rect'];groups.append({'page':0,'field':d.field,'numbers':[i],'text':d.reference_text,'anchor':rect,'profile':'waybill_evergreen','key':d.field})
        marks.extend(dict(h,id=i) for h in hits)
    assert groups
    with fitz.open(swb) as source:
        write_inline_corrections(source,groups,marks,tmp_path/'result.pdf')
    with fitz.open(tmp_path/'result.pdf') as doc:
        assert '#01' in doc[0].get_text()
        doc[0].get_pixmap().save(tmp_path/'preview.png')

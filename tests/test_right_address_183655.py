import pytest
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import Callout, _prefer_right_addresses, _apply_manual_layouts

@pytest.mark.parametrize('profile',['waybill_anl','waybill_one','waybill_gsl','waybill_evergreen','waybill_msc','waybill_meratus','waybill_maersk'])
def test_right_priority(profile):
    with fitz.open() as doc:
        page=doc.new_page(width=600,height=800)
        placements=[Callout(dict(field=f,profile=profile,text='Corrected company\nCorrected address',numbers=[i+1],key=f),fitz.Rect(20,500+i*70,140,550+i*70),[],fitz.Rect(35,80+i*100,200,130+i*100)) for i,f in enumerate(('Shipper','Consignee','Notify Party'))]
        _prefer_right_addresses(page,placements)
        for p in placements:
            assert 0 < p.rect.x0-p.anchor.x1 <= 16
            assert p.rect.y0 < p.anchor.y1 and p.rect.y1 > p.anchor.y0
            assert page.rect.contains(p.rect)
        assert not any(p.rect.intersects(q.rect) for i,p in enumerate(placements) for q in placements[i+1:])
        _apply_manual_layouts(placements,{'0|Shipper':{'x0':400,'y0':500}},0,600,800)
        assert placements[0].rect.x0==400

def test_protected_value_not_covered():
    with fitz.open() as doc:
        page=doc.new_page(width=600,height=800)
        p=Callout(dict(field='Shipper',text='Corrected address',numbers=[1]),fitz.Rect(20,500,140,550),[],fitz.Rect(35,80,200,130))
        blocked=fitz.Rect(201,10,600,220)
        _prefer_right_addresses(page,[p],[blocked])
        assert not p.rect.intersects(blocked)

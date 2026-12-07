import pytest
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import Callout, _prefer_right_addresses, layout_callouts

@pytest.mark.parametrize('profile',['waybill_anl','waybill_one','waybill_gsl','waybill_evergreen','waybill_msc','waybill_meratus','waybill_maersk'])
def test_address_displaces_other_cards(profile):
    with fitz.open() as doc:
        page=doc.new_page(width=600,height=800)
        addresses=[]; others=[]
        for i,f in enumerate(('Shipper','Consignee','Notify Party')):
            y=70+i*100
            addresses.append(Callout(dict(field=f,profile=profile,text='Corrected company\nCorrected address',numbers=[i+1]),fitz.Rect(10,820+i*60,150,870+i*60),[],fitz.Rect(30,y,220,y+45),True))
            others.append(Callout(dict(field='Other '+str(i),profile=profile,text='Other corrected value',numbers=[4+i]),fitz.Rect(223,y,395,y+55),[],fitz.Rect(30,450+i*50,140,465+i*50)))
        all_cards=others+addresses
        _prefer_right_addresses(page,all_cards)
        for p in addresses:
            assert not p.overflow
            assert 0 < p.rect.x0-p.anchor.x1 <= 12
            assert p.rect.y0 < p.anchor.y1 and p.rect.y1 > p.anchor.y0
        assert all(not p.rect.intersects(q.rect) for i,p in enumerate(all_cards) for q in all_cards[i+1:])
        assert all(not p.rect.intersects(q.anchor) for p in all_cards for q in all_cards)
        assert all(page.rect.contains(p.rect) for p in all_cards)

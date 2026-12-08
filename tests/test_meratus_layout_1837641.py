import fitz
from docmatch_app.core.comparison import waybill_rules as wb
from docmatch_app.carriers.meratus import meratus_visual as mv

def test_native_meratus_values_and_terms_exclusion(tmp_path):
    path=tmp_path/"sample.pdf"
    with fitz.open() as d:
        page=d.new_page(width=600,height=800)
        for x,y,text in [(30,50,"Shipper"),(310,326,"Merchant's reference only"),(302,455,"ABC123"),(305,468,"11,092.239")]:
            page.insert_text((x,y),text,fontsize=6)
        page=d.new_page(width=600,height=800)
        page.insert_text((280,240),"Terms only",fontsize=6)
        d.save(path)
    result=wb.extract(path,profile="waybill_meratus")
    assert result["Final Destination"]["text"]==""
    assert result["Invoice Number"]["text"]=="ABC123"
    assert result["Net Weight"]["text"]=="11,092.239"
    assert not result["Attached List - Description of Goods"]["words"]

def test_visual_net_weight_requires_review(monkeypatch):
    with fitz.open() as d:
        page=d.new_page(width=612,height=792)
        monkeypatch.setattr(mv,"words",lambda p:[dict(word="9,063.561",rect=fitz.Rect(330,434,360,440),page=0,confidence=99)])
        monkeypatch.setattr(mv,"is_visual_meratus",lambda p:True)
        result=mv.extract_visual(page,{"Net Weight"})["Net Weight"]
        assert result["text"]=="9,063.561" and not result["valid"]

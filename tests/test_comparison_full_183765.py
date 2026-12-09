import re
import pymupdf as fitz
from docmatch_app.core.comparison.cross_carrier import normalized_value, reference_field_map, measurement_signature
from docmatch_app.documents.references.flexible_reference import _word_boxes, _possible_labels

def test_normalization_equivalence():
    for value in [None, 123, " A B\\nß ", "x "*3000]:
        assert normalized_value(value) == re.sub(r"\s+", "", str(value)).casefold()
    assert measurement_signature("1,234 KG", "Gross Weight") == (("weight","1234","kg"),)

def test_mapping_ambiguity_and_compounds():
    assert reference_field_map(["Vessel / Voyage"], ["Vessel","Voyage Number"]) == {"Vessel / Voyage":("Vessel","Voyage Number")}
    assert reference_field_map(["Waybill Number"], ["BL Number","B/L Number"]) == {}

def test_coordinate_reuse():
    with fitz.open() as doc:
        page=doc.new_page()
        page.insert_text((40,40),"ABC DEF")
        words=page.get_text("words",sort=True)
        rows=[{"rect":fitz.Rect(30,20,150,50),"text":"ABC DEF"}]
        centers=[(v,(fitz.Rect(v[:4]).tl+fitz.Rect(v[:4]).br)*.5) for v in words]
        assert _word_boxes(page,rows,0,words)==_word_boxes(page,rows,0,words,word_centers=centers)
        assert [v["word"] for v in _word_boxes(page,rows,0,words)]==["ABC","DEF"]

def test_inline_label_priority():
    lines=[{"text":"Port: JAKARTA","rect":fitz.Rect(0,0,100,10)}]
    found=_possible_labels(lines,{"first":{"port"},"second":{"port"}})
    assert found[0][2]=="first" and found[0][1]["inline_value"]=="JAKARTA"

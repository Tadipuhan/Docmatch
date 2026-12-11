import pytest
import pymupdf as fitz
from docmatch_app.annotations.multi_annotation import production_position
from docmatch_app.annotations.annotation_layout_engine import plan_layout
from docmatch_app.templates.annotation_settings import default_settings

def record():
    return dict(valid=True, words=[dict(word="A",page=0,region_id=1,rect=[20,60,40,70]),dict(word="B",page=0,region_id=2,rect=[20,180,40,190])])

def test_identity():
    assert production_position("Shipper",record(),"individual",0,1)==("individual|Shipper:p0:r1:b0",[20,60,40,70])
    assert production_position("Shipper",record(),"grouped",0,0)==("grouped|Shipper:p0:r1,2:b0",[20,60,40,190])

def test_ambiguous_cargo():
    rec=record();rec["words"][1]["region_id"]=1
    assert production_position("Cargo Description",rec,"individual",0,1)==(None,None)

def test_independent_layout():
    field="Shipper";rec=record()
    groups=[]
    for i in (1,2):
        key,anchor=production_position(field,rec,"individual",0,i)
        groups.append(dict(field=field,anchor=anchor,numbers=[i],text="CORRECTION",_instance_position_key=key))
    cfg=default_settings(field)
    cfg["manual_offset"]=[0,0]
    cfg["instance_offsets"]={groups[0]["_instance_position_key"]:[150,10],groups[1]["_instance_position_key"]:[180,15]}
    with fitz.open() as d:
        page=d.new_page(width=500,height=500)
        first,_=plan_layout(page,groups,{field:cfg})
        cfg["instance_offsets"][groups[0]["_instance_position_key"]]=[200,20]
        second,_=plan_layout(page,groups,{field:cfg})
        assert first[0].rect.x0==170 and second[0].rect.x0==220
        assert first[1].rect==second[1].rect
        cfg["instance_offsets"][groups[0]["_instance_position_key"]]=[2000,2000]
        third,_=plan_layout(page,groups,{field:cfg})
        assert page.rect.contains(third[0].rect)
        cfg["instance_offsets"].pop(groups[0]["_instance_position_key"])
        fourth,_=plan_layout(page,groups,{field:cfg})
        assert next(p for p in fourth if p.group["numbers"]==[2]).rect==second[1].rect

def test_writer(tmp_path):
    from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
    import json
    field="Shipper";key,anchor=production_position(field,record(),"individual",0,1)
    cfg=default_settings(field);cfg["instance_offsets"]={key:[150,10]}
    with fitz.open() as d:
        d.new_page(width=500,height=500)
        before=d.tobytes(no_new_id=True)
        target=tmp_path/"out.pdf";meta=tmp_path/"out.json"
        write_inline_corrections(d,[dict(page=0,field=field,anchor=anchor,numbers=[1],text="CORRECTION",key="group:0:shipper:individual:0:1",_instance_position_key=key)],[],target,layout_target=meta,preview_only=True,annotation_settings={field:cfg})
        assert json.loads(meta.read_text())[0]["rect"][:2]==[170,70]
        assert d.tobytes(no_new_id=True)==before

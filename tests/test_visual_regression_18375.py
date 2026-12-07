"""Geometry and pixel parity, not screenshots of the Qt GUI.
Real carrier PDFs remain external; synthetic profiles exercise rendering only.
"""
import hashlib
import json
from pathlib import Path
from itertools import combinations
import pymupdf as fitz
import pytest
from docmatch_app.annotations.inline_correction_callouts import (Callout, _leader_path, _segments_conflict,
    _segment_hits_rect, write_inline_corrections, run_inline_worker, _safe_leader)

PROFILES=('waybill_anl','waybill_evergreen','waybill_gsl','waybill_one','waybill_maersk','waybill_meratus','waybill_msc')


def assert_geometry(rows, protected):
    for r in rows:
        box=fitz.Rect(r['rect']); assert not r['protected_overlap']
        assert not any(box.intersects(fitz.Rect(p)) for p in protected)
        assert r['link_status'] in ('leader','marker')
        path=[fitz.Point(p) for p in r['leader_path']]
        for q in rows:
            if q is r or q['page']!=r['page']:continue
            assert not box.intersects(fitz.Rect(q['rect']))
            assert not any(_segment_hits_rect(a,b,fitz.Rect(q['rect'])) for a,b in zip(path,path[1:]))
    for r,q in combinations(rows,2):
        if r['page']!=q['page']:continue
        a=[fitz.Point(p) for p in r['leader_path']]; b=[fitz.Point(p) for p in q['leader_path']]
        assert not any(_segments_conflict(u,v,w,z) for u,v in zip(a,a[1:]) for w,z in zip(b,b[1:]))


def parity(path,groups,marks,tmp_path,**kw):
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    preview=tmp_path/'preview.pdf'; export=tmp_path/'export.pdf'
    pl=tmp_path/'preview.json'; el=tmp_path/'export.json'
    manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(source=str(path),source_sha256=before,target=str(preview),layout_target=str(pl),groups=groups,marks=marks,**kw)))
    run_inline_worker(manifest)
    with fitz.open(path) as src:write_inline_corrections(src,groups,marks,export,layout_target=el,**kw)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before
    assert json.loads(pl.read_text(encoding="utf-8"))==json.loads(el.read_text(encoding="utf-8"))
    with fitz.open(preview) as a,fitz.open(export) as b:
        assert len(a)==len(b)
        for p,q in zip(a,b):
            assert p.rect==q.rect
            assert p.get_pixmap(matrix=fitz.Matrix(1.2,1.2)).samples==q.get_pixmap(matrix=fitz.Matrix(1.2,1.2)).samples
    return json.loads(el.read_text(encoding="utf-8"))


@pytest.mark.parametrize('profile',PROFILES)
def test_preview_export_pixel_parity_by_profile(tmp_path,profile):
    path=tmp_path/'original.pdf';groups=[];marks=[]
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        for i,(field,y) in enumerate((('Shipper',90),('Consignee',170),('Notify Party',250),('Quantity',400)),1):
            old=f'ORIGINAL VALUE {i}';p.insert_text((30,y),old,fontsize=9)
            rect=list(p.search_for(old)[0]);groups.append(dict(page=0,field=field,numbers=[i],key=field,anchor=rect,rectangles=[rect],profile=profile,text=f'CORRECT VALUE {i}'))
            marks.append(dict(page=0,id=i,rect=rect,kind='Perubahan'))
        d.save(path)
    rows=parity(path,groups,marks,tmp_path)
    assert len(rows)==4
    assert_geometry(rows,[m['rect'] for m in marks])


@pytest.mark.parametrize('name',['ANL_DRAFT SWB 26BX3AL1A.pdf','ANL_DRAFT SWB 26BX3AL5F.pdf','ANL_SWB_26B63EM4 (DRAFT).pdf','CNC_SWB 26B92HK1 (FINAL).pdf'])
def test_real_family_pixel_parity(tmp_path,name):
    from docmatch_app.carriers.anl_cnc_cma.anl_form import extract_anl_form
    import os
    path=Path(os.environ.get('DOCMATCH_ANL_SAMPLE_DIR','/mnt/data'))/name
    if not path.is_file():pytest.skip('Original PDF not bundled')
    groups=[];marks=[]
    with fitz.open(path) as doc:
        records=extract_anl_form(doc,{'Waybill Number','Consignee'})
        for i,field in enumerate(('Waybill Number','Consignee'),1):
            rec=records[field];words=[list(w['rect']) for w in rec['words'] if w['page']==0]
            assert words
            groups.append(dict(page=0,field=field,key=field,numbers=[i],profile='waybill_anl',anchor=words[0],rectangles=words,text='SIMULASI '+rec['text']))
            marks.extend(dict(page=0,id=i,rect=r,kind='Perubahan') for r in words)
    rows=parity(path,groups,marks,tmp_path)
    assert len(rows)==2
    assert_geometry(rows,[m['rect'] for m in marks])


def test_impossible_route_does_not_force_crossing():
    p=Callout({},fitz.Rect(100,30,150,70),[],fitz.Rect(10,30,30,70))
    assert _leader_path(p,[fitz.Rect(40,-100,90,200)],[])==[]
    a,b,c,d=[fitz.Point(*v) for v in [(0,0),(10,0),(5,0),(15,0)]]
    assert _segments_conflict(a,b,c,d)
    assert not _safe_leader([a,b],[],[(c,d)])


def test_marker_fallback_and_manual_geometry(tmp_path):
    path=tmp_path/'original.pdf'
    with fitz.open() as doc:
        p=doc.new_page(width=400,height=400);p.insert_text((20,90),'SOURCE VALUE');anchor=list(p.search_for('SOURCE VALUE')[0]);doc.save(path)
    g=dict(page=0,field='Shipper',numbers=[1],key='g',anchor=anchor,text='CORRECT VALUE')
    wall=[130,0,190,400]
    rows=parity(path,[g],[],tmp_path,manual_layouts={'0|g':{'x0':220,'y0':75,'width':150,'height':45}},protected_regions={'0':[wall]})
    r=rows[0];assert r['rect']==[220,75,370,120]
    assert r['link_status']=='marker' and r['marker_rect'] and not r['leader_path']
    assert not fitz.Rect(r['marker_rect']).intersects(fitz.Rect(wall))


def test_manual_overlap_is_reported_not_silently_repositioned(tmp_path):
    path=tmp_path/'original.pdf'
    with fitz.open() as doc:
        p=doc.new_page(width=400,height=400);p.insert_text((20,90),'SOURCE VALUE');anchor=list(p.search_for('SOURCE VALUE')[0]);doc.save(path)
    g=dict(page=0,field='Shipper',numbers=[1],key='g',anchor=anchor,text='CORRECT VALUE')
    rows=parity(path,[g],[dict(page=0,id=1,rect=anchor)],tmp_path,manual_layouts={'0|g':{'x0':20,'y0':70,'width':150,'height':45}})
    assert rows[0]['rect']==[20,70,170,115]
    assert rows[0]['protected_overlap']

@pytest.mark.parametrize('profile,name',[
    ('waybill_evergreen','SWB 26BY2MY1A (DRAFT).pdf'),
    ('waybill_msc','SWB_26BY8ZA1A (DRAFT).pdf'),
    ('waybill_maersk','SWB_26BX7CL1 (DRAFT).pdf'),
    ('waybill_meratus','DRAFT SWB 26B93PG1.pdf'),
])
def test_real_carrier_pixel_parity(tmp_path,profile,name):
    import os
    from docmatch_app.core.comparison.waybill_rules import extract
    path=Path(os.environ.get('DOCMATCH_DETECTION_SAMPLES','/mnt/data'))/name
    if not path.is_file():pytest.skip('Original PDF not bundled')
    groups=[];marks=[]
    records=extract(path,{'Waybill Number','Shipper'},profile=profile)
    for i,field in enumerate(('Waybill Number','Shipper'),1):
        rec=records[field];words=[list(w['rect']) for w in rec['words'] if w['page']==0]
        assert words
        groups.append(dict(page=0,field=field,key=field,numbers=[i],profile=profile,anchor=words[0],rectangles=words,text='SIMULASI '+rec['text']))
        marks.extend(dict(page=0,id=i,rect=r,kind='Perubahan') for r in words)
    rows=parity(path,groups,marks,tmp_path)
    assert len(rows)==2
    assert_geometry(rows,[m['rect'] for m in marks])


def test_source_overwrite_is_rejected(tmp_path):
    path=tmp_path/'source.pdf'
    with fitz.open() as d:d.new_page();d.save(path)
    before=path.read_bytes()
    with fitz.open(path) as d,pytest.raises(ValueError,match='sumber'):
        write_inline_corrections(d,[],[],path)
    assert path.read_bytes()==before


def test_manual_box_overlap_is_reported(tmp_path):
    path=tmp_path/'source.pdf';groups=[]
    with fitz.open() as d:
        p=d.new_page(width=400,height=400)
        for i,y in enumerate((80,180),1):
            p.insert_text((20,y),f'ORIGINAL {i}');a=list(p.search_for(f'ORIGINAL {i}')[0])
            groups.append(dict(page=0,field=f'Field {i}',key=str(i),numbers=[i],anchor=a,text=f'CORRECT {i}'))
        d.save(path)
    rows=parity(path,groups,[],tmp_path,manual_layouts={f'0|{i}':dict(x0=220,y0=80,width=150,height=50) for i in (1,2)})
    assert all(r['box_overlap'] for r in rows)

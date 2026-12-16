import json
import hashlib
import pytest
import pymupdf as fitz
from types import SimpleNamespace
from docmatch_app.core.comparison.region_selection import normalize_selection, restrict_records
from docmatch_app.annotations.render_snapshot import capture, json_geometry, fingerprint, protect_destination
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, run_inline_worker
from test_production_multi_183814 import rec

@pytest.mark.parametrize('selected',[{1},{2},{1,2},set()])
def test_region_to_pdf(tmp_path, selected):
    fields, partial = normalize_selection({'fields':[{'name':'Cargo','regions':[[],[]]}]}, {'Cargo'}, {'Cargo':selected})
    a,b=rec('ALPHA 550 BETA 700',[1,1,2,2]),rec('ALPHA 551 BETA 701',[1,1,2,2])
    if partial: a,b=restrict_records(a,b,partial['Cargo'])
    source=tmp_path/'source.pdf'
    with fitz.open() as d:
        for i in range(2): d.new_page(width=400,height=500).insert_text((40,100),'ALPHA 550 BETA 700')
        d.save(source)
    before=hashlib.sha256(source.read_bytes()).digest()
    groups=[]; marks=[]
    for i in sorted(selected):
        r=fitz.Rect(40,85,150,103)
        groups.append(dict(page=i-1,field='Cargo',numbers=[i],text=b['text'],key=f'group:{i}:cargo',anchor=r,rectangles=[r],strike_pairs=[],leader_style='hybrid'))
        marks.append(dict(page=i-1,id=i,kind='Perubahan',rect=r))
    assert bool(fields)==bool(groups)
    host=SimpleNamespace(grouped_correction_notes=lambda **kw:groups,note_overrides={},exam_marks=marks,inline_manual_ops=[],inline_manual_layouts={},active_annotation_settings=lambda:None,manual_match_checks=[])
    snap=capture(host); identity=fingerprint(snap)
    assert len(snap['groups'])==len(selected)
    export=tmp_path/'export.pdf'; preview=tmp_path/'preview.pdf'
    protect_destination(export,source)
    with fitz.open(source) as d: write_inline_corrections(d,target=export,**snap)
    manifest=tmp_path/'manifest.json'; manifest.write_text(json.dumps(dict(source=str(source),target=str(preview),**json_geometry(snap))))
    assert run_inline_worker(manifest)==0
    with fitz.open(export) as x, fitz.open(preview) as y:
        assert len(x)==len(y)
        for p,q in zip(x,y): assert p.get_pixmap().samples==q.get_pixmap().samples
    assert fingerprint(snap)==identity
    assert hashlib.sha256(source.read_bytes()).digest()==before

import json
from types import SimpleNamespace
import pymupdf as fitz
from docmatch_app.annotations.render_snapshot import capture, json_geometry
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, run_inline_worker

def test_snapshot_preview_export(tmp_path):
    source=tmp_path/'source.pdf'
    with fitz.open() as d:
        d.new_page(width=400,height=500).insert_text((40,100),'OLD VALUE')
        d.save(source)
    rect=fitz.Rect(40,85,110,103)
    group=dict(page=0,field='Custom',numbers=[1],text='NEW VALUE',key='group:0:custom',anchor=rect,rectangles=[rect],strike_pairs=[],leader_style='hybrid')
    host=SimpleNamespace(grouped_correction_notes=lambda **kw:[group],note_overrides={},exam_marks=[dict(page=0,id=1,kind='Perubahan',rect=rect)],inline_manual_ops=[],inline_manual_layouts={},active_annotation_settings=lambda:None,manual_match_checks=[dict(page=0,rect=[200,200,220,215])])
    snap=capture(host)
    assert snap['manual_checks'][0]['kind']=='ManualSame'
    assert snap['groups'][0]['rectangles']==[rect]
    group['text']='CHANGED AFTER SNAPSHOT'
    assert snap['groups'][0]['text']=='NEW VALUE'
    before=source.read_bytes()
    export=tmp_path/'export.pdf'; preview=tmp_path/'preview.pdf'
    with fitz.open(source) as d:
        write_inline_corrections(d,target=export,**snap)
    manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(source=str(source),target=str(preview),**json_geometry(snap))))
    assert run_inline_worker(manifest)==0
    with fitz.open(export) as a, fitz.open(preview) as b:
        assert a[0].get_pixmap().samples==b[0].get_pixmap().samples
    assert source.read_bytes()==before

import ast, re, json
from pathlib import Path
from types import SimpleNamespace
import os
import pytest
import pymupdf as fitz
from docmatch_app.core.comparison import waybill_rules as wb
from docmatch_app.documents.references.pl_si_reference import extract_pl_si
from docmatch_app.annotations.reference_note_format import address_reference_values,is_address_field
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections,layout_callouts

ROOT=Path(__file__).resolve().parents[1]
def test_actual_grouping_and_export(tmp_path):
    base=Path(os.environ.get('DOCMATCH_EVERGREEN_SAMPLE_DIR','/nonexistent'))
    si,pl,swb=[base/n for n in ('SI_26BY2MY1A.pdf','PL 26BY2MY1A.pdf','SWB 26BY2MY1A (DRAFT).pdf')]
    if not all(p.exists() for p in (si,pl,swb)): pytest.skip('Real samples not available')
    ref,_=extract_pl_si(si,pl)
    diffs,locations=wb.compare_waybills(None,swb,profile='waybill_evergreen',reference_records=ref,matched_locations=[])
    marks=[]
    for i,d in enumerate(diffs,1):
        d.apply=d.field=='Shipper'
        if d.apply: marks.extend(dict(h,id=i) for h in locations[i-1][1]['hits'])
    tree=ast.parse((ROOT/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding="utf-8"))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Window')
    fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='grouped_correction_notes')
    env=dict(fitz=fitz,re=re,swb_rules=wb,address_reference_values=address_reference_values,is_address_field=is_address_field,profile_field_names=wb.profile_field_names)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'docmatch.py','exec'),env)
    with fitz.open(swb) as src:
        host=SimpleNamespace(waybill_mode=True,reference_mode='pl_si',_pl_si_records=ref,rule_mode=SimpleNamespace(currentData=lambda:'waybill_evergreen'),exam_view=SimpleNamespace(pdf=src),exam_marks=marks,diffs=diffs,note_overrides={},default_correction_note=lambda n:diffs[n-1].reference_text)
        groups=env['grouped_correction_notes'](host)
        assert groups and all(g['profile']=='waybill_evergreen' for g in groups)
        p,_=layout_callouts(src[0],[g for g in groups if g['page']==0]); assert p
        assert p[0].rect.x1 <= .55*src[0].rect.width
        assert 0 <= p[0].rect.x0-p[0].anchor.x1 <= 35
        target=tmp_path/'output.pdf'; meta=tmp_path/'layout.json'
        write_inline_corrections(src,groups,marks,target,layout_target=meta)
        assert json.loads(meta.read_text(encoding="utf-8"))[0]['rect'][0]==p[0].rect.x0
        with fitz.open(target) as out: out[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(tmp_path/'preview.png')

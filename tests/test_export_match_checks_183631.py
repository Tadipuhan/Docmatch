from types import SimpleNamespace
import pymupdf as fitz
from docmatch_app.annotations.matched_values import export_match_marks
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
from test_review_pdf_writer import _writer


def test_both_styles_follow_switch_and_verified_fields(tmp_path):
    with fitz.open() as source:
        page=source.new_page(width=400,height=400)
        page.insert_text((60,60),'MATCHED VALUE')
        page.insert_text((60,120),'UNVERIFIED VALUE')
        marks=[dict(field=f,page=0,rect=list(page.search_for(t)[0]),kind='Sama') for f,t in [('Vessel','MATCHED VALUE'),('Shipper','UNVERIFIED VALUE')]]
        host=SimpleNamespace(exam_view=SimpleNamespace(pdf=source),diffs=[],exam_marks=[],exam_match_marks=marks,waybill_mode=True,rule_mode=SimpleNamespace(currentData=lambda:'waybill_one'),grouped_correction_notes=lambda **kw:[],_visible_match_records=lambda:[{'field':'Vessel'}])
        for enabled in (True,False):
            host.match_switch=SimpleNamespace(isChecked=lambda:enabled)
            selected=export_match_marks(host)
            assert [m['field'] for m in selected]==(['Vessel'] if enabled else [])
            for mode in ('inline','margin'):
                target=tmp_path/f'{mode}-{enabled}.pdf'
                if mode=='inline':write_inline_corrections(source,[],[],target,match_checks=selected)
                else:_writer()(host,target,allow_empty=not enabled)
                with fitz.open(target) as out:
                    red=[d for d in out[0].get_drawings() if d.get('fill') and d['fill'][0]>.7 and d['fill'][1]<.3]
                    assert len(red)==int(enabled)
                    if enabled:
                        assert red[0]['rect'].y0<80
                        assert red[0]['rect'].width > 17
                        assert any(i[0]=='c' for i in red[0]['items'])
        assert not source[0].get_drawings()

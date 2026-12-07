from types import SimpleNamespace
from pathlib import Path
import ast
import pymupdf as fitz
from test_reference_address_note_18355 import _grouped_method, _one_sample
from test_matched_results_panel_18363 import method, MockList, MockText
from test_review_pdf_writer import _writer
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections


def test_selected_shipper_only_in_both_pdf_modes(tmp_path):
    ref_path=tmp_path/'reference.pdf'
    _one_sample(ref_path)
    with fitz.open(ref_path) as ref, fitz.open() as source:
        page=source.new_page(width=590,height=842)
        page.insert_text((50,90),'Original shipper')
        page.insert_text((50,180),'Original consignee')
        marks=[dict(id=1,page=0,rect=fitz.Rect(48,76,180,94),kind='Perubahan'),dict(id=2,page=0,rect=fitz.Rect(48,166,180,184),kind='Perubahan')]
        host=SimpleNamespace(waybill_mode=True,ref_view=SimpleNamespace(pdf=ref),ref_path=ref_path,exam_view=SimpleNamespace(pdf=source),rule_mode=SimpleNamespace(currentData=lambda:'waybill_one'),exam_marks=marks,diffs=[SimpleNamespace(field='Shipper',kind='Perubahan',apply=True),SimpleNamespace(field='Consignee',kind='Perubahan',apply=False)],note_overrides={'group:0:shipper':'SELECTED SHIPPER NOTE','group:0:consignee':'UNSELECTED CONSIGNEE NOTE'},default_correction_note=lambda n:'DEFAULT')
        host.grouped_correction_notes=lambda **kw:_grouped_method()(host,**kw)
        for chosen in (0,1,None):
            for i,d in enumerate(host.diffs):d.apply=i==chosen
            groups=host.grouped_correction_notes(include_unchecked=True)
            assert [g['numbers'] for g in groups]==([] if chosen is None else [[chosen+1]])
            for mode in ('margin','inline'):
                target=tmp_path/f'{chosen}-{mode}.pdf'
                if mode=='margin':_writer()(host,target,include_unchecked=True,allow_empty=True)
                else:write_inline_corrections(source,groups,marks,target)
                with fitz.open(target) as pdf:
                    text=' '.join(' '.join(p.get_text().split()) for p in pdf)
                    assert ('SELECTED SHIPPER NOTE' in text)==(chosen==0)
                    assert ('UNSELECTED CONSIGNEE NOTE' in text)==(chosen==1)
                    assert 'Original shipper' in text and 'Original consignee' in text


def test_results_panel_filters_selected_fields():
    host=SimpleNamespace(export_annotation_list=MockList(),export_annotation_search=MockText(),stage2_info=MockText(),has_compared=True,diffs=[SimpleNamespace(field='Shipper',apply=True),SimpleNamespace(field='Consignee',apply=False)],stage2_annotations={},stage2_visibility={},match_switch=SimpleNamespace(isChecked=lambda:False),_filter_export_annotations=lambda x:None)
    for chosen in (0,1,None):
        for i,d in enumerate(host.diffs):d.apply=i==chosen
        method('_refresh_export_annotations')(host)
        assert len(host.export_annotation_list.items)==1
        assert host.export_annotation_list.items[0].value==(None if chosen is None else ('difference',host.diffs[chosen].field))

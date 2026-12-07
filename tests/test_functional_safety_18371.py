"""Regression coverage for exact-sample eligibility and stale UI state."""
import copy
from types import SimpleNamespace
import pymupdf as fitz
import pytest
from test_full_integration_18370 import sample
from test_matched_results_panel_18363 import method
from docmatch_app.templates.template_catalog import write_catalog, duplicate_template
from docmatch_app.templates.template_integration import compatible_templates, check_template
from docmatch_app.templates.template_validation import validate_sample, passed_record


def test_only_matching_pdf_and_selected_fields_are_offered(sample,tmp_path):
    pdf,t=sample
    other=tmp_path/'other.pdf'
    with fitz.open() as doc:
        doc.new_page(width=600,height=800).insert_text((40,120),'COMPANY ABC')
        doc.save(other)
    assert pdf.read_bytes()!=other.read_bytes()
    t2=duplicate_template(t,'Other PDF')
    report=validate_sample(other,t2,{'Shipper':'COMPANY ABC'},tmp_path/'other_preview.pdf')
    assert report['ready']
    t2['validation']=passed_record(report,t2,True)
    draft=duplicate_template(t,'Unvalidated')
    catalog=tmp_path/'catalog.json'
    write_catalog(catalog,{'schema_version':1,'drafts':[t,t2,draft]})
    assert compatible_templates('waybill_one',pdf,{'Shipper'},catalog)==[t]
    assert compatible_templates('waybill_one',other,{'Shipper'},catalog)==[t2]
    assert compatible_templates('waybill_one',pdf,{'Consignee'},catalog)==[]
    assert compatible_templates('waybill_one',pdf,set(),catalog)==[]
    assert compatible_templates('waybill_msc',pdf,{'Shipper'},catalog)==[]
    result=compatible_templates('waybill_one',pdf,{'Shipper'},catalog)[0]
    result['name']='Local mutation'
    assert compatible_templates('waybill_one',pdf,{'Shipper'},catalog)==[t]
    pdf.write_bytes(pdf.read_bytes()+b'\n')
    assert compatible_templates('waybill_one',pdf,{'Shipper'},catalog)==[]
    with pytest.raises(ValueError):check_template(t,'waybill_one',pdf)


def test_reset_clears_all_overlays_and_preview():
    events=[]
    def viewer():
        return SimpleNamespace(pdf=True,marks=[1],match_marks=[2],stage2_marks=[3],hidden_stage2_fields={'Shipper'},mark_field_map={1:'Shipper'},render=lambda:events.append('render'))
    host=SimpleNamespace(has_compared=True,_active_template={'id':'draft-x'},_template_review_fields={'Shipper'},_template_protected={0:[[1,2,3,4]]},diffs=[1],ref_view=viewer(),exam_view=viewer(),correction_preview=SimpleNamespace(clear=lambda:events.append('clear preview')),autosave_timer=SimpleNamespace(stop=lambda:events.append('stop')),list=SimpleNamespace(clear=lambda:events.append('clear list')),export_annotation_list=SimpleNamespace(clear=lambda:events.append('clear export')),detail=SimpleNamespace(setText=lambda text:events.append(text)),_update_stage1_bulk_button=lambda:events.append('bulk'))
    buttons=('apply_btn','pdf_btn','report_btn','editor_btn','manual_check_btn','notes_btn','hybrid_btn','inspector_validation_btn')
    disabled=[]
    for b in buttons:setattr(host,b,SimpleNamespace(setEnabled=lambda state,b=b:disabled.append((b,state))))
    method('reset_comparison')(host)
    assert not host.has_compared and not host.diffs and host._active_template is None
    assert not host._template_protected and not host._template_review_fields
    for v in (host.ref_view,host.exam_view):
        assert not (v.marks or v.match_marks or v.stage2_marks or v.hidden_stage2_fields or v.mark_field_map)
    assert events.count('render')==2 and 'clear preview' in events
    assert disabled==[(b,False) for b in buttons]


def test_qt_inspection_reset(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.inspection.inspection_main import Window
    app=QApplication.instance() or QApplication([])
    ui=Window();ui.show();app.processEvents()
    try:
        p=tmp_path/'sample.pdf'
        with fitz.open() as d:d.new_page();d.save(p)
        ui.ref_view.load(p,[]);ui.exam_view.load(p,[])
        ui.has_compared=True;ui._active_template={'id':'draft-test'}
        ui.template_override_check.setChecked(not ui.template_override_check.isChecked())
        app.processEvents()
        assert not ui.has_compared and ui._active_template is None
        assert not ui.pdf_btn.isEnabled() and ui.correction_preview.pdf is None
        assert not ui.correction_preview.export_btn.isEnabled()
    finally:ui.close();app.processEvents()

@pytest.mark.parametrize('consent',[True,False])
def test_fallback_requires_explicit_consent(monkeypatch,consent):
    from docmatch_app.templates import template_integration
    monkeypatch.setattr(template_integration,'compatible_templates',lambda *a:[])
    choose=method('_choose_validated_template')
    questions=[]
    def question(*args):
        questions.append(args)
        return 1 if consent else 2
    choose.__globals__['QMessageBox']=SimpleNamespace(question=question,StandardButton=SimpleNamespace(Yes=1,No=2))
    host=SimpleNamespace(rule_mode=SimpleNamespace(currentData=lambda:'waybill_one'),waybill_fields={'Shipper'})
    assert choose(host,'sample.pdf')==(consent,None)
    assert len(questions)==1 and questions[0][-1]==2


def test_cancel_template_selection_never_falls_back(sample,monkeypatch):
    from docmatch_app.templates import template_integration
    pdf,t=sample
    monkeypatch.setattr(template_integration,'compatible_templates',lambda *a:[t])
    choose=method('_choose_validated_template')
    choose.__globals__['QInputDialog']=SimpleNamespace(getItem=lambda *a:('',False))
    host=SimpleNamespace(rule_mode=SimpleNamespace(currentData=lambda:'waybill_one'),waybill_fields={'Shipper'})
    assert choose(host,pdf)==(False,None)

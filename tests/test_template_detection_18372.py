"""PDF B detector: independent evidence, variant ambiguity, and exact-sample gates."""
from pathlib import Path
from types import SimpleNamespace
import shutil
import os
import pymupdf as fitz
import pytest
from docmatch_app.templates import template_detection as td
from docmatch_app.templates.template_catalog import default_catalog, duplicate_template, write_catalog
from test_full_integration_18370 import sample
from test_matched_results_panel_18363 import method

CARRIER={
 'anl':'ANL Singapore Pte Ltd | Number of Original Waybills',
 'evg':'Evergreen Line', 'gsl':'Gold Star Line',
 'one':'Particulars declared by shipper but not acknowledged by the carrier | CNTR. NOS.',
 'maersk':'MAEU SCAC', 'meratus':'Meratus | Received by the carrier',
 'msc':'MEDITERRANEAN SHIPPING COMPANY S.A.',
}

def form(path, carrier, *, ship_y=60, notify_x=40, notify_y=210, extra='', rider=False, title='SEA WAYBILL', second_text=None):
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        p.insert_text((350,25),title,fontsize=10)
        p.insert_text((40,ship_y),'Shipper:',fontsize=10)
        p.insert_text((40,115),'Consignee:',fontsize=10)
        p.insert_text((notify_x,notify_y),'Notify Party:',fontsize=10)
        p.insert_text((40,340),'Port of Loading / Port of Discharge',fontsize=10)
        p.insert_text((40,370),carrier,fontsize=9)
        if extra:p.insert_text((40,410),extra,fontsize=9)
        if rider or second_text:
            p=d.new_page(width=600,height=800);p.insert_text((40,60),second_text or 'RIDER PAGE - CONTAINER NUMBERS')
        d.save(path)
    return path

@pytest.mark.parametrize('carrier,variant,opts',[
 ('anl','anl-standard',{}),('evg','evg-native',{}),('gsl','gsl-standard',{}),('one','one-standard',{}),
 ('maersk','maersk-draft',{}),('maersk','maersk-final',{'notify_x':320}),
 ('meratus','meratus-bl',{'ship_y':22}),('meratus','meratus-swb',{}),
 ('msc','msc-front',{}),('msc','msc-rider',{'rider':True}),
])
def test_native_variants(tmp_path,carrier,variant,opts):
    p=form(tmp_path/'misleading_name_MSC_DRAFT.pdf',CARRIER[carrier],**opts)
    r=td.detect_pdf(p);assert r.status=='recognized',r
    assert r.variant==variant
    assert next(t for t in default_catalog() if t['id']==variant)['profile']==r.profile

@pytest.mark.parametrize('profile,variant',[('waybill_evergreen','evg-type3'),('waybill_msc','msc-type3'),('waybill_gsl','gsl-standard')])
def test_type3_requires_existing_glyph_geometry_detector(tmp_path,monkeypatch,profile,variant):
    p=form(tmp_path/'native.pdf',CARRIER['anl'])
    monkeypatch.setattr(fitz.Page,'get_fonts',lambda self:[(1,'','Type3')])
    monkeypatch.setattr(td,'_type3_layout_profile',lambda p:profile)
    assert td.detect_pdf(p).variant==variant
    monkeypatch.setattr(td,'_type3_layout_profile',lambda p:None)
    assert td.detect_pdf(p).status=='unknown'


def test_visual_meratus_requires_existing_verification(tmp_path,monkeypatch):
    p=tmp_path/'visual.pdf'
    with fitz.open() as d:d.new_page();d.save(p)
    monkeypatch.setattr('docmatch_app.carriers.meratus.meratus_visual.is_visual_meratus',lambda p:True)
    assert td.detect_pdf(p).variant=='meratus-visual'
    assert not td.detect_pdf(p,allow_visual=False).recognized
    monkeypatch.setattr('docmatch_app.carriers.meratus.meratus_visual.is_visual_meratus',lambda p:False)
    assert not td.detect_pdf(p).recognized


def test_conflicting_carriers_and_missing_variant(tmp_path):
    p=form(tmp_path/'ambiguous.pdf',CARRIER['anl'],extra=CARRIER['msc'])
    assert td.detect_pdf(p).status=='ambiguous'
    p=form(tmp_path/'unknown_variant.pdf',CARRIER['maersk'],notify_y=310)
    r=td.detect_pdf(p);assert r.status=='profile_only' and r.profile=='waybill_maersk' and r.variant is None
    assert td.auto_preset(r,'hybrid',False)=='hybrid'


def test_filename_and_second_page_do_not_select_carrier(tmp_path):
    p=form(tmp_path/'MAERSK_FINAL.pdf','Generic carrier',second_text=CARRIER['maersk'])
    assert not td.detect_pdf(p).recognized
    p=form(tmp_path/'reference.pdf',CARRIER['anl'],title='SHIPPING INSTRUCTION',extra='Sea Waybill')
    assert not td.detect_pdf(p).recognized
    p=tmp_path/'letter.pdf'
    with fitz.open() as d:
        pg=d.new_page();pg.insert_text((30,50),'Sea Waybill Shipper Consignee Notify Party Port of Loading Port of Discharge')
        pg.insert_text((30,70),CARRIER['anl']);d.save(p)
    assert not td.detect_pdf(p).recognized


def test_rotated_encrypted_invalid_and_too_many_pages(tmp_path):
    p=tmp_path/'rotated.pdf'
    with fitz.open() as d:d.new_page().set_rotation(90);d.save(p)
    assert td.detect_pdf(p).status=='unsupported'
    p=tmp_path/'encrypted.pdf'
    with fitz.open() as d:d.new_page();d.save(p,encryption=fitz.PDF_ENCRYPT_AES_256,user_pw='test',owner_pw='owner')
    assert td.detect_pdf(p).status=='unsupported'
    p=tmp_path/'long.pdf'
    with fitz.open() as d:
        for _ in range(11):d.new_page()
        d.save(p)
    assert td.detect_pdf(p).status=='unsupported'
    p=tmp_path/'bad.pdf';p.write_text('not a pdf')
    assert td.detect_pdf(p).status=='error'


def test_manual_preset_and_unknown_are_preserved():
    r=td.Detection('waybill_one','one-standard','recognized')
    assert td.auto_preset(r,'hybrid',False)=='waybill_one'
    assert td.auto_preset(r,'waybill_msc',True)=='waybill_msc'
    assert td.auto_preset(r,'visual',True)=='visual'
    assert td.auto_preset(td.Detection(),'waybill_msc',False)=='waybill_msc'


def test_draft_recommendation_never_reuses_new_pdf(sample,tmp_path):
    p,t=sample;catalog=tmp_path/'catalog.json';unvalidated=duplicate_template(t)
    write_catalog(catalog,{'schema_version':1,'drafts':[t,unvalidated]})
    assert td.draft_recommendation('waybill_one',p,{'Shipper'},catalog)==('unique',[t])
    assert td.draft_recommendation('waybill_one',p,{'Consignee'},catalog)==('none',[])
    assert td.draft_recommendation('waybill_msc',p,{'Shipper'},catalog)==('none',[])
    other=tmp_path/'new.pdf';other.write_bytes(p.read_bytes()+b'\n')
    assert td.draft_recommendation('waybill_one',other,{'Shipper'},catalog)==('none',[])
    t2=duplicate_template(t,'Another valid draft')
    from docmatch_app.templates.template_validation import fingerprint
    t2['validation']=dict(t['validation'],fingerprint=fingerprint(t2))
    write_catalog(catalog,{'schema_version':1,'drafts':[t,t2,unvalidated]})
    assert td.draft_recommendation('waybill_one',p,{'Shipper'},catalog)==('multiple',[t,t2])


REAL=[('ANL_DRAFT SWB 26BX3AL1A.pdf','anl-standard'),('ANL_DRAFT SWB 26BX3AL5F.pdf','anl-standard'),('ANL_SWB_26B63EM4 (DRAFT).pdf','anl-standard'),('CNC_SWB 26B92HK1 (FINAL).pdf','anl-standard'),('SWB 26BY2MY1A (DRAFT).pdf','evg-type3'),('SWB_26BY8ZA1A (DRAFT).pdf','msc-type3'),('SWB_26BX7CL1 (DRAFT).pdf','maersk-final'),('DRAFT SWB 26B93PG1.pdf','meratus-visual')]
@pytest.mark.parametrize('filename,variant',REAL)
def test_original_samples_renamed(tmp_path,filename,variant):
    source=Path(os.environ.get('DOCMATCH_DETECTION_SAMPLES','/mnt/data'))/filename
    if not source.is_file():pytest.skip('Optional original PDF not shipped')
    if variant=='meratus-visual':
        from docmatch_app.ocr.gsl_ocr import ocr_status
        if not ocr_status()[0]:pytest.skip('Existing optional OCR runtime unavailable')
    p=tmp_path/'wrong_carrier.pdf';shutil.copyfile(source,p)
    assert td.detect_pdf(p).variant==variant

@pytest.mark.parametrize('filename',['PL 26B93PG1.pdf','PL 26BY2MY1A.pdf','PL_26BX7CL1.pdf','PL_26BY8ZA1A.pdf','SI_26B93PG1.pdf','SI_26BX7CL1.pdf','SI_26BY2MY1A.pdf','SI_26BY8ZA1A.pdf'])
def test_original_reference_not_detected(filename):
    p=Path(os.environ.get('DOCMATCH_DETECTION_SAMPLES','/mnt/data'))/filename
    if not p.is_file():pytest.skip('Optional original PDF not shipped')
    assert not td.detect_pdf(p).recognized


def test_changed_pdf_blocks_run(tmp_path):
    p=tmp_path/'changed.pdf';p.write_bytes(b'changed')
    events=[]
    fn=method('_confirm_exam_detection')
    fn.__globals__['file_hash']=lambda p:'new'
    fn.__globals__['QMessageBox']=SimpleNamespace(warning=lambda *a:events.append('warning'))
    host=SimpleNamespace(exam_path=p,_exam_detection_hash='old',_invalidate_changed_exam=lambda:events.append('invalidate'))
    assert not fn(host)
    assert events==['invalidate','warning']


def test_qt_detection_flow(tmp_path,monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.inspection.inspection_main import Window
    app=QApplication.instance() or QApplication([])
    ui=Window();ui.show();app.processEvents()
    try:
        p=form(tmp_path/'source.pdf',CARRIER['one']);ui.exam_path=p
        ui._refresh_exam_detection(p,auto_apply=True)
        assert ui.rule_mode.currentData()=='waybill_one'
        assert 'Standard ONE' in ui.exam_detection_label.text()
        ui.rule_mode.setCurrentIndex(ui.rule_mode.findData('waybill_msc'));ui._manual_exam_mode()
        ui._refresh_exam_detection(p,auto_apply=True)
        assert ui.rule_mode.currentData()=='waybill_msc' and ui.use_detected_btn.isEnabled()
        ui._use_detected_profile();assert ui.rule_mode.currentData()=='waybill_one'
    finally:ui.close();app.processEvents()


def test_source_and_build_wiring():
    root=Path(__file__).resolve().parents[1]
    src=(root/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding="utf-8");workspace=(root/'src/docmatch_app/ui/template_manager/template_workspace.py').read_text(encoding="utf-8");build=(root/'scripts/build/build_portable.bat').read_text(encoding="utf-8")
    assert 'self._refresh_exam_detection(path, auto_apply=True)' in src
    assert 'if not self._confirm_exam_detection():return' in src
    assert 'self.rule_mode.activated.connect(self._manual_exam_mode)' in src
    assert 'self.select_template(result.variant)' in workspace
    assert '--hidden-import docmatch_app.templates.template_detection' in build
    assert 'template_detection.py' in build
    assert set(td.VARIANTS)=={t['id'] for t in default_catalog()}

@pytest.mark.parametrize('filename,variant',[
 ('Koreksi_ONEYJKTG94494400_draft_20261109183141 1.pdf','one-standard'),
 ('Koreksi_MAERSK_SWB_26B72VN2B (DRAFT).pdf','maersk-draft'),
 ('Koreksi_MERATURS_BL 25B43TL1 (DRAFT).pdf','meratus-bl'),
 ('Koreksi_MERATUS_JKT26104490 SWB_with_TnC.pdf','meratus-swb'),
 ('Koreksi_MSC_MEDUKU761202\u00a0R1.pdf','msc-front'),
 ('Koreksi_MSC_SWB_26BX8ZA1 (DRAFT).pdf','msc-rider'),
])
def test_secondary_corrected_pdf_samples(filename,variant):
    # These are previously exported PDFs, NOT original extraction fixtures.
    p=Path(os.environ.get('DOCMATCH_DETECTION_SAMPLES','/mnt/data'))/filename
    if not p.is_file():pytest.skip('Optional corrected PDF not shipped')
    assert td.detect_pdf(p).variant==variant

@pytest.mark.parametrize('consent',[True,False])
def test_mismatch_requires_consent_even_manual(tmp_path,consent):
    p=tmp_path/'source.pdf';p.write_bytes(b'pdf')
    fn=method('_confirm_exam_detection');fn.__globals__['file_hash']=lambda p:'same'
    calls=[]
    fn.__globals__['QMessageBox']=SimpleNamespace(question=lambda *args:(calls.append(args) or (1 if consent else 2)),StandardButton=SimpleNamespace(Yes=1,No=2))
    host=SimpleNamespace(exam_path=p,_exam_detection_hash='same',_exam_detection=td.Detection('waybill_one','one-standard','recognized'),_exam_mode_manual=True,rule_mode=SimpleNamespace(currentData=lambda:'waybill_msc',currentText=lambda:'MSC'))
    assert fn(host)==consent and calls[0][-1]==2


def test_redetect_changed_file_invalidates_export():
    events=[]
    host=SimpleNamespace(exam_path='source.pdf',_exam_detection_hash='old',_invalidate_changed_exam=lambda:events.append('reset'))
    def refresh(*a,**k):host._exam_detection_hash='new'
    host._refresh_exam_detection=refresh
    method('_redetect_exam')(host)
    assert events[0]=='reset'

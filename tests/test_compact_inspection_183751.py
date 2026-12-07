"""Compact inspection layout: logic/source contracts and optional real Qt smoke."""
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from test_wizard_header_height_18359 import _window_method

ROOT=Path(__file__).resolve().parents[1]
SOURCE=(ROOT/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')

class Grid:
    def __init__(self):self.calls=[]
    def horizontalSpacing(self):return 8
    def removeWidget(self,w):self.calls.append(('remove',w))
    def addWidget(self,w,*args):self.calls.append(('add',w,args))

def control(width):
    return NS(sizeHint=lambda:NS(width=lambda:width))

def host():
    checkbox=control(320);checkbox.checked=True
    label=NS(text=lambda:'status',fontMetrics=lambda:NS(horizontalAdvance=lambda t:200))
    return NS(_step2_options=Grid(),_step2_options_inline=False,
              template_override_check=checkbox,exam_detection_label=label,
              use_detected_btn=control(135),redetect_btn=control(130),
              _step2_detection=NS(layout=lambda:NS(spacing=lambda:4)))


def test_wide_compacts_without_recreating_widgets():
    h=host();reflow=_window_method('_reflow_step2_options')
    reflow(h,1000)
    assert h._step2_options_inline
    assert h._step2_options.calls[-2:]==[
        ('add',h.template_override_check,(0,0)),('add',h._step2_detection,(0,1))]
    assert h.template_override_check.checked
    reflow(h,1000)
    assert len(h._step2_options.calls)==4  # no unnecessary re-layout


def test_narrow_and_long_status_fall_back_without_hiding_controls():
    h=host();reflow=_window_method('_reflow_step2_options')
    reflow(h,1000);reflow(h,700)
    assert not h._step2_options_inline
    assert h._step2_options.calls[-2:]==[
        ('add',h.template_override_check,(0,0,1,2)),('add',h._step2_detection,(1,0,1,2))]
    reflow(h,1000)
    h.exam_detection_label.fontMetrics=lambda:NS(horizontalAdvance=lambda t:600)
    reflow(h,1000)
    assert not h._step2_options_inline
    assert h.template_override_check.checked


def test_compact_styles_are_scoped_and_keep_font():
    assert "step2.setObjectName('compareToolbar')" in SOURCE
    assert 'step2_layout.setContentsMargins(2,2,2,2)' in SOURCE
    assert 'step2_layout.setSpacing(3)' in SOURCE
    assert 'lay.setContentsMargins(6,4,6,5); lay.setSpacing(3)' in SOURCE
    assert 'QWidget#compareToolbar QPushButton,QWidget#paperPanel QPushButton,QFrame#inspectorPane QPushButton' in SOURCE
    assert 'font-family:Segoe UI,Arial;font-size:12px' in SOURCE
    assert 'self.exam_detection_label.setWordWrap(True)' in SOURCE
    assert 'layout.heightForWidth(stack.contentsRect().width())' in SOURCE
    for signal in ('self.run_btn.clicked.connect(self.run)',
                   'self.template_override_check.toggled.connect(self._template_choice_changed)',
                   'self.use_detected_btn.clicked.connect(self._use_detected_profile)',
                   'self.redetect_btn.clicked.connect(self._redetect_exam)',
                   'self.match_switch.toggled.connect(self.toggle_matched_values)'):
        assert signal in SOURCE


def test_qt_compact_header_geometry(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QPoint
    from docmatch_app.ui.inspection.inspection_main import Window
    app=QApplication.instance() or QApplication([])
    ui=Window();ui.show()
    try:
        ui.reference_mode='pl_si'
        ui.rule_mode.setCurrentIndex(ui.rule_mode.findData('waybill_msc'))
        ui.show_step(1);ui.resize(1800,900)
        ui.exam_detection_label.setText('Deteksi PDF B: MSC · Type3 · preset sesuai')
        for _ in range(3):app.processEvents();ui._sync_wizard_toolbar_height()
        app.processEvents()
        assert ui._step2_options_inline
        wide=ui.wizard_stack.height()
        ui.template_override_check.setChecked(True)
        ui.exam_detection_label.setText('Deteksi PDF B: '+('pesan panjang untuk verifikasi manual '*12))
        ui.resize(1024,768)
        for _ in range(3):app.processEvents();ui._sync_wizard_toolbar_height()
        app.processEvents()
        assert not ui._step2_options_inline
        assert ui.template_override_check.isChecked()
        assert ui.wizard_stack.height()>wide
        page=ui.wizard_stack.currentWidget()
        for widget in (ui.template_override_check,ui.exam_detection_label,ui.use_detected_btn,ui.redetect_btn,ui.run_btn):
            assert widget.isVisible()
            pos=widget.mapTo(page,QPoint(0,0))
            assert pos.y()>=0 and pos.y()+widget.height()<=page.height()
            assert pos.x()>=0 and pos.x()+widget.width()<=page.width()
        assert ui.exam_detection_label.heightForWidth(ui.exam_detection_label.width())<=ui.exam_detection_label.height()
        ui.reference_mode='swb';ui.mode_changed();app.processEvents()
        assert ui.reference_profile_bar.isVisible()
        ui.show_step(2);app.processEvents()
        assert not ui.wizard_stack.isVisible()
    finally:ui.close();app.processEvents()

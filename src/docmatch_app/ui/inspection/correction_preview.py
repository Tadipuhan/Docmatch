"""Integrated step-3 correction review for DocMatch.

Shows a single examined-document PDF with vector margin notes on the right,
using the same writer/geometry as the exported PDF. The notes are editable
in-place; source PDFs and comparison fields are never modified.
"""
from __future__ import annotations
from docmatch_app.utils.performance import measure as _perf_measure

from pathlib import Path
from docmatch_app.utils.preview_cache import PreviewCache
from docmatch_app.utils.render_resolution import preview_pixel_ratio
from docmatch_app.app.paths import project_root
import json
import sys

import pymupdf as fitz
from PySide6.QtCore import Qt, QTimer, QEvent, QProcess, Signal, QRect, QPoint, QSettings
from PySide6.QtGui import QImage, QPixmap, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QScrollArea, QPlainTextEdit, QMessageBox, QFileDialog, QApplication,
    QRubberBand, QInputDialog, QSizePolicy, QComboBox,
)

from docmatch_app.annotations.correction_note_layout import note_box_layout, NOTE_MARGIN
from docmatch_app.annotations.inline_correction_callouts import FONT_SIZE as INLINE_NOTE_FONT_SIZE
from docmatch_app.services.export_naming import correction_pdf_filename
from docmatch_app.annotations.manual_inline_selection import selected_text, create_operation


class CompactEditor(QPlainTextEdit):
    """Single box editor: the mouse wheel must not scroll hidden content."""
    def wheelEvent(self, event):
        event.ignore()

    def content_height_px(self):
        # QPlainTextDocumentLayout.documentSize().height() reports visual
        # line count, not pixels. Sum actual wrapped block geometry instead.
        block = self.document().begin()
        height = 0.0
        while block.isValid():
            height += self.blockBoundingRect(block).height()
            block = block.next()
        return height




class DraggableInlineEditor(CompactEditor):
    moved = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_active = False
        self._drag_origin = QPoint()
        self._start_geom = QRect()
        self._move_payload = None

    def set_move_payload(self, payload):
        self._move_payload = payload
        self.setToolTip((self.toolTip() + '\nSeret bagian atas kotak untuk memindahkan posisi anotasi.').strip())

    def mousePressEvent(self, event):
        if (event.button() == Qt.MouseButton.LeftButton and
                event.position().y() <= min(14, self.height())):
            self._drag_active = True
            self._drag_origin = event.globalPosition().toPoint()
            self._start_geom = QRect(self.geometry())
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_active:
            delta = event.globalPosition().toPoint() - self._drag_origin
            self.setGeometry(self._start_geom.translated(delta))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_active and event.button() == Qt.MouseButton.LeftButton:
            self._drag_active = False
            self.setCursor(Qt.CursorShape.IBeamCursor)
            delta = self.geometry().topLeft() - self._start_geom.topLeft()
            if (abs(delta.x()) >= 3 or abs(delta.y()) >= 3) and self._move_payload is not None:
                payload = dict(self._move_payload)
                payload['dx_px'] = delta.x()
                payload['dy_px'] = delta.y()
                payload['widget_x'] = self.geometry().x()
                payload['widget_y'] = self.geometry().y()
                self.moved.emit(payload)
            event.accept()
            return
        super().mouseReleaseEvent(event)
class CalloutGrabHandle(QLabel):
    """Preview-only grip; drag the complete card outline, not the text editor."""
    moved = Signal(object)

    def __init__(self, canvas, payload):
        super().__init__('✥', canvas)
        self.payload = payload
        self.origin = None
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, canvas)
        self.band.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.band.hide()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet('QLabel {background:#850D1C;color:white;border:1px solid white;border-radius:3px;font-size:16px;font-weight:bold;}')
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip('Geser kotak koreksi: klik, tahan, lalu seret')
        self.setAccessibleName('Pegangan geser kotak koreksi')

    def mousePressEvent(self,event):
        if event.button() != Qt.MouseButton.LeftButton: return
        self.origin = event.globalPosition().toPoint()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        r = fitz.Rect(self.payload['rect']); z = self.payload['display_zoom']
        self.start = QRect(round(r.x0*z),round(r.y0*z),round(r.width*z),round(r.height*z))
        self.band.setGeometry(self.start); self.band.show(); event.accept()

    def mouseMoveEvent(self,event):
        if self.origin is not None:
            self.band.setGeometry(self.start.translated(event.globalPosition().toPoint()-self.origin)); event.accept()

    def mouseReleaseEvent(self,event):
        if self.origin is None: return
        delta = event.globalPosition().toPoint()-self.origin
        self.origin=None; self.band.hide(); self.setCursor(Qt.CursorShape.OpenHandCursor)
        if abs(delta.x())>=3 or abs(delta.y())>=3:
            self.moved.emit(dict(self.payload,dx_px=delta.x(),dy_px=delta.y()))
        event.accept()

    def hideEvent(self,event):
        self.origin=None; self.band.hide()
        super().hideEvent(event)

    def deleteLater(self):
        self.band.deleteLater()
        super().deleteLater()


class CalloutResizeHandle(CalloutGrabHandle):
    """Bottom-right grip: adjust both dimensions, without editing note text."""
    def __init__(self, canvas, payload):
        super().__init__(canvas, payload)
        self.setText('↘')
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip('Ubah lebar dan tinggi kotak: klik-tahan lalu seret sudut ini')
        self.setAccessibleName('Pegangan ubah ukuran kotak koreksi')

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            delta = event.globalPosition().toPoint()-self.origin
            z = self.payload['display_zoom']
            r = QRect(self.start)
            r.setWidth(max(round(45*z), self.start.width()+delta.x()))
            r.setHeight(max(round(26*z), self.start.height()+delta.y()))
            self.band.setGeometry(r)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.origin is None: return
        delta = event.globalPosition().toPoint()-self.origin
        self.origin=None; self.band.hide()
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        if abs(delta.x())>=3 or abs(delta.y())>=3:
            self.moved.emit(dict(self.payload, resize=True, dx_px=delta.x(), dy_px=delta.y()))
        event.accept()


class DragTextCanvas(QLabel):
    """Draw a transient rectangle on the PDF preview; never modify source."""
    selectionMade = Signal(object)
    clicked = Signal(object)

    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self.drag_enabled = False
        self.click_enabled = False
        self._origin = None
        self._press_pos = None
        self._rubber = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self._rubber.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._rubber.hide()

    def _sync_cursor(self):
        if self.drag_enabled:
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self.click_enabled:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def set_drag_enabled(self, value):
        self.drag_enabled = bool(value)
        if not value:
            self._origin = None
            self._rubber.hide()
        self._sync_cursor()

    def set_click_enabled(self, value):
        self.click_enabled = bool(value)
        self._sync_cursor()

    def mousePressEvent(self,event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()
        if self.drag_enabled and event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._rubber.setGeometry(QRect(self._origin,self._origin).normalized())
            self._rubber.show()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self._origin is not None:
            self._rubber.setGeometry(QRect(self._origin,event.position().toPoint()).normalized())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        if self._origin is not None and event.button() == Qt.MouseButton.LeftButton:
            rect=QRect(self._origin,event.position().toPoint()).normalized()
            self._origin=None
            self._rubber.hide()
            if rect.width() >= 4 and rect.height() >= 4:
                self.selectionMade.emit((rect.x(),rect.y(),rect.width(),rect.height()))
            event.accept()
            return
        if (self.click_enabled and event.button() == Qt.MouseButton.LeftButton and
                self._press_pos is not None):
            pos = event.position().toPoint()
            delta = pos - self._press_pos
            if abs(delta.x()) < 4 and abs(delta.y()) < 4:
                self.clicked.emit((pos.x(), pos.y()))
                event.accept()
                self._press_pos = None
                return
        self._press_pos = None
        super().mouseReleaseEvent(event)


class CorrectionPreview(QWidget):
    """The third navigation step, not a separate dialog window."""

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.pdf = None
        self._raster_cache = PreviewCache(max_bytes=24*1024*1024, max_entries=3)
        self._move_refresh_timer = QTimer(self)
        self._move_refresh_timer.setSingleShot(True)
        self._move_refresh_timer.setInterval(120)
        self._move_refresh_timer.timeout.connect(self.refresh)
        self.groups = []
        self.page_index = 0
        self.zoom = 1.0
        self.fit_mode = True
        self.editors = []
        self._inline_layout = []
        self._file = host.work / 'review_notes_preview.pdf'
        self._pending_fit = False
        self._render_token = 0
        self._inline_process = None
        self._inline_pending = False
        self._process_generation = None
        self._process_output = None
        self._process_manifest = None
        self._preview_mode = None
        self.manual_check_mode = False
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._shutdown_process)

        root = QVBoxLayout(self)
        root.setContentsMargins(5, 5, 5, 5)
        root.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(6)
        title = QLabel('HASIL KOREKSI  /  CATATAN DAPAT DIEDIT LANGSUNG')
        title.setStyleSheet('font-weight:700;color:#850D1C')
        top.addWidget(title)
        top.addStretch(1)

        # OFF preserves the editable side notes. ON renders concise red
        # on-document callouts with connectors and removal strikethroughs.
        self.inline_switch = QPushButton('Anotasi Langsung: OFF')
        self.inline_switch.setObjectName('inlineNoteSwitch')
        self.inline_switch.setCheckable(True)
        self.inline_switch.setChecked(False)
        self.inline_switch.setToolTip('OFF: edit Catatan Koreksi di panel kanan.\n'
                                      'ON: klik teks merah di halaman PDF untuk langsung mengedit.')
        self.inline_switch.setStyleSheet(
            'QPushButton#inlineNoteSwitch{border:1px solid #B9C2CE;border-radius:14px;'
            'padding:5px 12px;background:#FFFFFF;color:#465466;font-weight:700;}'
            'QPushButton#inlineNoteSwitch:checked{border-color:#850D1C;'
            'background:#850D1C;color:white;}')
        top.addWidget(self.inline_switch)
        self.inline_switch.toggled.connect(self._change_note_style)

        self.leader_style = QComboBox()
        self.leader_style.addItem('Hybrid', 'hybrid')
        self.leader_style.addItem('Curved', 'curved')
        saved = QSettings('DocMatch', 'DocMatch').value('preview/meratus_leader_style', 'hybrid')
        self.leader_style.setCurrentIndex(1 if saved == 'curved' else 0)
        self.leader_style.setToolTip('Gaya garis anotasi SWB')
        self.leader_style.setEnabled(False)
        top.addWidget(self.leader_style)
        self.leader_style.currentIndexChanged.connect(self._leader_style_changed)

        selection_info = QLabel('Catatan: sesuai centang Tahap 1')
        top.addWidget(selection_info)

        self.manual_check_switch = QPushButton('Ceklis Manual: OFF')
        self.manual_check_switch.setObjectName('manualCheckSwitch')
        self.manual_check_switch.setCheckable(True)
        self.manual_check_switch.setToolTip('Aktifkan lalu klik pada PDF untuk menempatkan ceklis merah manual pada posisi yang Anda tentukan sendiri.')
        self.manual_check_switch.toggled.connect(self._manual_check_mode_changed)
        self.manual_check_switch.setStyleSheet(
            'QPushButton#manualCheckSwitch{border:1px solid #B9C2CE;border-radius:14px;'
            'padding:5px 12px;background:#FFFFFF;color:#465466;font-weight:700;}'
            'QPushButton#manualCheckSwitch:checked{border-color:#850D1C;'
            'background:#FFF4F5;color:#850D1C;}')
        top.addWidget(self.manual_check_switch)
        self.undo_manual_check_btn = QPushButton('Hapus Ceklis')
        self.undo_manual_check_btn.setToolTip('Hapus ceklis manual terakhir pada halaman ini.')
        self.undo_manual_check_btn.setEnabled(False)
        self.undo_manual_check_btn.clicked.connect(self._undo_last_manual_check)
        top.addWidget(self.undo_manual_check_btn)

        self.previous = QPushButton('‹')
        self.next = QPushButton('›')
        self.counter = QLabel('0 / 0')
        self.zoom_out = QPushButton('−')
        self.zoom_in = QPushButton('+')
        self.fit_button = QPushButton('Lebar')
        for widget in (self.previous, self.counter, self.next,
                       self.zoom_out, self.zoom_in, self.fit_button):
            top.addWidget(widget)
        root.addLayout(top)

        self.scroll = QScrollArea()
        self.scroll.setObjectName('correctionScroll')
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.scroll.setStyleSheet('QScrollArea{background:#E9EDF2;border:1px solid #D8DEE5;}')
        self.canvas = DragTextCanvas('Jalankan Bandingkan pada Langkah 2 untuk menampilkan hasil koreksi.')
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas.setStyleSheet('QLabel {background:white;color:#64748B;border:1px solid #CBD5E1;}')
        self.canvas.setMinimumSize(250, 330)
        self.scroll.setWidget(self.canvas)
        self.canvas.selectionMade.connect(self._selection_finished)
        self.canvas.clicked.connect(self._manual_check_clicked)
        self.scroll.viewport().installEventFilter(self)
        root.addWidget(self.scroll, 1)

        bottom = QHBoxLayout()
        self.info = QLabel('Teks yang diketik disimpan dalam sesi dan digunakan saat ekspor.')
        self.info.setStyleSheet('color:#475569')
        self.info.setMinimumWidth(0)
        self.info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        bottom.addWidget(self.info, 1)
        self.select_btn = QPushButton('Drag Teks: ON')
        self.select_btn.setCheckable(True)
        self.select_btn.setChecked(True)
        self.select_btn.setToolTip('Pada mode Anotasi ON, drag huruf/kata pada PDF kemudian pilih Coret, Tambahkan, atau Ganti.')
        self.select_btn.setEnabled(False)
        self.select_btn.toggled.connect(self._selection_mode_changed)
        self.undo_select_btn = QPushButton('Batalkan Drag')
        self.undo_select_btn.setToolTip('Batalkan satu aksi seleksi PDF terakhir. Tidak mengubah teks asli.')
        self.undo_select_btn.setEnabled(False)
        self.undo_select_btn.clicked.connect(self._undo_last_selection)
        bottom.addWidget(self.select_btn)
        bottom.addWidget(self.undo_select_btn)
        self.apply_btn = QPushButton('Perbarui Preview')
        self.export_btn = QPushButton('Ekspor PDF Catatan…')
        self.export_btn.setStyleSheet('background:#850D1C;color:white;font-weight:700')
        bottom.addWidget(self.apply_btn)
        bottom.addWidget(self.export_btn)
        root.addLayout(bottom)

        self.previous.clicked.connect(lambda: self.goto(self.page_index - 1))
        self.next.clicked.connect(lambda: self.goto(self.page_index + 1))
        self.zoom_out.clicked.connect(lambda: self.set_zoom(self.zoom - .12))
        self.zoom_in.clicked.connect(lambda: self.set_zoom(self.zoom + .12))
        self.fit_button.clicked.connect(self.fit_width)
        self.apply_btn.clicked.connect(self.refresh)
        self.export_btn.clicked.connect(self.export_current)
        self._set_navigation(False)


    def _manual_check_mode_changed(self, enabled):
        self.manual_check_mode = bool(enabled)
        self.manual_check_switch.setText('Ceklis Manual: ON' if enabled else 'Ceklis Manual: OFF')
        self._sync_canvas_modes()
        if hasattr(self.host, 'manual_check_btn'):
            self.host.manual_check_btn.blockSignals(True)
            self.host.manual_check_btn.setChecked(bool(enabled))
            self.host.manual_check_btn.blockSignals(False)
        if self.host.ref_path and self.host.exam_path:
            self.host.autosave_timer.start()
        self.info.setText('Mode ceklis manual aktif: klik posisi pada PDF untuk menambahkan ceklis merah.' if enabled
                          else 'Teks yang diketik disimpan dalam sesi dan digunakan saat ekspor.')

    def set_manual_check_mode(self, enabled):
        self.manual_check_switch.setChecked(bool(enabled))

    def _current_page_manual_checks(self):
        return [c for c in getattr(self.host, 'manual_match_checks', []) if int(c.get('page', -1)) == self.page_index]

    def _undo_last_manual_check(self):
        checks = getattr(self.host, 'manual_match_checks', [])
        for idx in range(len(checks) - 1, -1, -1):
            if int(checks[idx].get('page', -1)) == self.page_index:
                checks.pop(idx)
                if self.host.ref_path and self.host.exam_path:
                    self.host.autosave_timer.start()
                self.info.setText('Ceklis manual terakhir pada halaman ini dihapus.')
                self.refresh()
                return

    def _manual_check_clicked(self, canvas_point):
        if not self.manual_check_mode or self.host.exam_view.pdf is None:
            return
        try:
            x, y = canvas_point
            original = self.host.exam_view.pdf[self.page_index]
            px = float(x) / self.zoom
            py = float(y) / self.zoom
            size = 20.0
            height = size * 0.86
            rect = fitz.Rect(px - size / 2.0, py - height / 2.0, px + size / 2.0, py + height / 2.0) & original.rect
            if rect.width < 6 or rect.height < 5:
                return
            getattr(self.host, 'manual_match_checks', []).append({
                'page': self.page_index,
                'kind': 'ManualSame',
                'field': 'Manual Check',
                'rect': list(rect),
            })
            if self.host.ref_path and self.host.exam_path:
                self.host.autosave_timer.start()
            self.info.setText('Ceklis manual ditambahkan. Klik lagi untuk menambah ceklis lain, atau Hapus Ceklis untuk membatalkan.')
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, 'Gagal menambahkan ceklis', str(exc))

    def _sync_canvas_modes(self):
        drag_on = (self.host.waybill_mode and self.inline_switch.isChecked()
                   and self.select_btn.isChecked() and self._preview_mode == 'inline'
                   and not self.manual_check_mode)
        self.canvas.set_drag_enabled(drag_on)
        self.canvas.set_click_enabled(bool(self.manual_check_mode and self.host.waybill_mode and self.pdf is not None))
        self.undo_manual_check_btn.setEnabled(bool(self._current_page_manual_checks()))

    def _selection_mode_changed(self, enabled):
        self.select_btn.setText('Drag Teks: ON' if enabled else 'Drag Teks: OFF')
        self._sync_canvas_modes()

    def _undo_last_selection(self):
        operations=getattr(self.host, 'inline_manual_ops', [])
        if not operations:
            return
        operations.pop()
        if self.host.ref_path and self.host.exam_path:
            self.host.autosave_timer.start()
        self.refresh()

    def _selection_finished(self, canvas_rect):
        # Translate dragged screen pixels into source PDF character geometry.
        if (not self.inline_switch.isChecked() or self._preview_mode != 'inline'
                or not self.select_btn.isChecked() or not self.host.exam_view.pdf):
            return
        try:
            x,y,w,h=canvas_rect
            original=self.host.exam_view.pdf[self.page_index]
            source_rect=fitz.Rect(x/self.zoom,y/self.zoom,
                                  (x+w)/self.zoom,(y+h)/self.zoom) & original.rect
            if source_rect.is_empty:
                return
            text,regions=selected_text(original,source_rect)
            question=QMessageBox(self)
            question.setWindowTitle('Koreksi dari seleksi PDF')
            question.setText('Teks terpilih: '+(text[:250] if text else '(area kosong)'))
            question.setInformativeText('Coret/Hapus menandai teks lama untuk dihapus pada hasil koreksi; '
                                        'PDF sumber tetap utuh. Tambahkan membuat satu kotak merah.')
            delete_btn=question.addButton('Coret / Hapus',QMessageBox.ButtonRole.AcceptRole) if regions else None
            insert_btn=question.addButton('Tambahkan teks',QMessageBox.ButtonRole.ActionRole)
            replace_btn=question.addButton('Ganti teks',QMessageBox.ButtonRole.ActionRole) if regions else None
            question.addButton('Batal',QMessageBox.ButtonRole.RejectRole)
            question.exec()
            chosen=question.clickedButton()
            if chosen is delete_btn and delete_btn is not None:
                kind='delete'
            elif chosen is replace_btn and replace_btn is not None:
                kind='replace'
            elif chosen is insert_btn:
                kind='insert'
            else:
                return
            replacement=''
            if kind != 'delete':
                replacement,accepted=QInputDialog.getMultiLineText(
                    self,'Teks '+('Pengganti' if kind=='replace' else 'Tambahan'),
                    'Tulis isi koreksi (Enter dan huruf besar/kecil dipertahankan):','')
                if not accepted or not replacement.strip():
                    return
            operation=create_operation(original,source_rect,kind,replacement,
                                       source_text=text,source_rects=regions)
            self.host.inline_manual_ops.append(operation)
            if self.host.ref_path and self.host.exam_path:
                self.host.autosave_timer.start()
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self,'Gagal menyeleksi PDF',str(exc))

    def _leader_style_changed(self, _index):
        QSettings('DocMatch', 'DocMatch').setValue('preview/meratus_leader_style', self.leader_style.currentData())
        if self.inline_switch.isChecked():
            self.refresh()

    def _change_note_style(self, enabled):
        self.inline_switch.setText('Anotasi Langsung: ON' if enabled
                                   else 'Anotasi Langsung: OFF')
        self.leader_style.setEnabled(enabled and self.host.waybill_mode)
        self.select_btn.setEnabled(enabled)
        self._sync_canvas_modes()
        # OFF should return immediately without waiting for obsolete PDF work.
        if not enabled and self._inline_process is not None:
            process = self._inline_process
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
        self.refresh()

    def _set_navigation(self, available):
        count = len(self.pdf) if available and self.pdf is not None else 0
        self.counter.setText(f'{self.page_index + 1} / {count}' if count else '0 / 0')
        self.previous.setEnabled(bool(count and self.page_index > 0))
        self.next.setEnabled(bool(count and self.page_index + 1 < count))
        self.zoom_out.setEnabled(bool(count))
        self.zoom_in.setEnabled(bool(count))
        self.fit_button.setEnabled(bool(count))
        self.apply_btn.setEnabled(bool(count))
        self.export_btn.setEnabled(bool(count and self.host.waybill_mode))

    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport() and event.type() == QEvent.Type.Resize and self.fit_mode:
            if not self._pending_fit:
                self._pending_fit = True
                QTimer.singleShot(0, self._fit_after_resize)
        return super().eventFilter(obj, event)

    def _fit_after_resize(self):
        self._pending_fit = False
        if self.isVisible() and self.pdf is not None:
            self.fit_width()

    def _dispose_editors(self):
        for edit in self.editors:
            edit.blockSignals(True)
            edit.hide()
            edit.setParent(None)
            edit.deleteLater()
        self.editors = []

    def clear(self, message='Jalankan Bandingkan pada Langkah 2 untuk menampilkan hasil koreksi.'):
        self._move_refresh_timer.stop()
        self._inline_pending = False
        self._dispose_editors()
        self._raster_cache.clear()
        if self.pdf is not None:
            self.pdf.close()
            self.pdf = None
        self.groups = []
        self._inline_layout = []
        self.page_index = 0
        self._preview_mode = None
        self._render_token += 1  # invalidate any in-flight asynchronous preview
        if self._inline_process is not None and self._inline_process.state() != QProcess.ProcessState.NotRunning:
            self._inline_process.kill()
        self.canvas.setPixmap(QPixmap())
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas.setMinimumSize(250, 330)
        self.canvas.setText(message)
        self.canvas.resize(300, 380)
        self._set_navigation(False)
        self.canvas.set_drag_enabled(False)
        self.info.setText(message)

    def _shutdown_process(self):
        # PDF work runs in another PROCESS, not another thread: PyMuPDF is
        # explicitly not thread-safe. Kill the subprocess before Qt closes.
        self._inline_pending = False
        self._move_refresh_timer.stop()
        self._render_token += 1
        process = self._inline_process
        if process is not None and process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(2500)

    def _show_generating(self):
        self._dispose_editors()
        self._inline_layout = []
        self._raster_cache.clear()
        if self.pdf is not None:
            self.pdf.close()
            self.pdf = None
        self._preview_mode = None
        self.canvas.setPixmap(QPixmap())
        self.canvas.setMinimumSize(250, 330)
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas.setText('Membuat anotasi langsung pada PDF…')
        self._set_navigation(False)
        self.canvas.set_drag_enabled(False)
        self.info.setText('Memproses anotasi dalam proses terpisah; aplikasi tetap dapat digunakan.')

    def _start_inline_worker(self, generation, old_page):
        if self._inline_process is not None:
            # Coalesce rapid ON/OFF changes; a stale process result is ignored.
            self._inline_pending = True
            self._show_generating()
            return
        self._inline_pending = False
        try:
            self.groups = self.host.grouped_correction_notes(
                include_unchecked=False)
            source_filename = Path(str(self.host.exam_view.pdf.name))
            if not source_filename.is_file():
                raise ValueError('File PDF diperiksa tidak ditemukan di penyimpanan.')
            from docmatch_app.templates.template_integration import ensure_active_pdf
            source_digest=ensure_active_pdf(getattr(self.host,'_active_template',None),source_filename)
            # Serialize only PDF-independent primitives, not live fitz objects.
            groups = []
            for entry in self.groups:
                clone = {k: entry[k] for k in
                         ('page', 'field', 'numbers', 'text', 'key', 'leader_style') if k in entry}
                clone['strike_pairs'] = entry.get('strike_pairs', [])
                if entry.get('profile'):
                    clone['profile'] = entry['profile']
                for attr in ('anchor', 'outline'):
                    if entry.get(attr) is not None:
                        clone[attr] = list(fitz.Rect(entry[attr]))
                if entry.get('profile') == 'waybill_anl':
                    clone['rectangles'] = [list(fitz.Rect(r)) for r in entry.get('rectangles', [])]
                clone['manual_note'] = bool(
                    entry.get('key') in self.host.note_overrides or
                    any(n in self.host.note_overrides for n in entry.get('numbers', ())))
                groups.append(clone)
            marks = [{'page': m['page'], 'id': m.get('id'),
                      'kind': m.get('kind', ''),
                      'rect': list(fitz.Rect(m['rect']))}
                     for m in self.host.exam_marks]
            target = self.host.work / f'review_inline_{generation}.pdf'
            manifest = self.host.work / f'review_inline_{generation}.json'
            from docmatch_app.annotations.matched_values import export_match_marks
            manifest.write_text(json.dumps({
                'source': str(source_filename), 'target': str(target),
                'layout_target': str(target) + '.layout.json',
                'groups': groups, 'marks': marks, 'match_checks': export_match_marks(self.host),
                'manual_checks': getattr(self.host,'manual_match_checks',[]),
                'manual_ops': getattr(self.host,'inline_manual_ops',[]),
                'manual_layouts': getattr(self.host,'inline_manual_layouts',{}),
                'annotation_settings': self.host.active_annotation_settings() if hasattr(self.host,'active_annotation_settings') else None,
                'protected_regions': getattr(self.host,'_template_protected',{}), 'source_sha256':source_digest}, ensure_ascii=False),
                encoding='utf-8')
            process = QProcess(self)
            process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
            self._inline_process = process
            self._process_generation = generation
            self._process_output = target
            self._process_manifest = manifest
            self._requested_page = old_page
            process.finished.connect(self._inline_process_finished)
            process.errorOccurred.connect(self._inline_process_error)
            self._show_generating()
            # The executable is the same in portable builds, with a worker
            # CLI flag. From Python source, use the lightweight module CLI.
            if getattr(sys, 'frozen', False):
                args = ['--inline-worker', str(manifest)]
            else:
                worker_script = project_root() / 'scripts' / 'worker.py'
                args = [str(worker_script), '--worker', str(manifest)]
            process.start(sys.executable, args)
        except Exception as exc:
            self.clear(f'Preview anotasi langsung tidak tersedia: {exc}')

    def _inline_ready(self, generation, output_filename):
        produced = Path(output_filename)
        layout_file = Path(str(produced) + '.layout.json')
        if (generation != self._render_token or
                not self.inline_switch.isChecked() or
                not getattr(self.host, 'has_compared', False)):
            produced.unlink(missing_ok=True)
            layout_file.unlink(missing_ok=True)
            return
        try:
            from docmatch_app.templates.template_integration import ensure_active_pdf
            ensure_active_pdf(getattr(self.host,'_active_template',None),self.host.exam_path if getattr(self.host,'_active_template',None) else None)
            # PDF geometry is computed in a process, so the editor overlay
            # follows the actual red box at the current zoom.
            self._inline_layout = json.loads(layout_file.read_text(encoding='utf-8'))
            layout_file.unlink(missing_ok=True)
            if self.pdf is not None:
                self._raster_cache.clear()
                self.pdf.close()
                self.pdf = None
            produced.replace(self._file)
            self.pdf = fitz.open(str(self._file))
            self.page_index = min(max(self._requested_page, 0), len(self.pdf)-1)
            self._preview_mode = 'inline'
            if self.fit_mode:
                self.fit_width()
            else:
                self.render()
            self.info.setText('Anotasi langsung: klik kotak merah untuk mengedit. Seret ikon ✥ untuk memindahkan posisi, atau drag teks PDF untuk Coret/Hapus, Tambah, atau Ganti.')
            warnings=sum(p.get('link_status')=='unlinked' or p.get('protected_overlap',False) or p.get('box_overlap',False) for p in self._inline_layout)
            if warnings:
                self.info.setText(f'Perlu tinjau posisi {warnings} kotak: penunjuk tidak aman, kotak bertumpuk, atau value tertutup. Geser/resize kotak sebelum ekspor.')
        except Exception as exc:
            self.clear(f'Gagal menampilkan anotasi langsung: {exc}')

    def _inline_process_error(self, code):
        process = self._inline_process
        if process is None:
            return
        if code == QProcess.ProcessError.FailedToStart:
            detail = process.errorString()
            if self.inline_switch.isChecked():
                self.clear(f'Proses anotasi gagal dimulai: {detail}')
            self._release_inline_process()

    def _release_inline_process(self):
        process = self._inline_process
        self._inline_process = None
        if process is not None:
            process.deleteLater()
        if self._process_manifest is not None:
            self._process_manifest.unlink(missing_ok=True)
            self._process_manifest = None
        self._process_generation = None
        self._process_output = None
        if self._inline_pending and self.inline_switch.isChecked():
            self._inline_pending = False
            QTimer.singleShot(0, self.refresh)
        else:
            self._inline_pending = False

    def _inline_process_finished(self, exit_code, exit_status):
        process = self._inline_process
        if process is None:
            return
        generation = self._process_generation
        output = self._process_output
        error_text = bytes(process.readAllStandardError()).decode('utf-8', 'replace').strip()
        if output is not None:
            error_log = Path(str(output) + '.error.txt')
            if error_log.is_file():
                error_text = error_log.read_text(encoding='utf-8', errors='replace').strip() or error_text
                error_log.unlink(missing_ok=True)
        success = (exit_code == 0 and
                   exit_status == QProcess.ExitStatus.NormalExit and
                   output is not None and output.is_file())
        if success:
            self._inline_ready(generation, str(output))
        else:
            if output is not None:
                output.unlink(missing_ok=True)
                Path(str(output) + '.layout.json').unlink(missing_ok=True)
            if generation == self._render_token and self.inline_switch.isChecked():
                self.clear('Gagal membuat anotasi langsung: ' +
                           (error_text[-500:] or f'kode proses {exit_code}'))
        self._release_inline_process()

    def refresh(self):
        """Refresh the active note style without freezing the Qt event loop.

        OFF uses the original editable side-note writer. ON starts a
        separate worker process and returns immediately to the UI.
        """
        self._move_refresh_timer.stop()
        self.leader_style.setEnabled(self.inline_switch.isChecked() and self.host.waybill_mode)
        self._render_token += 1
        generation = self._render_token
        viewer = getattr(self.host, 'exam_view', None)
        if viewer is None or viewer.pdf is None or not getattr(self.host, 'has_compared', False):
            self.clear('Belum ada hasil perbandingan. Gunakan Langkah 2 lalu klik Bandingkan.')
            return
        old_page = self.page_index
        if self.host.waybill_mode and self.inline_switch.isChecked():
            self._start_inline_worker(generation, old_page)
            return

        self._inline_pending = False
        self._dispose_editors()
        self._inline_layout = []
        self._raster_cache.clear()
        if self.pdf is not None:
            self.pdf.close()
            self.pdf = None
        try:
            if self.host.waybill_mode:
                self.host.export_waybill_notes_pdf(
                    self._file, include_unchecked=False, allow_empty=True)
                self.groups = self.host.grouped_correction_notes(
                    include_unchecked=False)
            else:
                source = viewer.pdf
                with fitz.open() as output:
                    output.insert_pdf(source)
                    output.save(str(self._file), garbage=3, deflate=True)
                self.groups = []
            self.pdf = fitz.open(str(self._file))
            self._preview_mode = 'margin'
        except Exception as exc:
            self.clear(f'Preview catatan tidak tersedia: {exc}')
            return
        self.page_index = min(max(old_page, 0), len(self.pdf) - 1)
        if self.fit_mode:
            self.fit_width()
        else:
            self.render()
        if self.host.waybill_mode:
            self.info.setText('Klik teks dalam kotak Catatan Koreksi untuk mengedit. '
                              'Perbarui Preview jika teks menjadi lebih panjang.')
        else:
            self.info.setText('Mode umum: preview satu dokumen; koreksi inline hanya pada mode SWB.')

    def goto(self, index):
        if self.pdf is None or not (0 <= index < len(self.pdf)):
            return
        self.page_index = index
        if self.fit_mode:
            self.fit_width()
        else:
            self.render()

    def set_zoom(self, new_value):
        self.fit_mode = False
        self.zoom = max(.36, min(1.65, new_value))
        self.render()

    def fit_width(self):
        self.fit_mode = True
        if self.pdf is None:
            return
        width = max(1.0, float(self.pdf[self.page_index].rect.width))
        available = max(260, self.scroll.viewport().width() - 28)
        self.zoom = max(.36, min(1.65, available / width))
        self.render()

    def _note_changed(self, key, editor):
        # Preserve work immediately; no subsequent click on a Save button is required.
        new_text = editor.toPlainText()
        if str(key).startswith('manual:'):
            op_id=str(key).split(':',1)[1]
            for op in getattr(self.host,'inline_manual_ops',[]):
                if op.get('id') == op_id and op.get('text') != new_text:
                    op['text']=new_text
                    if self.host.ref_path and self.host.exam_path:
                        self.host.autosave_timer.start()
                    break
            return
        if self.host.note_overrides.get(key) != new_text:
            self.host.note_overrides[key] = new_text
            # Debounce autosave; avoid one audit record for every keystroke.
            if self.host.ref_path and self.host.exam_path:
                self.host.autosave_timer.start()

    @staticmethod
    def _fit_inline_editor_font(edit, preferred_px):
        """Fit every line in the editable callout without internal scrollbars.

        PDF dimensions and Qt text metrics differ (Helvetica vs Arial,
        Windows text scaling and DPI). Measure the actual Qt document after
        setting the available widget size instead of assuming a fixed font.
        Editing continues to work, and exporting remeasures the original text.
        """
        min_px = 4
        edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        edit.document().setDocumentMargin(0)
        for px in range(max(min_px, int(preferred_px)), min_px - 1, -1):
            font = QFont('Arial')
            font.setPixelSize(px)
            edit.setFont(font)
            edit.document().setDefaultFont(font)
            needed = edit.content_height_px()
            if needed <= max(2, edit.viewport().height() - 2):
                return True
        # The user may type additional lines beyond the current PDF box.
        # The original text is saved immediately, and the next Preview/Export
        # rebuilds a larger PDF box; do not truncate data or expose scrollbars.
        return False

    def _render_inline_editors(self, display_zoom):
        """Edit red callout content directly on PDF, with the OFF editor's key.

        The widget is a transparent-to-data overlay: the PDF below stays an
        immutable audit copy. Editing this field updates note_overrides so
        OFF, ON, session autosave, and both export styles share one note.
        Original case, punctuation, spaces and newlines are never normalized.
        """
        for item in self._inline_layout:
            if item.get('page') != self.page_index:
                continue
            rect_data = item.get('body_rect')
            if not rect_data or len(rect_data) != 4:
                continue
            rect = fitz.Rect(rect_data)
            if rect.is_empty or rect.is_infinite:
                continue
            key = item.get('key') or f'group:{self.page_index}:{item.get("field", "").casefold()}'
            original = str(item.get('text', ''))
            if str(key).startswith('manual:'):
                op_id=str(key).split(':',1)[1]
                value=next((str(op.get('text','')) for op in getattr(self.host,'inline_manual_ops',[])
                            if op.get('id')==op_id),original)
            else:
                value = str(self.host.note_overrides.get(key, original))
            edit = DraggableInlineEditor(self.canvas)
            edit.setObjectName('inlineCorrectionOn')
            edit.setAccessibleName(f'Koreksi langsung: {item.get("field", "")}; {key}')
            edit.setToolTip('Edit langsung di PDF. Spasi dan enter tetap disimpan. '
                            'Klik Perbarui Preview untuk memperbarui ukuran/posisi catatan. '
                            'Seret bagian atas kotak untuk memindahkan posisinya.')
            edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
            edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            edit.document().setDocumentMargin(0)
            # Overlay the rasterised PDF body (not the header or connector).
            # It remains a real text editor; font scales with PDF zoom.
            # Use PDF font information from the worker, but let Qt make the
            # final adjustment for real width/height and OS font metrics.
            pdf_font_pt = float(item.get('font_size', INLINE_NOTE_FONT_SIZE))
            preferred_px = max(6, round(pdf_font_pt * display_zoom))
            edit.setStyleSheet(
                'QPlainTextEdit#inlineCorrectionOn {'
                'background:#FFFEFC;color:#E81827;border:0px;padding:0px;}'
                'QPlainTextEdit#inlineCorrectionOn:focus {'
                'background:#FFFAF7;border:1px solid #A00F23;padding:0px;}')
            edit.setPlainText(value)
            x, y = round(rect.x0 * display_zoom), round(rect.y0 * display_zoom)
            w, h = (max(32, round(rect.width * display_zoom)),
                    max(16, round(rect.height * display_zoom)))
            edit.setGeometry(x, y, w, h)
            edit.set_move_payload({
                'page': self.page_index,
                'key': str(key),
                'rect': list(item.get('rect') or []),
                'body_rect': list(rect),
                'display_zoom': display_zoom,
                'layout_schema': item.get('layout_schema'),
            })
            edit.moved.connect(self._inline_box_moved)
            edit.show()
            self._fit_inline_editor_font(edit, preferred_px)
            edit.verticalScrollBar().setValue(0)
            edit.textChanged.connect(lambda k=key, e=edit: self._note_changed(k, e))
            edit.textChanged.connect(
                lambda e=edit, p=preferred_px: self._fit_inline_editor_font(e, p))
            self.editors.append(edit)
            if not str(key).startswith('manual:'):
                handle = CalloutGrabHandle(self.canvas, dict(edit._move_payload))
                card = fitz.Rect(item['rect'])
                hx = min(max(0, round(card.x1*display_zoom)-2), max(0,self.canvas.width()-23))
                hy = max(0, round(card.y0*display_zoom)-3)
                handle.setGeometry(hx,hy,22,22)
                handle.moved.connect(self._inline_box_moved)
                handle.show(); handle.raise_()
                self.editors.append(handle)
                resize = CalloutResizeHandle(self.canvas, dict(edit._move_payload))
                rx = min(max(0, round(card.x1*display_zoom)-10), max(0,self.canvas.width()-22))
                ry = min(max(0, round(card.y1*display_zoom)-10), max(0,self.canvas.height()-22))
                resize.setGeometry(rx,ry,22,22)
                resize.moved.connect(self._inline_box_moved)
                resize.show(); resize.raise_()
                self.editors.append(resize)

    def _inline_box_moved(self, payload):
        key = str(payload.get('key', ''))
        page = int(payload.get('page', self.page_index))
        rect_data = payload.get('rect') or []
        body_rect = payload.get('body_rect') or []
        if len(rect_data) != 4 or len(body_rect) != 4:
            return
        try:
            rect = fitz.Rect(rect_data)
            body = fitz.Rect(body_rect)
            zoom = max(0.05, float(payload.get('display_zoom', 1.0)))
        except Exception:
            return
        new_x0 = rect.x0 + (float(payload.get('dx_px', 0)) / zoom)
        new_y0 = rect.y0 + (float(payload.get('dy_px', 0)) / zoom)
        map_key = f'{page}|{key}'
        if key.startswith('manual:'):
            return
        layouts = self.host.inline_manual_layouts
        data = dict(layouts.get(map_key, {}))
        if payload.get('resize'):
            data.update(x0=rect.x0, y0=rect.y0,
                        width=max(45., rect.width + float(payload.get('dx_px', 0))/zoom),
                        height=max(26., rect.height + float(payload.get('dy_px', 0))/zoom))
        else:
            data.update(x0=new_x0, y0=new_y0)
        if payload.get('layout_schema'):
            data['layout_schema'] = payload['layout_schema']
        layouts[map_key] = data
        if self.host.ref_path and self.host.exam_path:
            self.host.autosave_timer.start()
        self.info.setText('Posisi atau ukuran kotak diperbarui. Preview sedang dirender ulang…')
        self._move_refresh_timer.start()

    def render(self):
        if self.pdf is None:
            return
        page = self.pdf[self.page_index]
        display_zoom = self.zoom
        self._dispose_editors()
        try:
            pixel_ratio = preview_pixel_ratio(page.rect.width, page.rect.height,
                                              display_zoom, self.canvas.devicePixelRatioF())
            render_scale = display_zoom * pixel_ratio
            key = (self.page_index, render_scale)
            image = self._raster_cache.get(key)
            if image is None:
                pix = page.get_pixmap(matrix=fitz.Matrix(render_scale, render_scale),
                                      colorspace=fitz.csRGB, alpha=False)
                image = QImage(pix.samples_mv, pix.width, pix.height, pix.stride,
                                QImage.Format.Format_RGB888).copy()
                del pix  # QImage.copy owns its pixels; release native raster before QPixmap
                self._raster_cache.put(key, image)
            pm = QPixmap.fromImage(image)
            pm.setDevicePixelRatio(pixel_ratio)
            # Overlay editors assume PDF coordinates start at the canvas origin.
            # A centred pixmap on a min-height QLabel would shift every editor.
            self.canvas.setMinimumSize(1, 1)
            self.canvas.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            self.canvas.setPixmap(pm)
            self.canvas.resize(pm.deviceIndependentSize().toSize())
        except (RuntimeError, ValueError) as exc:
            self.clear(f'Gagal merender halaman: {exc}')
            return
        if self.host.waybill_mode and not self.inline_switch.isChecked():
            orig_width = float(self.host.exam_view.pdf[self.page_index].rect.width)
            orig_height = float(self.host.exam_view.pdf[self.page_index].rect.height)
            _, entries = note_box_layout(self.groups, self.page_index,
                                         orig_width, orig_height, NOTE_MARGIN)
            for group, _, rect in entries:
                key = group['key']
                editor = QPlainTextEdit(self.canvas)
                editor.setObjectName('inlineCorrection')
                editor.setPlainText(str(group['text']))
                editor.setToolTip(f'{group["field"]} — edit catatan, bukan teks PDF asli')
                editor.setStyleSheet('QPlainTextEdit { background:#FFF9F6; color:#850D1C; '
                                     'border:1px solid #BD8A91; font:italic 11px Segoe UI; '
                                     'padding:3px; } '
                                     'QPlainTextEdit:focus{border:2px solid #850D1C;}')
                x = round((rect.x0 + 4) * display_zoom)
                y = round((rect.y0 + 20) * display_zoom)
                w = max(80, round((rect.width - 8) * display_zoom))
                h = max(24, round((rect.height - 25) * display_zoom))
                editor.setGeometry(x, y, w, h)
                editor.textChanged.connect(lambda k=key, e=editor: self._note_changed(k, e))
                editor.show()
                self.editors.append(editor)
        elif self.host.waybill_mode and self.inline_switch.isChecked():
            self._render_inline_editors(display_zoom)
        self._set_navigation(True)
        self.undo_select_btn.setEnabled(bool(getattr(self.host,'inline_manual_ops',[]))
                                           and self.inline_switch.isChecked())
        self._sync_canvas_modes()

    def export_current(self):
        if self.pdf is None or not self.host.waybill_mode:
            return
        name, _ = QFileDialog.getSaveFileName(
            self, 'Ekspor PDF seperti preview', correction_pdf_filename(self.host.exam_path),
            'PDF (*.pdf)')
        if not name:
            return
        try:
            target = Path(name).with_suffix('.pdf')
            if self.inline_switch.isChecked():
                self.host.export_waybill_inline_pdf(
                    target, include_unchecked=False, allow_empty=False)
            else:
                self.host.export_waybill_notes_pdf(
                    target, include_unchecked=False, allow_empty=False)
            QMessageBox.information(self, 'Ekspor berhasil',
                                    f'PDF berisi catatan terbaru telah disimpan:\n{target}')
        except Exception as exc:
            QMessageBox.critical(self, 'Ekspor gagal', str(exc))

# Optional diagnostic instrumentation; original function bodies remain unchanged.
CorrectionPreview.render = _perf_measure("ui.inspection.correction_preview.CorrectionPreview.render")(CorrectionPreview.render)
CorrectionPreview.export_current = _perf_measure("ui.inspection.correction_preview.CorrectionPreview.export_current")(CorrectionPreview.export_current)


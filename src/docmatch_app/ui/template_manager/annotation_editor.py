"""Light-style draft editor; actual PDF preview, no live inspection activation."""
from __future__ import annotations
import copy
import tempfile
from pathlib import Path
import pymupdf as fitz
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,
    QComboBox,QDoubleSpinBox,QCheckBox,QPlainTextEdit,QScrollArea,QSplitter,QWidget,
    QFileDialog,QMessageBox,QApplication)
from docmatch_app.templates.annotation_settings import default_settings,validate_settings
from docmatch_app.services.annotation_preview import render_preview

class AnnotationEditor(QDialog):
    def __init__(self,parent,template):
        super().__init__(parent);self.setWindowTitle('Annotation Layout Editor — '+template['name']);self.resize(1100,740);self.setMinimumSize(780,520)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint,True)
        self.template=template;self.layouts=copy.deepcopy(template.get('annotation_layouts',{}));self.field_name=None;self.source=None;self.result=None;self.page=0;self.zoom=1.0;self.tmp=tempfile.TemporaryDirectory(prefix='docmatch-layout-');self.dirty=False;self.loading=False
        main=QVBoxLayout(self);head=QHBoxLayout();title=QLabel('Annotation Layout Editor');title.setStyleSheet('font-size:18px;font-weight:700');head.addWidget(title);head.addStretch();head.addWidget(QLabel('Draft lokal · 100% Offline'));main.addLayout(head)
        intro=QLabel('Atur posisi dan tampilan box per parameter. Preview PDF menggunakan contoh koreksi simulasi, bukan hasil pembandingan SI/PL.');intro.setWordWrap(True);main.addWidget(intro)
        split=QSplitter(Qt.Orientation.Horizontal);main.addWidget(split,1)
        left=QWidget();ll=QVBoxLayout(left);ll.setContentsMargins(0,0,0,0);split.addWidget(left)
        toolbar=QHBoxLayout();self.open_button=QPushButton('Buka PDF Contoh');self.open_button.clicked.connect(self.open_pdf);toolbar.addWidget(self.open_button);self.file_label=QLabel('Belum ada PDF');self.file_label.setWordWrap(True);toolbar.addWidget(self.file_label,1);ll.addLayout(toolbar)
        self.scope=QCheckBox('Simulasikan semua parameter terbaca');ll.addWidget(self.scope);self.scope.toggled.connect(self.mark_stale)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(False);self.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop);self.image=QLabel('Buka PDF asli (bukan PDF hasil koreksi) untuk melihat preview.');self.image.setAlignment(Qt.AlignmentFlag.AlignCenter);self.image.resize(500,140);self.scroll.setWidget(self.image);ll.addWidget(self.scroll,1)
        nav=QHBoxLayout();self.prev=QPushButton('‹');self.next=QPushButton('›');self.page_label=QLabel('Halaman —');self.minus=QPushButton('−');self.plus=QPushButton('+');self.zoom_label=QLabel('100%')
        for w in (self.prev,self.page_label,self.next,self.minus,self.zoom_label,self.plus):nav.addWidget(w)
        nav.addStretch();ll.addLayout(nav);self.prev.clicked.connect(lambda:self.move_page(-1));self.next.clicked.connect(lambda:self.move_page(1));self.minus.clicked.connect(lambda:self.change_zoom(-.25));self.plus.clicked.connect(lambda:self.change_zoom(.25))
        self.status=QLabel('Belum diuji');self.status.setWordWrap(True);ll.addWidget(self.status)
        controls=QWidget();cl=QVBoxLayout(controls);form=QFormLayout();cl.addLayout(form);control_scroll=QScrollArea();control_scroll.setWidgetResizable(True);control_scroll.setWidget(controls);control_scroll.setMinimumWidth(300);split.addWidget(control_scroll);split.setSizes([710,350])
        self.field=QComboBox();self.field.addItems([f['name'] for f in template['fields']]);form.addRow('Parameter',self.field)
        self.side=QComboBox();self.leader=QComboBox()
        for title,key in [('Otomatis','auto'),('Kanan','right'),('Kiri','left'),('Atas','top'),('Bawah','bottom')]:self.side.addItem(title,key)
        for title,key in [('Adaptif (utamakan garis)','adaptive'),('Lurus (preferensi)','straight'),('Siku (preferensi)','elbow'),('Marker nomor','marker')]:self.leader.addItem(title,key)
        form.addRow('Posisi utama',self.side)
        def spin(lo,hi,step,suffix):
            w=QDoubleSpinBox();w.setRange(lo,hi);w.setDecimals(2);w.setSingleStep(step);w.setSuffix(suffix);return w
        self.gap=spin(2,40,1,' pt');self.width=spin(65,260,5,' pt');self.height=spin(26,350,5,' pt');self.autoheight=QCheckBox('Tinggi otomatis');self.font=spin(5,10,.25,' pt');self.priority=QCheckBox('Prioritaskan / cadangkan ruang')
        form.addRow('Jarak dari value',self.gap);form.addRow('Lebar textbox',self.width);form.addRow('',self.autoheight);form.addRow('Tinggi minimum',self.height);form.addRow('Font isi',self.font);form.addRow('Garis',self.leader);form.addRow('',self.priority)
        self.note=QPlainTextEdit();self.note.setPlaceholderText('Opsional: masukkan teks koreksi simulasi untuk parameter terpilih.');self.note.setMaximumHeight(95);cl.addWidget(QLabel('Isi textbox uji (tidak disimpan)'));cl.addWidget(self.note)
        hint=QLabel('Lebar dan posisi merupakan preferensi. Tinggi bertambah jika teks panjang. Jika ruang tidak cukup, posisi alternatif dipakai; value koreksi dan box lain dilindungi.');hint.setWordWrap(True);cl.addWidget(hint)
        reset=QPushButton('Reset parameter');reset.clicked.connect(self.reset_field);cl.addWidget(reset);self.preview=QPushButton('Uji / Render Preview PDF');self.preview.setObjectName('primary');self.preview.clicked.connect(self.run_preview);cl.addWidget(self.preview);self.export=QPushButton('Simpan PDF Simulasi');self.export.clicked.connect(self.export_pdf);self.export.setEnabled(False);cl.addWidget(self.export);cl.addStretch()
        footer=QHBoxLayout();footer.addStretch();cancel=QPushButton('Batal');cancel.clicked.connect(self.reject);save=QPushButton('Simpan Layout Draft');save.setObjectName('primary');save.clicked.connect(self.save);footer.addWidget(cancel);footer.addWidget(save);main.addLayout(footer)
        self.field.currentTextChanged.connect(self.select_field);self.note.textChanged.connect(self.mark_stale)
        for w in (self.side,self.leader):w.currentIndexChanged.connect(self.changed)
        for w in (self.gap,self.width,self.height,self.font):w.valueChanged.connect(self.changed)
        for w in (self.autoheight,self.priority):w.toggled.connect(self.changed)
        self.select_field(self.field.currentText());self.update_nav()
    def values(self):
        return validate_settings(dict(side=self.side.currentData(),gap=self.gap.value(),width=self.width.value(),height=0.0 if self.autoheight.isChecked() else self.height.value(),font_size=self.font.value(),leader=self.leader.currentData(),priority=self.priority.isChecked()))
    def changed(self,*_):
        if self.loading:return
        self.height.setEnabled(not self.autoheight.isChecked());self.layouts[self.field_name]=self.values();self.dirty=True;self.mark_stale()
    def mark_stale(self,*_):
        self.export.setEnabled(False)
        if self.source:self.status.setText('Preview belum sesuai pengaturan terbaru. Klik Uji / Render Preview PDF.')
    def select_field(self,field):
        if not field:return
        self.field_name=field;cfg=self.layouts.get(field,default_settings(field));self.loading=True
        self.side.setCurrentIndex(self.side.findData(cfg['side']));self.leader.setCurrentIndex(self.leader.findData(cfg['leader']));self.gap.setValue(cfg['gap']);self.width.setValue(cfg['width']);self.height.setValue(cfg['height'] or 60);self.autoheight.setChecked(not cfg['height']);self.height.setEnabled(bool(cfg['height']));self.font.setValue(cfg['font_size']);self.priority.setChecked(cfg['priority']);self.loading=False;self.mark_stale()
    def reset_field(self):
        self.layouts.pop(self.field_name,None);self.select_field(self.field_name);self.dirty=True
    def open_pdf(self):
        path,_=QFileDialog.getOpenFileName(self,'Pilih PDF asli','','PDF (*.pdf)')
        if not path:return
        try:
            with fitz.open(path) as doc:
                if doc.needs_pass or not 1<=len(doc)<=10:raise ValueError('PDF tanpa password, 1–10 halaman diperlukan.')
                if any(p.rect.width>2000 or p.rect.height>2000 for p in doc):raise ValueError('Ukuran halaman terlalu besar.')
            self.source=Path(path);self.result=None;self.page=0;self.file_label.setText(self.source.name);self.draw();self.mark_stale()
        except Exception as exc:QMessageBox.warning(self,'PDF tidak dapat dibuka',str(exc))
    def run_preview(self):
        if not self.source:QMessageBox.information(self,'PDF contoh','Buka PDF asli terlebih dahulu.');return
        target=Path(self.tmp.name)/'preview.pdf';self.export.setEnabled(False);self.result=None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if target.exists():target.unlink()
            stats=render_preview(self.source,self.template,self.layouts,self.field_name,self.scope.isChecked(),self.note.toPlainText()[:1500],target)
            self.result=target;self.page=next((p['page'] for p in stats['placements'] if p['field']==self.field_name),0);self.draw();self.export.setEnabled(True)
            self.status.setText(f"Simulasi: {stats['boxes']} box · {stats['overflow']} keluar halaman. Tidak diuji: "+(', '.join(stats['skipped']) or '—'))
        except Exception as exc:self.status.setText('Preview gagal: '+str(exc));QMessageBox.warning(self,'Preview gagal',str(exc))
        finally:QApplication.restoreOverrideCursor()
    def draw(self):
        path=self.result or self.source
        if not path:return
        with fitz.open(path) as doc:
            self.page=max(0,min(self.page,len(doc)-1));pix=doc[self.page].get_pixmap(matrix=fitz.Matrix(self.zoom,self.zoom),alpha=False);png=pix.tobytes('png');self.page_label.setText(f'Halaman {self.page+1} / {len(doc)}');self.prev.setEnabled(self.page>0);self.next.setEnabled(self.page+1<len(doc))
        img=QPixmap();img.loadFromData(png,'PNG');self.image.setPixmap(img);self.image.resize(img.size());self.zoom_label.setText(f'{self.zoom*100:.0f}%')
    def update_nav(self):self.prev.setEnabled(False);self.next.setEnabled(False)
    def move_page(self,delta):self.page+=delta;self.draw()
    def change_zoom(self,delta):self.zoom=max(.5,min(2,self.zoom+delta));self.draw()
    def export_pdf(self):
        if not self.result:return
        path,_=QFileDialog.getSaveFileName(self,'Simpan PDF Simulasi','SIMULASI_Layout.pdf','PDF (*.pdf)')
        if path:
            try:
                if Path(path).resolve()==self.source.resolve():raise ValueError('PDF sumber tidak boleh ditimpa.')
                Path(path).write_bytes(self.result.read_bytes())
            except Exception as exc:QMessageBox.warning(self,'Gagal menyimpan',str(exc))
    def save(self):self.accept()
    def done(self,result):
        super().done(result);self.tmp.cleanup()

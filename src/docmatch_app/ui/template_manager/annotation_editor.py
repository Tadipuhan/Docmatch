"""Light-style draft editor; actual PDF preview, no live inspection activation."""
from __future__ import annotations
import copy
import tempfile
from pathlib import Path
import pymupdf as fitz
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPixmap, QPainter, QPen, QColor
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,
    QComboBox,QDoubleSpinBox,QCheckBox,QPlainTextEdit,QScrollArea,QSplitter,QWidget,
    QFileDialog,QMessageBox,QApplication)
from docmatch_app.templates.annotation_settings import default_settings,validate_settings
from docmatch_app.services.annotation_preview import render_preview
from docmatch_app.carriers.custom.custom_shipping import is_custom

class DragPreview(QLabel):
    def __init__(self, editor):
        super().__init__('Buka PDF asli untuk melihat preview.')
        self.editor=editor;self.drag=None;self.setMouseTracking(True)
    def hit(self,pos):
        ed=self.editor
        if not ed.export.isEnabled():return None
        return next((p for p in reversed(ed.placements) if p['page']==ed.page and QRectF(*self.bounds(p)).contains(pos)),None)
    def bounds(self,p):
        x,y,r,b=p['rect'];z=self.editor.zoom
        return x*z,y*z,(r-x)*z,(b-y)*z
    def mousePressEvent(self,event):
        p=self.hit(event.position())
        if event.button()==Qt.MouseButton.LeftButton and p:
            self.editor.selected_position=(p["field"],p.get("position_key"));self.drag=(p,event.position(),QPointF());self.setCursor(Qt.CursorShape.ClosedHandCursor);event.accept();return
        super().mousePressEvent(event)
    def mouseMoveEvent(self,event):
        if self.drag:
            p,start,_=self.drag;self.drag=(p,start,event.position()-start);self.update();return
        self.setCursor(Qt.CursorShape.OpenHandCursor if self.hit(event.position()) else Qt.CursorShape.ArrowCursor)
    def mouseReleaseEvent(self,event):
        if self.drag:
            p,start,_=self.drag;delta=event.position()-start;self.drag=None;self.update();self.unsetCursor()
            if abs(delta.x())+abs(delta.y())>3:self.editor.move_annotation(p,delta)
            return
        super().mouseReleaseEvent(event)
    def paintEvent(self,event):
        super().paintEvent(event)
        if self.drag:
            p,_,delta=self.drag;r=QRectF(*self.bounds(p)).translated(delta);z=self.editor.zoom
            # Outline-only drag: no duplicated text or clipped ghost content.
            painter=QPainter(self);painter.setPen(QPen(QColor('#a3152c'),2,Qt.PenStyle.DashLine));painter.drawRect(r);painter.end()

class AnnotationEditor(QDialog):
    def __init__(self,parent,template,*,guided=False):
        super().__init__(parent);self.setWindowTitle('Annotation Layout Editor — '+template['name']);self.resize(1100,740);self.setMinimumSize(780,520)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint,True)
        self.guided=guided;self.reviewed=False;self.template=template;self.layouts=copy.deepcopy(template.get('annotation_layouts',{}));self.field_name=None;self.source=None;self.result=None;self.page=0;self.zoom=1.0;self.tmp=tempfile.TemporaryDirectory(prefix='docmatch-layout-');self.dirty=False;self.loading=False;self.placements=[];self.selected_position=None
        main=QVBoxLayout(self);head=QHBoxLayout();title=QLabel('Annotation Layout Editor');title.setStyleSheet('font-size:18px;font-weight:700');head.addWidget(title);head.addStretch();head.addWidget(QLabel('Draft lokal · 100% Offline'));main.addLayout(head)
        intro=QLabel('Atur posisi dan tampilan box per parameter. Preview PDF menggunakan contoh koreksi simulasi, bukan hasil pembandingan SI/PL.');intro.setWordWrap(True);main.addWidget(intro)
        if guided:
            self.setWindowTitle('Perbaiki Posisi Anotasi — '+template['name']);title.setText('Perbaiki Posisi Anotasi')
            intro.setText('1. Buka PDF asli  →  2. Pilih parameter dan render  →  3. Geser textbox / atur posisi  →  4. Tinjau dan simpan draft')
        split=QSplitter(Qt.Orientation.Horizontal);main.addWidget(split,1)
        left=QWidget();ll=QVBoxLayout(left);ll.setContentsMargins(0,0,0,0);split.addWidget(left)
        toolbar=QHBoxLayout();self.open_button=QPushButton('Buka PDF Contoh');self.open_button.clicked.connect(self.open_pdf);toolbar.addWidget(self.open_button);self.file_label=QLabel('Belum ada PDF');self.file_label.setWordWrap(True);toolbar.addWidget(self.file_label,1);ll.addLayout(toolbar)
        self.region_mode=QCheckBox('Gunakan region Visual Field Editor')
        custom=is_custom(template['profile']);self.region_mode.setChecked(custom);self.region_mode.setEnabled(not custom)
        self.region_mode.setToolTip('Region draft digunakan tanpa mengaktifkan template produksi. Parameter tanpa region tidak diuji.')
        ll.addWidget(self.region_mode);self.region_mode.toggled.connect(self.mark_stale)
        self.scope=QCheckBox('Simulasikan semua parameter terbaca');ll.addWidget(self.scope);self.scope.toggled.connect(self.mark_stale)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(False);self.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop);self.image=DragPreview(self);self.image.setAlignment(Qt.AlignmentFlag.AlignCenter);self.image.resize(500,140);self.scroll.setWidget(self.image);ll.addWidget(self.scroll,1)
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
        self.annotation_mode=QComboBox()
        for title,key in [('Single','single'),('Grouped (per halaman)','grouped'),('Individual (per region)','individual')]:self.annotation_mode.addItem(title,key)
        form.addRow('Mode anotasi produksi / uji',self.annotation_mode)
        self.annotation_mode.currentIndexChanged.connect(self.changed)
        self.simulation=QComboBox()
        for title,key in [('Layout biasa','normal'),('Kesalahan sebagian','partial'),('Kesalahan seluruh value','full'),('Value hilang (hipotetis)','missing'),('Value berlebih','extra'),('Value sesuai','matched'),('Koreksi custom','custom')]:self.simulation.addItem(title,key)
        form.addRow('Mode simulasi',self.simulation)
        self.simulation.currentIndexChanged.connect(self.mark_stale)
        self.note=QPlainTextEdit();self.note.setPlaceholderText('Opsional: masukkan teks koreksi simulasi untuk parameter terpilih.');self.note.setMaximumHeight(95);self.note_label=QLabel('Value acuan / isi textbox uji (tidak disimpan)');cl.addWidget(self.note_label);cl.addWidget(self.note)
        hint=QLabel('Lebar dan posisi merupakan preferensi. Tinggi bertambah jika teks panjang. Jika ruang tidak cukup, posisi alternatif dipakai; posisi otomatis melindungi value. Geser manual untuk menimpa posisi otomatis; periksa peringatan overlap.');hint.setWordWrap(True);cl.addWidget(hint)
        manual_reset=QPushButton('Kembalikan posisi otomatis');manual_reset.clicked.connect(self.reset_position);cl.addWidget(manual_reset);reset=QPushButton('Reset parameter');reset.clicked.connect(self.reset_field);cl.addWidget(reset);self.preview=QPushButton('Uji / Render Preview PDF');self.preview.setObjectName('primary');self.preview.clicked.connect(self.run_preview);cl.addWidget(self.preview);self.export=QPushButton('Simpan PDF Simulasi');self.export.clicked.connect(self.export_pdf);self.export.setEnabled(False);cl.addWidget(self.export);cl.addStretch()
        footer=QHBoxLayout();footer.addStretch();cancel=QPushButton('Batal');cancel.clicked.connect(self.reject);save=QPushButton('Simpan Layout Draft');save.setObjectName('primary');save.clicked.connect(self.save);footer.addWidget(cancel);footer.addWidget(save);main.addLayout(footer)
        if guided:
            self.scope.setChecked(True)
            self.region_mode.setChecked(any(f.get('regions') for f in template['fields']) or custom)
            advanced=QCheckBox('Tampilkan pengaturan lanjutan');cl.insertWidget(0,advanced)
            advanced_widgets=[self.gap,self.width,self.height,self.autoheight,self.font,self.priority,self.leader,self.annotation_mode,self.simulation,self.note,self.note_label]
            for w in advanced_widgets:
                label=form.labelForField(w)
                if label:label.hide()
                w.hide()
            def toggle_advanced(visible):
                for w in advanced_widgets:
                    w.setVisible(visible)
                    label=form.labelForField(w)
                    if label:label.setVisible(visible)
            advanced.toggled.connect(toggle_advanced)
            guide=QLabel('Render preview, lalu seret textbox ke posisi yang diinginkan. Periksa seluruh halaman, highlight, garis dan overlap.');guide.setWordWrap(True);cl.insertWidget(1,guide)
            self.review=QCheckBox('Saya telah meninjau preview seluruh halaman');self.review.setEnabled(False);cl.insertWidget(cl.indexOf(self.export),self.review);self.review.toggled.connect(self.set_reviewed)
            self.guided_save=save;save.setEnabled(False)
        self.field.currentTextChanged.connect(self.select_field);self.note.textChanged.connect(self.mark_stale)
        for w in (self.side,self.leader):w.currentIndexChanged.connect(self.changed)
        for w in (self.gap,self.width,self.height,self.font):w.valueChanged.connect(self.changed)
        for w in (self.autoheight,self.priority):w.toggled.connect(self.changed)
        self.select_field(self.field.currentText());self.update_nav()
    def values(self):
        return validate_settings(dict(side=self.side.currentData(),gap=self.gap.value(),width=self.width.value(),height=0.0 if self.autoheight.isChecked() else self.height.value(),font_size=self.font.value(),leader=self.leader.currentData(),priority=self.priority.isChecked(),annotation_mode=self.annotation_mode.currentData()))
    def changed(self,*_):
        if self.loading:return
        self.height.setEnabled(not self.autoheight.isChecked());cfg=self.values();old=self.layouts.get(self.field_name,{});
        if 'manual_offset' in old and old['side']==cfg['side']:cfg['manual_offset']=old['manual_offset']
        if 'instance_offsets' in old:cfg['instance_offsets']=copy.deepcopy(old['instance_offsets'])
        self.layouts[self.field_name]=cfg;self.dirty=True;self.mark_stale()
    def set_reviewed(self,checked):
        self.reviewed=bool(checked and self.export.isEnabled())
        self.guided_save.setEnabled(self.reviewed)
    def invalidate_review(self):
        if self.guided and hasattr(self,'review'):
            self.review.setChecked(False);self.review.setEnabled(False);self.reviewed=False;self.guided_save.setEnabled(False)
    def mark_stale(self,*_):
        self.invalidate_review()
        self.export.setEnabled(False)
        if self.source:
            self.result=None;self.placements=[];self.draw()
            self.status.setText('Preview belum sesuai pengaturan terbaru. Klik Uji / Render Preview PDF.')
    def select_field(self,field):
        if not field:return
        if self.field_name is not None and self.field_name!=field:self.note.clear()
        self.field_name=field;cfg=self.layouts.get(field,default_settings(field));self.loading=True
        self.side.setCurrentIndex(self.side.findData(cfg['side']));self.leader.setCurrentIndex(self.leader.findData(cfg['leader']));self.gap.setValue(cfg['gap']);self.width.setValue(cfg['width']);self.height.setValue(cfg['height'] or 60);self.autoheight.setChecked(not cfg['height']);self.height.setEnabled(bool(cfg['height']));self.font.setValue(cfg['font_size']);self.priority.setChecked(cfg['priority']);self.annotation_mode.setCurrentIndex(self.annotation_mode.findData(cfg.get('annotation_mode','single')));self.loading=False;self.mark_stale()
    def reset_position(self):
        if self.annotation_mode.currentData()!='single':
            if not self.selected_position or not self.selected_position[1]:
                self.status.setText('Klik kotak anotasi yang ingin direset.');return
            field,key=self.selected_position
            self.layouts.get(field,{}).get('instance_offsets',{}).pop(key,None)
        else:self.layouts.get(self.field_name,{}).pop('manual_offset',None)
        self.dirty=True;self.mark_stale()
        if self.source:self.run_preview()
    def move_annotation(self,p,delta):
        field=p['field']
        if self.simulation.currentData()!="normal" and field!=self.field_name:
            self.status.setText("Pilih mode Layout biasa untuk menggeser parameter lain.");return
        cfg=dict(self.layouts.get(field,default_settings(field)))
        old=copy.deepcopy(self.layouts);page=self.page
        with fitz.open(self.source) as doc:
            bounds=doc[page].rect
        x=max(6,min(p['rect'][0]+delta.x()/self.zoom,bounds.width-(p['rect'][2]-p['rect'][0])-6))
        y=max(6,min(p['rect'][1]+delta.y()/self.zoom,bounds.height-(p['rect'][3]-p['rect'][1])-6))
        key=p.get('position_key')
        offset=[x-p['anchor'][0],y-p['anchor'][1]]
        if key:
            cfg['instance_offsets']=dict(cfg.get('instance_offsets',{}));cfg['instance_offsets'][key]=offset
            if 'manual_offset' in old.get(field,{}):cfg['manual_offset']=old[field]['manual_offset']
            else:cfg.pop('manual_offset',None)
        else:cfg['manual_offset']=offset
        self.layouts[field]=cfg;self.field.setCurrentText(field);self.run_preview()
        actual=next((q for q in self.placements if q['key']==p['key'] and q['page']==page),None)
        if not self.export.isEnabled() or not actual:
            self.layouts=old;self.select_field(field);self.run_preview();self.status.setText('Posisi tidak aman atau di luar halaman. Posisi sebelumnya dipertahankan.')
        else:
            offset=[actual['rect'][0]-actual['anchor'][0],actual['rect'][1]-actual['anchor'][1]]
            if key:cfg['instance_offsets'][key]=offset
            else:cfg['manual_offset']=offset
            self.layouts[field]=cfg;self.dirty=True;self.status.setText('Posisi manual tersimpan dalam draft. Klik Simpan Layout Draft. | '+self.status.text())
        self.page=page;self.draw()
    def reset_field(self):
        self.layouts.pop(self.field_name,None);self.select_field(self.field_name);self.dirty=True
    def open_pdf(self):
        path,_=QFileDialog.getOpenFileName(self,'Pilih PDF asli','','PDF (*.pdf)')
        if not path:return
        try:
            with fitz.open(path) as doc:
                if doc.needs_pass or not 1<=len(doc)<=10:raise ValueError('PDF tanpa password, 1–10 halaman diperlukan.')
                if any(p.rect.width>2000 or p.rect.height>2000 for p in doc):raise ValueError('Ukuran halaman terlalu besar.')
            self.source=Path(path);self.result=None;self.placements=[];self.page=0;self.file_label.setText(self.source.name);self.draw();self.mark_stale()
        except Exception as exc:QMessageBox.warning(self,'PDF tidak dapat dibuka',str(exc))
    def run_preview(self):
        if not self.source:QMessageBox.information(self,'PDF contoh','Buka PDF asli terlebih dahulu.');return
        self.invalidate_review()
        target=Path(self.tmp.name)/'preview.pdf';self.export.setEnabled(False);self.result=None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if target.exists():target.unlink()
            stats=render_preview(self.source,self.template,self.layouts,self.field_name,self.scope.isChecked(),self.note.toPlainText()[:1500],target,use_regions=self.region_mode.isChecked(),simulation_mode=self.simulation.currentData(),annotation_mode=self.annotation_mode.currentData())
            self.placements=stats['placements'];self.result=target;self.page=next((p['page'] for p in stats['placements'] if p['field']==self.field_name),0);self.draw();self.export.setEnabled(True)
            if self.guided:self.review.setEnabled(bool(stats['boxes']) and not stats['overflow'])
            self.status.setText(f"Anotasi {stats['annotation_mode']} · Simulasi {stats['simulation_mode']}: {stats['matched_marks']} tanda sesuai · {stats['boxes']} box · {stats['overflow']} keluar halaman. Tidak diuji: "+(', '.join(stats['skipped']) or '—')+' | '+stats.get('position_summary','')+' | Sumber: '+stats['extraction_mode']+' | '+', '.join(k+': '+ '/'.join(v) for k,v in stats['region_status'].items() if any(x!='read' for x in v)))
        except Exception as exc:self.status.setText('Preview gagal: '+str(exc));QMessageBox.warning(self,'Preview gagal',str(exc))
        finally:QApplication.restoreOverrideCursor()
    def draw(self):
        path=self.result or self.source
        if not path:return
        with fitz.open(path) as doc:
            self.page=max(0,min(self.page,len(doc)-1));ratio=min(2.0,max(1.0,self.devicePixelRatioF()*1.5));pix=doc[self.page].get_pixmap(matrix=fitz.Matrix(self.zoom*ratio,self.zoom*ratio),alpha=False);png=pix.tobytes('png');self.page_label.setText(f'Halaman {self.page+1} / {len(doc)}');self.prev.setEnabled(self.page>0);self.next.setEnabled(self.page+1<len(doc))
        img=QPixmap();img.loadFromData(png,'PNG');img.setDevicePixelRatio(ratio);self.image.setPixmap(img);self.image.resize(img.deviceIndependentSize().toSize());self.zoom_label.setText(f'{self.zoom*100:.0f}%')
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
    def save(self):
        if self.guided and not (self.reviewed and self.export.isEnabled()):
            QMessageBox.information(self,'Tinjau preview','Render dan tinjau preview terbaru sebelum menyimpan draft.');return
        self.accept()
    def done(self,result):
        super().done(result);self.tmp.cleanup()

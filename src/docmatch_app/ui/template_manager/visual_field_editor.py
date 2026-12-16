"""Light-style visual editor for draft template regions only."""
from __future__ import annotations
import copy
from time import perf_counter
from docmatch_app.core.extraction.extraction_cache import ExtractionCache
from pathlib import Path
import pymupdf as fitz
from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QColor,QPen,QBrush,QPixmap,QTransform
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,QComboBox,QListWidget,QPlainTextEdit,QSplitter,QGraphicsView,QGraphicsScene,QFileDialog,QMessageBox,QDoubleSpinBox,QApplication,QScrollArea,QCheckBox)
from docmatch_app.core.extraction.visual_field_engine import validate_pdf,normalize_rect,page_rect,moved_rect,test_field


class FieldCanvas(QGraphicsView):
    regionEdited=Signal(object)
    def __init__(self):
        super().__init__();self.setScene(QGraphicsScene(self));self.setAlignment(Qt.AlignmentFlag.AlignCenter);self.setMinimumWidth(330);self.setBackgroundBrush(QColor('#E2E5E9'));self.setMouseTracking(True)
        self.bounds=None;self.active=None;self.mode='draw';self.drag=None;self.overlays=[];self.zoom=1.;self.setDragMode(QGraphicsView.DragMode.NoDrag)
    def show_page(self,page):
        self.drag=None;self.overlays=[];self.active=None;self.scene().clear();w,h=page.rect.width,page.rect.height;self.bounds=fitz.Rect(0,0,w,h)
        pix=page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False);img=QPixmap();img.loadFromData(pix.tobytes('png'),'PNG');item=self.scene().addPixmap(img);item.setTransform(QTransform.fromScale(w/img.width(),h/img.height()));self.scene().setSceneRect(0,0,w,h);self.set_zoom(self.zoom)
    def set_zoom(self,z):
        self.zoom=z;self.resetTransform();self.scale(z,z)
    def set_mode(self,mode):
        self.mode=mode;self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag if mode=='pan' else QGraphicsView.DragMode.NoDrag);self.setCursor(Qt.CursorShape.CrossCursor if mode=='draw' else Qt.CursorShape.ArrowCursor)
    def paint_regions(self,regions,active):
        for item in self.overlays:self.scene().removeItem(item)
        self.overlays=[];self.active=active;self.display_regions=regions
        for r,name,is_active in regions:
            color=QColor('#850D1C' if is_active else '#1976B5');pen=QPen(color);pen.setWidthF(1.5 if is_active else .9);pen.setCosmetic(True);fill=QColor(color);fill.setAlpha(32 if is_active else 13)
            item=self.scene().addRect(QRectF(r.x0,r.y0,r.width,r.height),pen,QBrush(fill));item.setZValue(2);self.overlays.append(item)
            if is_active:
                for x,y in [(r.x0,r.y0),(r.x1,r.y0),(r.x0,r.y1),(r.x1,r.y1)]:
                    s=3.5/self.zoom;handle=self.scene().addRect(x-s,y-s,2*s,2*s,pen,QBrush(QColor('white')));handle.setZValue(3);self.overlays.append(handle)
            title=self.scene().addSimpleText(name);title.setBrush(QBrush(color));title.setPos(r.x0,max(0,r.y0-15));title.setZValue(4);self.overlays.append(title)
    def _point(self,event):
        p=self.mapToScene(event.position().toPoint());return fitz.Point(p.x(),p.y())
    def mousePressEvent(self,event):
        if self.mode=='pan' or not self.bounds or event.button()!=Qt.MouseButton.LeftButton:return super().mousePressEvent(event)
        p=self._point(event)
        if not self.bounds.contains(p):return
        if self.mode=='draw':self.drag=('draw',p,None,None)
        elif self.active:
            r=self.active;corners=[(r.x0,r.y0,r.x1,r.y1),(r.x1,r.y0,r.x0,r.y1),(r.x0,r.y1,r.x1,r.y0),(r.x1,r.y1,r.x0,r.y0)]
            corner=next((c for c in corners if abs(p.x-c[0])<=8/self.zoom and abs(p.y-c[1])<=8/self.zoom),None)
            if corner:self.drag=('resize',p,r,fitz.Point(corner[2],corner[3]))
            elif r.contains(p):self.drag=('move',p,r,None)
        if self.drag:self.drag_regions=list(self.display_regions);event.accept()
    def _candidate(self,p):
        mode,start,r,opposite=self.drag;p=fitz.Point(max(0,min(p.x,self.bounds.width)),max(0,min(p.y,self.bounds.height)))
        if mode=='move':return moved_rect(r,p.x-start.x,p.y-start.y,self.bounds.width,self.bounds.height)
        a=opposite if mode=='resize' else start;return fitz.Rect(min(a.x,p.x),min(a.y,p.y),max(a.x,p.x),max(a.y,p.y))
    def mouseMoveEvent(self,event):
        if not self.drag:return super().mouseMoveEvent(event)
        r=self._candidate(self._point(event));other=[(rr,name,False) for rr,name,active in self.drag_regions if not active or self.drag[0]=='draw'];self.paint_regions(other+[(r,'Area terpilih',True)],r);event.accept()
    def mouseReleaseEvent(self,event):
        if not self.drag:return super().mouseReleaseEvent(event)
        mode=self.drag[0];r=self._candidate(self._point(event));self.drag=None;self.regionEdited.emit((mode,r));event.accept()


class VisualFieldEditor(QDialog):
    def __init__(self,parent,template,*,guided=False):
        super().__init__(parent)
        if template['builtin']:raise ValueError('Duplikasi template bawaan terlebih dahulu.')
        self.guided=guided;self.checked_fields={};self.last_test=None;self.template=copy.deepcopy(template);self.fields=self.template['fields'];self.doc=None;self.page=0;self.cache=ExtractionCache();self.loading=False;self.dirty=False
        self.setWindowTitle('DocMatch — Perbaiki Pembacaan PDF' if guided else 'DocMatch — Visual Field Editor');self.resize(1200,800);self.setMinimumSize(800,550);self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint,True)
        main=QVBoxLayout(self);head=QHBoxLayout();head.addWidget(QLabel('Visual Field Editor  |  '+template['name']));head.addStretch();head.addWidget(QLabel('Draft lokal · Offline'));main.addLayout(head)
        intro=QLabel('Gambar area VALUE, bukan label. Pilih region untuk grab / resize. Pengujian membaca area draft secara langsung; perlu lulus validasi sebelum dipilih di Pemeriksaan.');intro.setWordWrap(True);main.addWidget(intro)
        if guided:
            intro.setText("1. Buka PDF asli   →   2. Pilih parameter dan atur kotak value   →   3. Uji dan cocokkan hasil   →   4. Simpan draft")
            self.guide_status=QLabel();self.guide_status.setWordWrap(True);main.addWidget(self.guide_status)
        split=QSplitter(Qt.Orientation.Horizontal);main.addWidget(split,1)
        left=QWidget();ll=QVBoxLayout(left);ll.setContentsMargins(0,0,0,0);split.addWidget(left)
        toolbar=QHBoxLayout();op=QPushButton('Buka PDF Contoh');op.clicked.connect(self.open_pdf);toolbar.addWidget(op);self.filename=QLabel('Belum ada PDF');self.filename.setWordWrap(True);toolbar.addWidget(self.filename,1);ll.addLayout(toolbar)
        tools=QHBoxLayout();self.mode=QComboBox();self.mode.addItem('Gambar area baru','draw');self.mode.addItem('Grab / Resize area','edit');self.mode.addItem('Geser halaman','pan');tools.addWidget(self.mode,1);ll.addLayout(tools)
        self.canvas=FieldCanvas();ll.addWidget(self.canvas,1);self.canvas.regionEdited.connect(self.on_region);self.mode.currentIndexChanged.connect(lambda *_:self.canvas.set_mode(self.mode.currentData()));self.canvas.set_mode('draw')
        nav=QHBoxLayout();self.prev=QPushButton('‹');self.next=QPushButton('›');self.page_label=QLabel('Halaman —');self.zoom=QComboBox();self.zoom.addItems(['50%','75%','100%','125%','150%','200%']);self.zoom.setCurrentText('100%');fit=QPushButton('Fit halaman')
        for w in (self.prev,self.page_label,self.next,self.zoom,fit):nav.addWidget(w)
        ll.addLayout(nav);self.prev.clicked.connect(lambda:self.move_page(-1));self.next.clicked.connect(lambda:self.move_page(1));self.zoom.currentTextChanged.connect(self.zoom_changed);fit.clicked.connect(self.fit_page)
        right=QWidget();rl=QVBoxLayout(right);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(right);scroll.setMinimumWidth(320);split.addWidget(scroll);split.setSizes([760,390]);form=QFormLayout();rl.addLayout(form)
        self.field=QComboBox();self.field.addItems([f['name'] for f in self.fields]);form.addRow('Parameter',self.field);self.regions=QListWidget();self.regions.setMinimumHeight(90);rl.addWidget(QLabel('Region (urutan pembacaan)'));rl.addWidget(self.regions)
        rb=QHBoxLayout();remove=QPushButton('Hapus area');up=QPushButton('↑');down=QPushButton('↓');rb.addWidget(remove);rb.addWidget(up);rb.addWidget(down);rl.addLayout(rb);remove.clicked.connect(self.remove_region);up.clicked.connect(lambda:self.reorder(-1));down.clicked.connect(lambda:self.reorder(1))
        self.coords=[];coord_form=QFormLayout();rl.addLayout(coord_form)
        for title in ('X awal','Y awal','X akhir','Y akhir'):
            spin=QDoubleSpinBox();spin.setRange(0,100);spin.setDecimals(4);spin.setSuffix(' %');self.coords.append(spin);coord_form.addRow(title,spin)
        apply=QPushButton('Terapkan koordinat');apply.clicked.connect(self.apply_coords);rl.addWidget(apply)
        if guided:
            for spin in self.coords:spin.hide();coord_form.labelForField(spin).hide()
            apply.hide()
            advanced=QCheckBox("Tampilkan koordinat lanjutan");rl.addWidget(advanced)
            def toggle_coords(show):
                for spin in self.coords:spin.setVisible(show);coord_form.labelForField(spin).setVisible(show)
                apply.setVisible(show)
            advanced.toggled.connect(toggle_coords)
        self.all_overlay=QPushButton('Tampilkan field lain');self.all_overlay.setCheckable(True);self.all_overlay.toggled.connect(self.repaint_regions);rl.addWidget(self.all_overlay)
        self.ocr_enabled=QCheckBox('Gunakan OCR jika teks tidak terbaca (offline)');rl.addWidget(self.ocr_enabled);test=QPushButton('Uji Pembacaan Value');test.setObjectName('primary');test.clicked.connect(self.run_test);rl.addWidget(test);self.result=QPlainTextEdit();self.result.setReadOnly(True);self.result.setMinimumHeight(145);rl.addWidget(self.result);self.status=QLabel('Belum diuji');self.status.setWordWrap(True);rl.addWidget(self.status)
        if guided:
            self.confirm_read=QPushButton("Hasil sesuai PDF asli");self.confirm_read.clicked.connect(self.confirm_result);rl.addWidget(self.confirm_read)
            self.next_field=QPushButton("Parameter berikutnya");self.next_field.clicked.connect(lambda:self.field.setCurrentIndex((self.field.currentIndex()+1)%len(self.fields)));rl.addWidget(self.next_field)
            self.ocr_enabled.toggled.connect(self.reset_review)
        rl.addStretch()
        footer=QHBoxLayout();footer.addWidget(QLabel('Koordinat relatif 0–100% · PDF sumber tidak diubah'));footer.addStretch();cancel=QPushButton('Batal');cancel.clicked.connect(self.reject);save=QPushButton('Simpan Area Draft');save.setObjectName('primary');save.clicked.connect(self.save_guided if guided else self.accept);footer.addWidget(cancel);footer.addWidget(save);main.addLayout(footer)
        self.field.currentIndexChanged.connect(self.refresh);self.regions.currentRowChanged.connect(self.select_region);self.refresh();self.nav();self.update_guide()
    def current(self):return self.fields[self.field.currentIndex()]['regions']
    def refresh(self,*_,index=0):
        self.loading=True;self.regions.clear()
        for i,r in enumerate(self.current()):self.regions.addItem(f'Area {i+1} · Halaman {r[0]+1}')
        self.regions.setCurrentRow(min(index,len(self.current())-1));self.loading=False;self.select_region(self.regions.currentRow());self.stale()
    def stale(self,*_):
        self.result.clear();self.status.setText('Belum diuji dengan area terbaru.');self.last_test=None;self.update_guide()
    def reset_review(self,*_):
        self.checked_fields.clear();self.stale()
    def signature(self,index):
        return (repr(self.fields[index]['regions']),self.ocr_enabled.isChecked())
    def update_guide(self):
        if not self.guided:return
        count=sum(self.checked_fields.get(i)==self.signature(i) for i in range(len(self.fields)))
        self.guide_status.setText(f'Parameter ditinjau pada PDF ini: {count}/{len(self.fields)}. Ini bukan validasi produksi.')
        self.confirm_read.setEnabled(self.last_test==self.signature(self.field.currentIndex()) and bool(self.result.toPlainText().strip()))
    def confirm_result(self):
        if self.last_test!=self.signature(self.field.currentIndex()) or not self.result.toPlainText().strip():return
        self.checked_fields[self.field.currentIndex()]=self.last_test;self.update_guide()
    def save_guided(self):
        if not self.dirty:return self.reject()
        if QMessageBox.question(self,'Simpan draft','Simpan perubahan area sebagai draft? Pengujian ini bukan validasi produksi. Jalankan Template Validation sebelum aktivasi.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:self.accept()
    def select_region(self,index):
        if self.loading:return
        if 0<=index<len(self.current()):
            r=self.current()[index]
            for spin,v in zip(self.coords,r[1:]):spin.setValue(v*100);spin.setEnabled(True)
            if self.doc and r[0]<len(self.doc) and r[0]!=self.page:self.page=r[0];self.draw_page()
        else:
            for spin in self.coords:spin.setEnabled(False)
        self.repaint_regions()
    def open_pdf(self):
        path,_=QFileDialog.getOpenFileName(self,'Pilih PDF asli','','PDF (*.pdf)')
        if not path:return
        d=None
        try:d=fitz.open(path);validate_pdf(d)
        except Exception as exc:
            if d is not None:d.close()
            QMessageBox.warning(self,'PDF tidak dapat dibuka',str(exc));return
        if self.doc:self.doc.close()
        self.checked_fields.clear();self.doc=d;self.cache=ExtractionCache();self.page=0;self.filename.setText(Path(path).name);self.draw_page();self.stale()
    def draw_page(self):
        if not self.doc:return
        self.canvas.show_page(self.doc[self.page]);self.repaint_regions();self.nav()
    def nav(self):
        self.prev.setEnabled(bool(self.doc and self.page>0));self.next.setEnabled(bool(self.doc and self.page+1<len(self.doc)));self.page_label.setText(f'Halaman {self.page+1} / {len(self.doc)}' if self.doc else 'Halaman —')
    def move_page(self,d):
        if self.doc:self.page=max(0,min(len(self.doc)-1,self.page+d));self.draw_page()
    def zoom_changed(self,text):
        if text:self.canvas.set_zoom(int(text.rstrip('%'))/100);self.repaint_regions()
    def fit_page(self):
        if self.doc:
            p=self.doc[self.page];percent=max(5,int(min(self.canvas.viewport().width()/p.rect.width,self.canvas.viewport().height()/p.rect.height)*95));text=f'{percent}%';self.zoom.blockSignals(True)
            if self.zoom.findText(text)<0:self.zoom.addItem(text)
            self.zoom.setCurrentText(text);self.zoom.blockSignals(False);self.zoom_changed(text)
    def repaint_regions(self,*_):
        if not self.doc:return
        p=self.doc[self.page];items=[];active=None;idx=self.regions.currentRow()
        for f in self.fields:
            selected=f['name']==self.field.currentText()
            if not selected and not self.all_overlay.isChecked():continue
            for i,r in enumerate(f['regions']):
                if r[0]!=self.page:continue
                rect=page_rect(r,p.rect.width,p.rect.height);is_active=selected and i==idx;items.append((rect,f['name']+f' · {i+1}',is_active))
                if is_active:active=rect
        self.canvas.paint_regions(items,active)
    def on_region(self,data):
        mode,r=data;p=self.doc[self.page];idx=self.regions.currentRow()
        try:new=normalize_rect(self.page,r,p.rect.width,p.rect.height)
        except ValueError as exc:self.status.setText(str(exc));self.repaint_regions();return
        if mode=='draw':
            if len(self.current())>=100:self.status.setText('Maksimum 100 area.');self.repaint_regions();return
            self.current().append(new);idx=len(self.current())-1
        elif 0<=idx<len(self.current()) and self.current()[idx][0]==self.page:self.current()[idx]=new
        else:self.repaint_regions();return
        self.checked_fields.pop(self.field.currentIndex(),None);self.dirty=True;self.refresh(index=idx);self.mode.setCurrentIndex(1)
    def remove_region(self):
        i=self.regions.currentRow()
        if i>=0:del self.current()[i];self.checked_fields.pop(self.field.currentIndex(),None);self.dirty=True;self.refresh(index=max(0,i-1))
    def reorder(self,delta):
        i=self.regions.currentRow();j=i+delta
        if 0<=i<len(self.current()) and 0<=j<len(self.current()):self.current()[i],self.current()[j]=self.current()[j],self.current()[i];self.checked_fields.pop(self.field.currentIndex(),None);self.dirty=True;self.refresh(index=j)
    def apply_coords(self):
        i=self.regions.currentRow()
        if i<0:return
        new=[self.current()[i][0],*[s.value()/100 for s in self.coords]]
        try:
            page_rect(new,1,1)
            if self.doc and new[0]<len(self.doc):
                p=self.doc[new[0]];normalize_rect(new[0],page_rect(new,p.rect.width,p.rect.height),p.rect.width,p.rect.height)
        except ValueError as exc:self.status.setText(str(exc));return
        self.current()[i]=new;self.checked_fields.pop(self.field.currentIndex(),None);self.dirty=True;self.refresh(index=i)
    def run_test(self):
        if not self.doc:QMessageBox.information(self,'PDF contoh','Buka PDF terlebih dahulu.');return
        self.stale();QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            started=perf_counter()
            result=test_field(self.doc,self.template['profile'],self.current(),self.cache,regional_ocr=self.ocr_enabled.isChecked(), parameter=self.field.currentText());self.result.setPlainText(result['text']);status={'read':'Terbaca (verifikasi manual)','empty':'Tidak ada teks / scan','missing_page':'Halaman tidak tersedia','unknown_glyph':'Glyph tidak dikenal','unverified_glyph':'Hasil glyph perlu verifikasi','unsupported':'Decoder tidak tersedia','ocr_review':'OCR perlu verifikasi','ocr_unavailable':'OCR gagal / tidak tersedia'}
            self.status.setText((f"Area: {result['summary']['read']}/{result['summary']['total']} terbaca · {result['summary']['review']} perlu verifikasi · {result['summary']['unavailable']} gagal/kosong. Status: {result['aggregate_status']} (bukan jaminan akurasi).")+'\n'+'\n'.join(f"Area {i+1} · Hal. {r['page']+1}: {status[r['status']]} — {r['method']} · Confidence OCR: {r.get('confidence','—')} · Deteksi: {r.get('detection',{}).get('kind','—')} / {r.get('detection',{}).get('recommended_route','—')}" for i,r in enumerate(result['regions'])) if result['regions'] else 'Belum ada area untuk parameter ini.')
            validation=result['validation']
            self.status.setText(self.status.text()+'\nValidasi: '+validation['status']+' (draft; bukan izin koreksi otomatis). '+', '.join(validation['reasons'])+'\n'+'\n'.join(f"Area {v['region_id']}: {v['status']} — {', '.join(v['reasons']) or 'Tidak ada flag'}" for v in validation['regions']))
            if result['summary']['total'] and not result['summary']['unavailable'] and result['text'].strip():self.last_test=self.signature(self.field.currentIndex())
            stats=result['cache_stats']
            self.status.setText(self.status.text()+f"\nCache sesi: {stats['hits']} hit / {stats['misses']} miss · {stats['entries']} entri · {perf_counter()-started:.3f} s")
        except Exception as exc:self.status.setText('Uji gagal: '+str(exc))
        finally:QApplication.restoreOverrideCursor();self.update_guide()
    def done(self,result):
        if self.doc:self.doc.close();self.doc=None
        self.cache.clear()
        super().done(result)

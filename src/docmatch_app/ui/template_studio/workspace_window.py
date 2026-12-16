"""Unified workspace foundation: shared PDF preview and read-only tool context."""
from PySide6.QtCore import Qt, QTimer, QSize, Signal
from PySide6.QtGui import QFont, QColor, QPen, QBrush
from PySide6.QtWidgets import (QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QButtonGroup, QSplitter, QComboBox, QFileDialog, QMessageBox,
    QPlainTextEdit, QListWidget, QCheckBox, QStyle, QSizePolicy, QGraphicsSimpleTextItem, QGraphicsItem, QInputDialog, QApplication)
from docmatch_app.ui.template_manager.visual_field_editor import FieldCanvas
from docmatch_app.core.extraction.visual_field_engine import page_rect, normalize_rect
from docmatch_app.templates.annotation_settings import default_settings
import pymupdf as fitz
import tempfile
from pathlib import Path
from .workspace_state import WorkspaceState, TOOLS

class StudioCanvas(FieldCanvas):
    picked = Signal(int)
    def mousePressEvent(self,event):
        if self.mode == 'pick' and event.button() == Qt.MouseButton.LeftButton:
            point = self._point(event)
            hits = [(r.get_area(), i) for r,i in getattr(self,'targets',[]) if r.contains(point)]
            if hits: self.picked.emit(min(hits)[1])
            event.accept(); return
        super().mousePressEvent(event)

class StudioWindow(QDialog):
    def __init__(self, parent=None, template=None):
        super().__init__(parent)
        self.state = WorkspaceState(template)
        self.annotation_preview = None
        self.setStyleSheet("QDialog{background:#F3F4F6;color:#20232A} QPushButton{padding:4px 8px;min-height:22px;border:1px solid #D8DADF;border-radius:4px;background:white} QPushButton:hover{border-color:#850D1C} QListWidget::item{padding:4px 6px} QListWidget::item:selected{background:#F6DCE0;color:#20232A}")
        self.setWindowTitle('DocMatch — Universal Template Studio | History, Undo & Redo')
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1150, 740)
        self.setMinimumSize(780, 520)
        root = QVBoxLayout(self); root.setContentsMargins(8,8,8,8); root.setSpacing(6)
        bar = QHBoxLayout(); root.addLayout(bar)
        for text, action in [('Buka PDF', self.open_pdf), ('‹', lambda: self.navigate(-1)), ('›', lambda: self.navigate(1))]:
            b = QPushButton(text); b.setToolTip({"‹":"Halaman sebelumnya","›":"Halaman berikutnya"}.get(text,text)); b.clicked.connect(action); bar.addWidget(b)
        self.zoom = QComboBox(); self.zoom.addItems(['Fit Page', 'Fit Width', '50%', '75%', '100%', '125%', '150%', '200%']); self.zoom.setCurrentText('Fit Page'); bar.addWidget(self.zoom)
        self.labels = QComboBox(); self.labels.addItems(['Label terpilih','Semua label','Tanpa label']); bar.addWidget(self.labels)
        self.panel_toggle = QPushButton('Properties'); self.panel_toggle.setCheckable(True); self.panel_toggle.setChecked(True); bar.addWidget(self.panel_toggle)
        self.interaction = QComboBox(); self.interaction.addItems(['Pan','Pilih region','Gambar draft','Tambah region']); bar.addWidget(self.interaction)
        reset = QPushButton('Reset draft'); reset.clicked.connect(self.reset_draft); bar.addWidget(reset)
        validation = QPushButton('Validasi'); validation.clicked.connect(self.run_validation); bar.addWidget(validation)
        publish = QPushButton('Publish draft'); publish.clicked.connect(self.publish_draft); bar.addWidget(publish)
        history_bar = QHBoxLayout(); root.addLayout(history_bar)
        self.undo_button=QPushButton('Undo'); self.undo_button.clicked.connect(lambda: self.history_move(False)); history_bar.addWidget(self.undo_button)
        self.redo_button=QPushButton('Redo'); self.redo_button.clicked.connect(lambda: self.history_move(True)); history_bar.addWidget(self.redo_button)
        history=QPushButton('History'); history.clicked.connect(self.show_history); history_bar.addWidget(history); history_bar.addStretch()
        bar.addStretch(); close = QPushButton('Kembali'); close.clicked.connect(self.reject); bar.addWidget(close)
        split = QSplitter(Qt.Orientation.Horizontal); self.split = split; root.addWidget(split, 1)
        left = QWidget(); left.setStyleSheet('QWidget{background:#292B30;color:white} QPushButton{background:#3C3E42;color:white;padding:4px;border:0} QPushButton:checked{background:#850D1C}')
        left.setFixedWidth(100); ll = QVBoxLayout(left); ll.setContentsMargins(5,6,5,6); ll.setSpacing(5); ll.addWidget(QLabel('TOOLS')); self.group = QButtonGroup(self); self.group.setExclusive(True)
        for tool in TOOLS:
            b = QPushButton(tool); b.setFixedHeight(34); b.setToolTip({'Extraction':'Area pembacaan PDF','Annotation':'Posisi catatan koreksi','Layout':'Kelola draft layout'}[tool]); b.setIcon(self.style().standardIcon({'Extraction':QStyle.StandardPixmap.SP_FileIcon,'Annotation':QStyle.StandardPixmap.SP_FileDialogDetailedView,'Layout':QStyle.StandardPixmap.SP_FileDialogNewFolder}[tool])); b.setIconSize(QSize(14,14)); b.setCheckable(True); self.group.addButton(b); ll.addWidget(b); b.setChecked(tool == self.state.tool); b.clicked.connect(lambda checked=False,t=tool:self.select_tool(t))
        ll.addStretch(); split.addWidget(left)
        self.canvas = StudioCanvas(); self.canvas.set_mode('pan'); split.addWidget(self.canvas)
        right = QWidget(); self.right = right; right.setMinimumWidth(190); rl = QVBoxLayout(right); rl.setContentsMargins(4,4,4,4); self.heading = QLabel(); self.heading.setWordWrap(True); rl.addWidget(self.heading)
        self.fields = QListWidget(); self.fields.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.fields.setWordWrap(True); rl.addWidget(self.fields,2)
        self.editor = QWidget(); el = QVBoxLayout(self.editor); el.setContentsMargins(0,0,0,0)
        self.region_list = QComboBox(); el.addWidget(self.region_list)
        actions = QHBoxLayout(); el.addLayout(actions)
        for label, action in [('Koordinat','coords'),('Hapus','remove'),('↑','up'),('↓','down')]:
            b=QPushButton(label); b.clicked.connect(lambda checked=False,a=action:self.region_action(a)); actions.addWidget(b)
        self.ocr = QCheckBox('Regional OCR (review)'); el.addWidget(self.ocr)
        test=QPushButton('Uji Before / After'); test.clicked.connect(self.run_extraction); el.addWidget(test)
        rl.addWidget(self.editor)
        self.annotation_editor=QWidget(); al=QVBoxLayout(self.annotation_editor); al.setContentsMargins(0,0,0,0)
        for label, action in [('Atur posisi & garis',self.configure_annotation),('Offset manual / instance',self.offset_annotation),('Reset anotasi parameter',self.reset_annotation),('Render Preview PDF',self.render_annotation)]:
            b=QPushButton(label); b.clicked.connect(action); al.addWidget(b)
        rl.addWidget(self.annotation_editor)
        self.layout_editor=QWidget(); lay=QVBoxLayout(self.layout_editor); lay.setContentsMargins(0,0,0,0)
        for label,action in [('Layout baru',lambda:self.create_layout(False)),('Duplikasi layout',lambda:self.create_layout(True)),('Tambah parameter',lambda:self.edit_parameter('add')),('Hapus parameter',lambda:self.edit_parameter('remove')),('Deteksi PDF',self.detect_layout)]:
            b=QPushButton(label); b.clicked.connect(action); lay.addWidget(b)
        rl.addWidget(self.layout_editor)
        self.properties = QPlainTextEdit(); self.properties.setReadOnly(True); rl.addWidget(self.properties,1); split.addWidget(right); split.setSizes([100,750,280]); split.setChildrenCollapsible(False); split.setStretchFactor(0,0); split.setStretchFactor(1,1); split.setStretchFactor(2,0)
        self.status = QLabel(); root.addWidget(self.status)
        self.zoom.currentTextChanged.connect(self.change_zoom)
        self.labels.currentIndexChanged.connect(self.refresh_context)
        self.panel_toggle.toggled.connect(self.toggle_panel)
        split.splitterMoved.connect(lambda *_: QTimer.singleShot(0,self.apply_zoom))
        self.fields.currentRowChanged.connect(self.field_changed)
        self.interaction.currentIndexChanged.connect(self.update_mode)
        self.canvas.picked.connect(self.fields.setCurrentRow)
        self.canvas.regionEdited.connect(self.edit_region)
        for field in (self.state.template or {}).get('fields',[]): self.fields.addItem(field['name'])
        if self.fields.count(): self.fields.setCurrentRow(0)
        self.refresh_context()

    def run_validation(self):
        from .independent_validation import validate, SCOPES
        import json
        scope, ok = QInputDialog.getItem(self, 'Validasi independen', 'Scope', list(SCOPES), SCOPES.index(self.state.tool), False)
        if not ok: return
        samples = []
        if scope != 'Layout':
            paths, _ = QFileDialog.getOpenFileNames(self, 'Pilih PDF sampel (maksimal 10)', '', 'PDF (*.pdf)')
            if not paths: return
            for path in paths:
                expected = {}
                if scope == 'Extraction':
                    for field in (self.state.template or {}).get('fields', []):
                        value, ok = QInputDialog.getMultiLineText(self, 'Nilai acuan', Path(path).name + ' | ' + field['name'])
                        if not ok: return
                        expected[field['name']] = value
                samples.append((path, expected))
        try:
            from .smart_publish import save_evidence
            report = save_evidence(Path(self.parent().path), self.state.template, scope, samples) if hasattr(self.parent(), 'path') else validate(self.state.template, scope, samples)
            dialog = QDialog(self); dialog.setWindowTitle('Validasi — ' + report['status']); dialog.resize(720,480)
            layout = QVBoxLayout(dialog); output = QPlainTextEdit(); output.setReadOnly(True)
            output.setPlainText(json.dumps(report, ensure_ascii=False, indent=2)); layout.addWidget(output)
            close = QPushButton('Tutup'); close.clicked.connect(dialog.accept); layout.addWidget(close); dialog.exec()
        except Exception as exc: QMessageBox.warning(self, 'Validasi', str(exc))

    def publish_draft(self):
        import json
        from .smart_publish import prepare, publish
        from .independent_validation import SCOPES
        manager = self.parent()
        if not hasattr(manager, 'path'): return
        scope, ok = QInputDialog.getItem(self, 'Publish draft', 'Scope', list(SCOPES), SCOPES.index(self.state.tool), False)
        if not ok: return
        try:
            _, candidate = prepare(manager.data, self.state.baseline, self.state.template, scope)
            dialog = QDialog(self); dialog.setWindowTitle('Before / After — draft lokal'); dialog.resize(760,520)
            layout = QVBoxLayout(dialog); output = QPlainTextEdit(); output.setReadOnly(True)
            output.setPlainText(json.dumps({'before':self.state.baseline,'after':candidate},ensure_ascii=False,indent=2)); layout.addWidget(output)
            confirm = QPushButton('Simpan draft (nonaktif)'); confirm.clicked.connect(dialog.accept); layout.addWidget(confirm)
            if not dialog.exec(): return
            data, candidate, backup = publish(manager.path, manager.data, self.state.baseline, self.state.template, scope)
            self.state.publish_checkpoint(candidate)
            manager.data = data; manager.refresh_carriers(); manager.select_template(candidate['id'])
            QMessageBox.information(self,'Draft tersimpan',f'Backup: {backup}\nAktivasi produksi tetap memerlukan validasi lengkap di Template Manager.')
            self.refresh_context()
        except Exception as exc: QMessageBox.warning(self,'Publish ditolak',str(exc))

    def history_move(self, redo):
        if (self.state.redo() if redo else self.state.undo()):
            self.clear_annotation_preview(); self.reload_fields()

    def show_history(self):
        import json
        dialog=QDialog(self); dialog.setWindowTitle('History — sesi aktif'); dialog.resize(720,500)
        layout=QVBoxLayout(dialog); output=QPlainTextEdit(); output.setReadOnly(True)
        h=self.state.history
        output.setPlainText(h.checkpoint+'\n'+json.dumps([{'status':'Applied' if i<h.cursor else 'Redo available','action':e[0],'before':e[1][0],'after':e[2][0]} for i,e in enumerate(h.entries)],ensure_ascii=False,indent=2))
        layout.addWidget(output); close=QPushButton('Tutup'); close.clicked.connect(dialog.accept); layout.addWidget(close); dialog.exec()

    def reload_fields(self):
        self.fields.blockSignals(True); self.fields.clear()
        for f in (self.state.template or {}).get('fields',[]): self.fields.addItem(f['name'])
        if self.fields.count(): self.fields.setCurrentRow(self.state.selected)
        self.fields.blockSignals(False); self.refresh_context()

    def create_layout(self, duplicate):
        t=self.state.template or {}
        name,ok=QInputDialog.getText(self,'Layout','Nama layout',text=t.get('name','')+' Copy' if duplicate else '')
        if not ok:return
        kind=t.get('kind'); issuer=t.get('shipping_line',t.get('profile',''))
        if not duplicate:
            kind,ok=QInputDialog.getItem(self,'Jenis dokumen','Jenis',['BL / SWB','SI','PL'],0,False)
            if not ok:return
            issuer,ok=QInputDialog.getText(self,'Penerbit','ID profil bawaan atau nama penerbit baru',text=issuer)
            if not ok:return
        if self.state.dirty and QMessageBox.question(self,'Ganti draft','Ganti draft aktif?')!=QMessageBox.StandardButton.Yes:return
        try:
            self.state.create_layout(name,kind,issuer,duplicate); self.clear_annotation_preview(); self.reload_fields()
        except ValueError as exc: QMessageBox.warning(self,'Layout',str(exc))

    def edit_parameter(self,action):
        name=None
        if action=='add':
            name,ok=QInputDialog.getText(self,'Parameter','Nama parameter')
            if not ok:return
        elif QMessageBox.question(self,'Hapus parameter','Hapus parameter beserta region dan pengaturannya?')!=QMessageBox.StandardButton.Yes:return
        try:
            self.state.edit_parameter(action,name); self.reload_fields()
        except ValueError as exc: QMessageBox.warning(self,'Parameter',str(exc))

    def detect_layout(self):
        try:
            result=self.state.detect_layout(); self.properties.setPlainText(result.summary()+'\n'+str(result.evidence)+'\nRekomendasi saja, bukan validasi.')
        except Exception as exc: QMessageBox.warning(self,'Deteksi',str(exc))

    def clear_annotation_preview(self):
        if self.annotation_preview is not None:
            self.annotation_preview.close(); self.annotation_preview=None
            if self.state.document is not None: self.canvas.show_page(self.state.document[self.state.page])

    def configure_annotation(self):
        try:
            cfg=self.state.annotation_config()
            side,ok=QInputDialog.getItem(self,'Posisi','Sisi textbox',['auto','right','left','top','bottom'],['auto','right','left','top','bottom'].index(cfg['side']),False)
            if not ok:return
            leader,ok=QInputDialog.getItem(self,'Garis','Preferensi garis',['adaptive','straight','elbow','marker'],['adaptive','straight','elbow','marker'].index(cfg['leader']),False)
            if not ok:return
            mode,ok=QInputDialog.getItem(self,'Mode','Jumlah anotasi',['single','grouped','individual'],['single','grouped','individual'].index(cfg.get('annotation_mode','single')),False)
            if not ok:return
            values,ok=QInputDialog.getText(self,'Dimensi (pt)','gap, width, height (0=auto), font_size',text=', '.join(str(cfg[k]) for k in ('gap','width','height','font_size')))
            if not ok:return
            nums=list(map(float,values.split(',')))
            if len(nums)!=4:raise ValueError('Masukkan empat angka')
            self.state.edit_annotation(dict(side=side,leader=leader,annotation_mode=mode,**dict(zip(('gap','width','height','font_size'),nums))))
            self.clear_annotation_preview(); self.refresh_context()
        except (ValueError,KeyError,IndexError,TypeError) as exc: QMessageBox.warning(self,'Anotasi',str(exc))

    def offset_annotation(self):
        try:
            cfg=self.state.annotation_config(); key=None
            if cfg.get('annotation_mode','single')!='single':
                keys=[p['position_key'] for p in getattr(self,'annotation_placements',[]) if p.get('position_key') and p['page']==self.state.page]
                if self.annotation_preview is None or not keys:raise ValueError('Render preview pada halaman ini terlebih dahulu')
                key,ok=QInputDialog.getItem(self,'Instance','Pilih instance',keys,0,False)
                if not ok:return
            old=cfg.get('instance_offsets',{}).get(key,[0,0]) if key else cfg.get('manual_offset',[0,0])
            value,ok=QInputDialog.getText(self,'Offset relatif anchor (pt)','dx, dy',text=', '.join(map(str,old)))
            if not ok:return
            offset=list(map(float,value.split(',')))
            if key:
                offsets=cfg.get('instance_offsets',{}); offsets[key]=offset; self.state.edit_annotation({'instance_offsets':offsets})
            else:self.state.edit_annotation({'manual_offset':offset})
            self.clear_annotation_preview(); self.refresh_context()
        except (ValueError,KeyError,IndexError,TypeError) as exc: QMessageBox.warning(self,'Anotasi',str(exc))

    def reset_annotation(self):
        if self.fields.currentRow()<0:return
        self.state.reset_annotation(); self.clear_annotation_preview(); self.refresh_context()

    def render_annotation(self):
        self.clear_annotation_preview()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            with tempfile.TemporaryDirectory(prefix='docmatch-studio-') as tmp:
                target=Path(tmp)/'preview.pdf'; stats=self.state.render_annotation(target)
                self.annotation_preview=fitz.open(stream=target.read_bytes(),filetype='pdf')
            self.annotation_placements=stats['placements']; self.annotation_summary=f"SIMULASI | {stats['boxes']} box | overflow: {stats['overflow']} | {stats['position_summary']}"
            self.render_page()
        except Exception as exc:
            self.clear_annotation_preview(); self.properties.setPlainText('Preview gagal: '+str(exc))
        finally: QApplication.restoreOverrideCursor()

    def field_changed(self,index):
        self.clear_annotation_preview()
        if index >= 0: self.state.select_field(index)
        self.refresh_context()

    def update_mode(self,*_):
        mode = ['pan','pick','draw','draw'][self.interaction.currentIndex()]
        self.canvas.set_mode(mode if self.state.tool == 'Extraction' else 'pan')

    def edit_region(self,data):
        if self.state.tool != 'Extraction' or self.state.document is None or self.fields.currentRow()<0: return
        try:
            p = self.state.document[self.state.page]
            region=normalize_rect(self.state.page,data[1],p.rect.width,p.rect.height)
            self.state.edit_regions('add' if self.interaction.currentIndex()==3 or self.region_list.count()==0 else 'replace', self.region_list.currentIndex(), region)
        except (ValueError, IndexError, KeyError) as exc:
            QMessageBox.warning(self,'Draft tidak diubah',str(exc))
        self.refresh_context()

    def region_action(self, action):
        try:
            index=self.region_list.currentIndex()
            if index<0: raise ValueError('Pilih region')
            if action=='coords':
                old=self.state.template['fields'][self.state.selected]['regions'][index]
                value,ok=QInputDialog.getText(self,'Koordinat normalisasi','x0, y0, x1, y1 (0–1)',text=', '.join(str(v) for v in old[1:]))
                if not ok: return
                self.state.edit_regions('replace',index,[old[0],*map(float,value.split(','))])
            else: self.state.edit_regions(action,index)
        except (ValueError,IndexError,KeyError,TypeError) as exc: QMessageBox.warning(self,'Region',str(exc))
        self.refresh_context()

    def run_extraction(self):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            before,after=self.state.compare_extraction(self.ocr.isChecked())
            lines=[]
            for title,result in [('BEFORE',before),('AFTER',after)]:
                lines.extend([title,result['text'],str(result['aggregate_status']),str(result['validation']['status'])])
                lines.extend(f"Hal. {r['page']+1}: {r['status']} / {r['method']}" for r in result['regions'])
            self.properties.setPlainText('\n'.join(lines))
        except Exception as exc: self.properties.setPlainText('Uji gagal: '+str(exc))
        finally: QApplication.restoreOverrideCursor()

    def reset_draft(self):
        if self.state.dirty and QMessageBox.question(self,'Reset draft','Buang perubahan sementara?') != QMessageBox.StandardButton.Yes: return
        self.clear_annotation_preview(); self.state.reset_draft(); self.reload_fields()

    def open_pdf(self):
        path,_ = QFileDialog.getOpenFileName(self,'Pilih PDF','','PDF (*.pdf)')
        if path: self.load_pdf(path)

    def load_pdf(self,path):
        if self.state.dirty and QMessageBox.question(self,'Ganti PDF','Pertahankan draft sementara untuk PDF baru?') != QMessageBox.StandardButton.Yes: return False
        try: self.state.open_pdf(path)
        except Exception as exc:
            QMessageBox.warning(self,'PDF tidak dapat dibuka',str(exc) or type(exc).__name__); return False
        self.clear_annotation_preview(); self.render_page(); return True

    def navigate(self,delta):
        self.state.move_page(delta); self.render_page()

    def change_zoom(self,text):
        self.apply_zoom()

    def toggle_panel(self,visible):
        self.right.setVisible(visible)
        QTimer.singleShot(0,self.apply_zoom)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'canvas'): QTimer.singleShot(0,self.apply_zoom)

    def apply_zoom(self):
        text=self.zoom.currentText()
        if text.startswith('Fit'):
            if self.state.document is None: return
            page=(self.annotation_preview or self.state.document)[self.state.page].rect
            viewport=self.canvas.viewport().size()
            z=max(1,viewport.width()-12)/page.width
            if text=='Fit Page': z=min(z,max(1,viewport.height()-12)/page.height)
        else: z=int(text.rstrip('%'))/100
        self.state.zoom=z; self.canvas.set_zoom(z)
        self.refresh_context()

    def select_tool(self,tool):
        self.clear_annotation_preview(); self.state.select_tool(tool); self.update_mode(); self.refresh_context()

    def render_page(self):
        if self.state.document is not None:
            self.canvas.show_page((self.annotation_preview or self.state.document)[self.state.page]); self.apply_zoom()
        self.refresh_context()

    def refresh_context(self,*_):
        self.undo_button.setEnabled(self.state.history.cursor>0)
        self.redo_button.setEnabled(self.state.history.cursor<len(self.state.history.entries))
        s = self.state; t = s.template or {}; fields = t.get('fields',[]); i = self.fields.currentRow(); field = fields[i] if 0 <= i < len(fields) else {}
        self.heading.setText(s.tool + ' · Draft preview')
        self.editor.setVisible(s.tool=='Extraction')
        self.annotation_editor.setVisible(s.tool=='Annotation')
        self.layout_editor.setVisible(s.tool=='Layout')
        self.editor.setEnabled(bool(field)); self.annotation_editor.setEnabled(bool(field))
        previous=self.region_list.currentIndex(); self.region_list.clear()
        for n,r in enumerate(field.get('regions',[])): self.region_list.addItem(f'Region {n+1} · Hal. {r[0]+1}')
        if self.region_list.count(): self.region_list.setCurrentIndex(max(0,min(previous,self.region_list.count()-1)))
        lines = [f"Template: {t.get('name','Belum dipilih')}", f"Parameter: {field.get('name','—')}"]
        if s.tool == 'Extraction': lines += ['Region:', str(field.get('regions',[]))]
        elif s.tool == 'Annotation': lines += ['Konfigurasi anotasi:', str(s.annotation_config()) if field else '—', self.annotation_summary if self.annotation_preview is not None else 'Klik Render Preview PDF untuk hasil terbaru.']
        else: lines += [f"Jenis: {t.get('kind','—')}", f"ID: {t.get('id','—')}", f"Profile: {t.get('profile','—')}"]
        self.properties.setPlainText('\n'.join(lines))
        if s.document is not None and self.annotation_preview is None:
            p = s.document[s.page]; regions=[]; active=None
            self.canvas.targets=[]
            if s.tool in ('Extraction','Layout','Annotation'):
                for index,f in enumerate(fields):
                    if s.tool == 'Annotation' and f is not field: continue
                    for r in f.get('regions',[]):
                        if r[0] == s.page:
                            rect=page_rect(r,p.rect.width,p.rect.height); selected=f is field; regions.append((rect,f['name'],selected)); self.canvas.targets.append((rect,index)); active=rect if selected else active
            self.canvas.paint_regions(regions,active)
            # Hide labels independently of region geometry; keep legacy canvas unchanged.
            titles=[item for item in self.canvas.overlays if isinstance(item,QGraphicsSimpleTextItem)]
            for item,(_,_,selected) in zip(titles,regions):
                item.setVisible(self.labels.currentIndex()==1 or (self.labels.currentIndex()==0 and selected))
                font=QFont(item.font()); font.setPixelSize(11); item.setFont(font)
                item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations,True)
        self.status.setText(f'{s.path.name if s.path else "Belum ada PDF"} | Halaman {s.page+1 if s.document is not None else 0}/{len(s.document) if s.document is not None else 0} | Draft {"diubah" if s.dirty else "bersih"} — sementara; belum publish.')

    def done(self,result):
        if self.state.dirty and QMessageBox.question(self,'Tutup studio','Buang draft sementara?') != QMessageBox.StandardButton.Yes: return
        self.clear_annotation_preview(); self.state.close(); super().done(result)

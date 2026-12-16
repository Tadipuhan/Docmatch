"""Light-style draft validation dialog. Results are sample-specific, not activation."""
from __future__ import annotations
import copy
import sys
import time
import json
from pathlib import Path
import tempfile
import pymupdf as fitz
from PySide6.QtCore import Qt, QProcess, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QPlainTextEdit,QMessageBox,
    QProgressBar,QCheckBox,QTabWidget,QWidget,QScrollArea,QSplitter)
from docmatch_app.ui.template_manager.template_workspace import STYLE, label
from docmatch_app.templates.template_validation import validate_sample, passed_record, save_blockers

class ValidationWorker(QProcess):
    def __init__(self,parent,path,template,expected,output,extraction_only=False):
        super().__init__(parent)
        self.request=output.with_name('validation_request.json');self.response=output.with_name('validation_response.json')
        self.response.unlink(missing_ok=True)
        self.request.write_text(json.dumps([str(path),template,expected,str(output),extraction_only],ensure_ascii=False),encoding='utf-8')
        root=str(Path(__file__).resolve().parents[3])
        self.setProgram(sys.executable)
        self.setArguments(['-c','import sys; sys.path.insert(0,sys.argv[1]); from docmatch_app.services.validation_worker import main; main(sys.argv[2],sys.argv[3])',root,str(self.request),str(self.response)])
        self.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

class TemplateValidationEditor(QDialog):
    def __init__(self,parent,template,*,fixed_source=None,initial_expected=None,protected_sources=(),selective=False, preserve_reuse=False):
        super().__init__(parent);self.setStyleSheet(STYLE);self.setWindowTitle('Template Validation — '+template['name']);self.resize(1100,740);self.setMinimumSize(780,530)
        self.template=copy.deepcopy(template);self.tmp=tempfile.TemporaryDirectory();self.source=None;self.report=None;self.record=None;self.worker=None;self.expected={};self.page=0;self.show_source=True;self.output=Path(self.tmp.name)/'preview.pdf'
        self.selective=selective;self.preserve_reuse=preserve_reuse;self.fixed_source=fixed_source is not None;self.protected_sources=tuple(Path(p) for p in protected_sources)
        main=QVBoxLayout(self);main.addWidget(label('Validasi ekstraksi & anotasi','sectionTitle'));main.addWidget(label('Masukkan value yang benar dengan membaca PDF asli secara independen. Acuan kosong harus dinyatakan eksplisit. Status lulus berlaku untuk sampel ini. Reuse layout dapat diaktifkan secara opsional untuk field native yang memenuhi syarat.','muted'))
        top=QHBoxLayout();self.open=QPushButton('Buka PDF Contoh');self.open.clicked.connect(self.open_pdf);top.addWidget(self.open);self.filename=label('Belum ada PDF');top.addWidget(self.filename,1);self.run_button=QPushButton('Jalankan Validasi');self.run_button.setObjectName('primary');self.run_button.clicked.connect(lambda:self.run_validation());top.addWidget(self.run_button);self.extract_button=QPushButton('Uji Extraction Saja');self.extract_button.clicked.connect(lambda:self.run_validation(True));top.addWidget(self.extract_button);main.addLayout(top)
        split=QSplitter(Qt.Orientation.Horizontal);main.addWidget(split,1)
        left=QWidget();ll=QVBoxLayout(left);self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['Parameter','Acuan','Hasil ekstraksi','Status']);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);self.table.setAlternatingRowColors(True);ll.addWidget(self.table,1);self.table.itemSelectionChanged.connect(self.select_row)
        self.acuan=QPlainTextEdit();self.acuan.setPlaceholderText('Ketik value acuan dari PDF asli (bukan salinan otomatis hasil ekstraksi)');self.acuan.setMaximumHeight(105);ll.addWidget(label('Acuan parameter terpilih'));ll.addWidget(self.acuan)
        buttons=QHBoxLayout();self.set_ref=QPushButton('Tetapkan acuan');self.set_ref.clicked.connect(self.set_expected);buttons.addWidget(self.set_ref);self.absent=QPushButton('Nyatakan kosong');self.absent.clicked.connect(self.set_empty);buttons.addWidget(self.absent);self.clear_ref=QPushButton('Hapus acuan');self.clear_ref.clicked.connect(self.remove_expected);buttons.addWidget(self.clear_ref);ll.addLayout(buttons);split.addWidget(left)
        right=QWidget();rl=QVBoxLayout(right);self.tabs=QTabWidget();rl.addWidget(self.tabs,1);self.issues=QPlainTextEdit();self.issues.setReadOnly(True);self.tabs.addTab(self.issues,'Temuan Validasi')
        self.image=QLabel();self.image.setAlignment(Qt.AlignmentFlag.AlignCenter);self.scroll=QScrollArea();self.scroll.setWidget(self.image);self.scroll.setWidgetResizable(False);pv=QWidget();pl=QVBoxLayout(pv);pl.addWidget(self.scroll,1);nav=QHBoxLayout();self.prev=QPushButton('‹');self.prev.clicked.connect(lambda:self.move(-1));self.next=QPushButton('›');self.next.clicked.connect(lambda:self.move(1));self.page_label=QLabel('—');nav.addWidget(self.prev);nav.addWidget(self.page_label);nav.addWidget(self.next);self.source_view=QCheckBox('Lihat PDF asli');self.source_view.setChecked(True);self.source_view.toggled.connect(self.toggle_source);nav.addWidget(self.source_view);nav.addStretch();pl.addLayout(nav);self.tabs.addTab(pv,'PDF / Preview Anotasi');split.addWidget(right);split.setSizes([540,520])
        self.status=label('Belum diuji','muted');main.addWidget(self.status);self.blockers=QLabel();self.blockers.setWordWrap(True);main.addWidget(self.blockers);self.progress=QProgressBar();self.progress.setRange(0,0);self.progress.hide();main.addWidget(self.progress);self.clock=QTimer(self);self.clock.setInterval(250);self.clock.timeout.connect(self.tick);self.stop=QPushButton('Batalkan Validasi');self.stop.clicked.connect(self.abort_validation);self.stop.hide();main.addWidget(self.stop);self.ack=QCheckBox('Saya sudah meninjau seluruh peringatan dan preview PDF');self.ack.toggled.connect(self.update_buttons);main.addWidget(self.ack)
        self.reuse=QCheckBox('Izinkan penggunaan ulang pada PDF baru dengan layout native kompatibel');self.reuse.setToolTip('Hanya field tetap halaman pertama; setiap PDF baru diperiksa dan perlu konfirmasi.');main.addWidget(self.reuse)
        foot=QHBoxLayout();self.export=QPushButton('Ekspor Laporan JSON');self.export.clicked.connect(self.export_report);foot.addWidget(self.export);self.pdf=QPushButton('Simpan PDF Simulasi');self.pdf.clicked.connect(self.export_pdf);foot.addWidget(self.pdf);foot.addStretch();self.cancel=QPushButton('Tutup');self.cancel.clicked.connect(self.reject);foot.addWidget(self.cancel);self.save=QPushButton('Simpan Status Lulus Sampel');self.save.setObjectName('primary');self.save.clicked.connect(self.save_pass);foot.addWidget(self.save);main.addLayout(foot)
        if self.fixed_source:
            self.source=Path(fixed_source);self.filename.setText(self.source.name);self.expected=dict(initial_expected or {})
            self.open.hide();self.reuse.hide();self.save.setText('Konfirmasi Sampel');self.draw()
            if selective:self.setWindowTitle('Validasi perubahan anotasi — acuan tersimpan');self.save.setText('Simpan Bukti Validasi')
        self.refresh_rows();self.update_buttons()
    def selected_field(self):
        row=self.table.currentRow();return self.template['fields'][row]['name'] if 0<=row<len(self.template['fields']) else None
    def select_row(self):
        f=self.selected_field();self.acuan.setPlainText(self.expected.get(f,''))
    def refresh_rows(self):
        current=self.table.currentRow();data={r['field']:r for r in self.report['rows']} if self.report else {};self.table.setRowCount(len(self.template['fields']))
        for i,f in enumerate(self.template['fields']):
            name=f['name'];r=data.get(name,{});values=(name, self.expected[name] or '(kosong eksplisit)' if name in self.expected else 'Belum diisi',r.get('actual','—'),{'pass':'Lulus','fail':'Gagal','review':'Perlu review','optional_empty':'Opsional kosong'}.get(r.get('status'),'Belum diuji'))
            for j,value in enumerate(values):
                item=QTableWidgetItem(str(value));item.setToolTip(str(value));self.table.setItem(i,j,item)
        if self.table.rowCount():self.table.selectRow(max(0,current))
    def stale(self):
        self.report=None;self.show_source=True;self.ack.setChecked(False);self.reuse.setChecked(False);self.issues.clear();self.source_view.setChecked(True);self.image.clear();self.page_label.setText('—');self.draw();self.status.setText('Konfigurasi/acuan berubah. Jalankan validasi kembali.');self.refresh_rows();self.update_buttons()
    def set_expected(self):
        f=self.selected_field();v=self.acuan.toPlainText()
        if f and v.strip():
            if len(v)>20000:QMessageBox.warning(self,'Acuan terlalu panjang','Maksimal 20000 karakter.');return
            self.expected[f]=v;self.stale()
        else:QMessageBox.information(self,'Acuan','Isi value atau gunakan Nyatakan kosong.')
    def set_empty(self):
        f=self.selected_field()
        if f:self.expected[f]='';self.stale()
    def remove_expected(self):
        self.expected.pop(self.selected_field(),None);self.stale()
    def open_pdf(self):
        p,_=QFileDialog.getOpenFileName(self,'Pilih PDF asli','','PDF (*.pdf)')
        if not p:return
        try:
            from docmatch_app.core.extraction.visual_field_engine import validate_pdf
            with fitz.open(p) as doc:validate_pdf(doc)
        except Exception as exc:QMessageBox.warning(self,'PDF tidak valid',str(exc));return
        self.source=Path(p);self.page=0;self.expected={};self.filename.setText(self.source.name);self.stale()
    def update_buttons(self):
        busy=self.worker is not None
        for w in (self.open,self.table,self.acuan,self.set_ref,self.absent,self.clear_ref,self.cancel,self.prev,self.next):w.setEnabled(not busy)
        if self.selective:
            for w in (self.acuan,self.set_ref,self.absent,self.clear_ref):w.setEnabled(False)
        self.open.setEnabled(not busy and not self.fixed_source)
        self.run_button.setEnabled(not busy and self.source is not None);self.export.setEnabled(not busy and self.report is not None);self.pdf.setEnabled(not busy and bool(self.report and self.report['preview']));self.save.setEnabled(not busy and bool(self.report and self.report['ready'] and self.ack.isChecked()));self.ack.setEnabled(not busy and self.report is not None);self.reuse.setEnabled(not busy and bool(self.report and self.report['ready']) and not self.template['profile'].startswith('waybill_custom_'));self.source_view.setEnabled(not busy and bool(self.report and self.report['preview']))
        reasons=save_blockers(self.report,self.ack.isChecked(),busy)
        self.blockers.setText(" | ".join(reasons) or "Siap menyimpan bukti validasi.")
        self.save.setToolTip("\n".join(reasons))
        self.extract_button.setEnabled(not busy and self.source is not None and not self.selective)
    def run_validation(self,extraction_only=False):
        if not self.source or self.worker:return
        field=self.selected_field();typed=self.acuan.toPlainText()
        if not self.selective and field and typed.strip() and typed!=self.expected.get(field,''):
            if len(typed)>20000:
                QMessageBox.warning(self,'Acuan terlalu panjang','Maksimal 20000 karakter.');return
            if QMessageBox.question(self,'Acuan belum ditetapkan','Simpan teks acuan yang sedang diketik untuk '+field+' sebelum validasi?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.Yes)!=QMessageBox.StandardButton.Yes:return
            self.expected[field]=typed
        self.stale();self.output.unlink(missing_ok=True);self.status.setText('Menguji ekstraksi dan rendering anotasi...');self.issues.setPlainText('Validasi sedang berjalan. Acuan yang belum diisi akan ditandai Perlu review. Tunggu hingga hasil muncul.');self.tabs.setCurrentIndex(0);self.worker=ValidationWorker(self,self.source,self.template,self.expected,self.output,extraction_only);self.worker.finished.connect(self.process_finished);self.worker.errorOccurred.connect(self.process_error);self.started_at=time.monotonic();self.cancelled=False;self.progress.show();self.stop.show();self.clock.start();self.update_buttons();self.worker.start()
    def tick(self):
        if self.worker:
            self.status.setText(f'Validasi sedang berjalan · {int(time.monotonic()-self.started_at)} detik · ekstraksi dan pemeriksaan PDF')
    def abort_validation(self):
        if self.worker:
            self.cancelled=True;self.stop.setEnabled(False);self.worker.kill()
    def process_error(self,error):
        if self.worker and error==QProcess.ProcessError.FailedToStart:
            self.failure('Worker tidak dapat dimulai: '+self.worker.errorString());self.finished()
    def process_finished(self,code,status):
        if not self.worker:return
        try:
            if self.cancelled:self.status.setText('Validasi dibatalkan.');self.issues.setPlainText('Proses dihentikan pengguna.')
            elif code!=0:raise RuntimeError('Worker berhenti dengan kode '+str(code)+': '+bytes(self.worker.readAll()).decode('utf-8','replace')[-1000:])
            else:
                payload=json.loads(self.worker.response.read_text(encoding='utf-8'))
                if not payload['ok']:raise RuntimeError(payload['error'])
                self.result(payload['report'])
        except Exception as exc:self.failure(str(exc))
        finally:self.finished()
    def result(self,report):
        self.report=report;self.refresh_rows();self.status.setText(f"{'Lulus sampel' if report['ready'] else 'Belum lulus'} | {report['errors']} error · {report['reviews']} review · {report['warnings']} peringatan | {report['layout']['boxes']} box")
        self.issues.setPlainText(('Extraction: '+('LULUS' if report.get('extraction_ready') else 'BELUM LULUS')+' | Annotation: '+('BELUM DIUJI' if report.get('scope')=='extraction' else 'LULUS' if report.get('annotation_ready') else 'BELUM LULUS')+'\n\n')+'\n'.join(f"{i['level'].upper()} | {i['field'] or 'Layout'} | {('Hal. '+str(i['page']+1)+' | ') if i['page'] is not None else ''}{i['message']}" for i in report['issues']) or 'Tidak ada temuan otomatis. Tetap periksa PDF visual.');self.page=0;self.show_source=not report['preview'];self.source_view.setChecked(self.show_source);self.tabs.setCurrentIndex(0)
    def failure(self,message):self.status.setText('Validasi gagal: '+message);self.issues.setPlainText(message);self.tabs.setCurrentIndex(0)
    def finished(self):
        worker=self.worker;self.worker=None;self.clock.stop();self.progress.hide();self.stop.hide();self.stop.setEnabled(True);worker.deleteLater();self.draw();self.update_buttons()
    def toggle_source(self,value):
        self.show_source=value;self.draw()
    def draw(self):
        path=self.source if self.show_source else self.output if self.report and self.report['preview'] else None
        if not path or self.worker is not None:return
        try:
            with fitz.open(path) as doc:
                self.page=max(0,min(self.page,len(doc)-1));p=doc[self.page];scale=min(1.5,800/p.rect.width);ratio=min(2.0,max(1.0,self.devicePixelRatioF()*1.5));pix=p.get_pixmap(matrix=fitz.Matrix(scale*ratio,scale*ratio),alpha=False);img=QPixmap();img.loadFromData(pix.tobytes('png'),'PNG');img.setDevicePixelRatio(ratio);self.image.setPixmap(img);self.image.resize(img.deviceIndependentSize().toSize());self.page_label.setText(f'{self.page+1} / {len(doc)}')
        except Exception as exc:
            self.status.setText('Preview gagal: '+str(exc))
            if self.report:self.report['ready']=False
            self.update_buttons()
    def move(self,n):self.page+=n;self.draw()
    def export_report(self):
        if not self.report:return
        if QMessageBox.question(self,'Data laporan','Laporan berisi value dokumen dan acuan. Simpan hanya ke lokasi yang diizinkan.')!=QMessageBox.StandardButton.Yes:return
        self.export_data('Laporan_Validasi.json','JSON (*.json)',json.dumps(self.report,ensure_ascii=False,indent=2).encode('utf-8'))
    def export_pdf(self):
        if self.report and self.report['preview']:self.export_data('SIMULASI_Validasi.pdf','PDF (*.pdf)',self.output.read_bytes())
    def export_data(self,name,kind,data):
        p,_=QFileDialog.getSaveFileName(self,'Simpan hasil',name,kind)
        if not p:return
        try:
            target=Path(p)
            for source in (self.source,*self.protected_sources):
                if source and (target.resolve()==source.resolve() or (target.exists() and source.exists() and target.samefile(source))):raise ValueError('PDF asli tidak boleh ditimpa.')
            Path(p).write_bytes(data)
        except Exception as exc:QMessageBox.warning(self,'Gagal menyimpan',str(exc))
    def save_pass(self):
        try:
            if not self.ack.isChecked():raise ValueError('Tinjau preview terlebih dahulu.')
            from docmatch_app.templates.template_validation import file_hash
            if file_hash(self.source)!=self.report['sample_sha256']:raise ValueError('PDF berubah; ulangi validasi.')
            try:
                self.record=passed_record(self.report,self.template,True,reuse_pdf=self.source if (self.reuse.isChecked() or self.preserve_reuse) else None)
            except (ValueError,OSError,RuntimeError) as exc:
                if not self.reuse.isChecked():raise
                if QMessageBox.question(self,'Reuse belum tersedia',str(exc)+'\n\nSimpan status lulus hanya untuk PDF sampel ini?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
                if file_hash(self.source)!=self.report['sample_sha256']:raise ValueError('PDF berubah; ulangi validasi.')
                self.record=passed_record(self.report,self.template,True)
        except Exception as exc:QMessageBox.warning(self,'Belum lulus',str(exc));return
        self.accept()
    def reject(self):
        if self.worker:return
        super().reject()
    def closeEvent(self,event):
        if self.worker:event.ignore();return
        super().closeEvent(event)
    def done(self,result):
        if self.worker:return
        super().done(result);self.tmp.cleanup()
